# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Request: a missionary asks to use a listing, claim a good or join an event.

Only the one record asked for is kept, and the request takes its title from it. The user who posted that
record is kept as its provider user, so they read and answer the requests for what they posted
(missionsit.mit_marketplace.permissions). A listing that a visitor sent from the web app has no provider
user, and the request shows how to reach the person.

The provider approves or declines and replies; the missionary who asks cancels, or says it was used. For a
visitor's listing the missionary records the answer they got by phone or mail. An approved request for an
event takes its people from the event's places left.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order
from missionsit.mit_marketplace.permissions import has_changes_beyond, is_admin_of, is_record_missionary

# The statuses of an approved request, which takes a good or places at an event.
TAKEN = ("Approved", "Used")
GOOD = "Mit Marketplace Good"
EVENT = "Mit Marketplace Event"

# What can be asked for: the field that names it, its doctype, and the field that titles it.
TARGETS = {
	"Listing": ("listing", "Mit Marketplace Listing", "listing_title"),
	"Good": ("good", "Mit Marketplace Good", "item_name"),
	"Event": ("event", "Mit Marketplace Event", "event_name"),
}


class MitMarketplaceRequest(Document):
	"""A missionary asks to use a listing, claim a good or join an event."""

	def onload(self):
		if self.listing and self.provider_user in (None, "", "Guest"):
			self.set_onload("contact", get_contact(self.listing))

	def validate(self):
		fieldname, doctype, title_field = TARGETS[self.request_for]
		for other, _doctype, _title in TARGETS.values():
			if other != fieldname:
				self.set(other, None)
		if not self.get(fieldname):
			frappe.throw(
				_("Choose the {0} you are asking for.").format(_(self.request_for).lower()),
				frappe.MandatoryError,
			)
		self.request_title, owner = frappe.db.get_value(doctype, self.get(fieldname), [title_field, "owner"])
		# Guest is a visitor without an account, who can neither read nor answer.
		self.provider_user = None if owner == "Guest" else owner
		check_date_order(self, "from_date", "to_date")
		self.check_who_answers()
		self.check_still_to_be_had()
		self.warn_over_places()

	def check_who_answers(self) -> None:
		"""Let only the one who posted what is asked for answer the request."""
		if self.flags.ignore_permissions or is_admin_of(self):
			return
		before = self.get_doc_before_save()
		old = before.status if before else "Requested"
		asks = is_record_missionary(self)
		# A visitor without an account posted the listing, so nobody else can answer.
		visitor_listing = self.request_for == "Listing" and not self.provider_user
		if not (frappe.session.user == self.provider_user or (asks and visitor_listing)):
			allowed = self.status in (old, "Requested", "Cancelled") or (self.status, old) == (
				"Used",
				"Approved",
			)
			if not allowed or (self.reply or "") != ((before and before.reply) or ""):
				frappe.throw(
					_("Only the person who posted it can approve, decline or reply."), frappe.PermissionError
				)
			asked = ("request_for", "listing", "good", "event", "people", "from_date", "to_date")
			if old in TAKEN and any(self.has_value_changed(field) for field in asked):
				frappe.throw(_("This request is approved. Cancel it and make a new one."))
		if (
			not asks
			and before
			and has_changes_beyond(self, "status", "reply", "request_title", "provider_user")
		):
			frappe.throw(_("You can change only the status and the reply."), frappe.PermissionError)

	def check_still_to_be_had(self) -> None:
		"""Refuse to approve a request for a single item that somebody else has."""
		if not self.good or self.status not in TAKEN:
			return
		before = self.get_doc_before_save()
		if before and before.status in TAKEN and before.good == self.good:
			return
		# Locked, so that the second of two approvals sent at once reads what the first one did.
		fields = ["item_name", "status", "quantity"]
		good = frappe.db.get_value(GOOD, self.good, fields, as_dict=True, for_update=True)
		if good and good.status != "Available" and (good.quantity or 0) <= 1:
			frappe.throw(_("{0} is not available. It is marked {1}.").format(good.item_name, _(good.status)))

	def warn_over_places(self) -> None:
		"""Say so when an approval goes over the event's places. The provider may have room after all."""
		if not self.event or self.status not in TAKEN:
			return
		before = self.get_doc_before_save()
		had = before.people if before and before.status in TAKEN and before.event == self.event else 0
		added = (self.people or 0) - (had or 0)
		left = frappe.get_doc(EVENT, self.event).get_places_left()
		if left is not None and added > left:
			frappe.msgprint(
				_("This is {0} more than the places left for the event.").format(added - left),
				indicator="orange",
			)

	def on_update(self):
		before = self.get_doc_before_save()
		for event in {self.event, before and before.event} - {None, ""}:
			frappe.get_doc(EVENT, event).update_places()
		claimed = self.good if self.status in TAKEN else None
		was_claimed = before.good if before and before.status in TAKEN else None
		if claimed != was_claimed:
			release_good(was_claimed)
			claim_good(claimed)

	def after_delete(self):
		if self.event:
			frappe.get_doc(EVENT, self.event).update_places()
		if self.status in TAKEN:
			release_good(self.good)


def claim_good(good: str | None) -> None:
	"""Mark a single item Claimed once a request for it is approved."""
	_move_single_good(good, "Available", "Claimed")


def release_good(good: str | None) -> None:
	"""Offer a single item again when no approved request for it is left."""
	if good and not frappe.db.exists("Mit Marketplace Request", {"good": good, "status": ["in", TAKEN]}):
		_move_single_good(good, "Claimed", "Available")


def _move_single_good(good: str | None, from_status: str, to_status: str) -> None:
	row = good and frappe.db.get_value(GOOD, good, ["status", "quantity"], as_dict=True)
	# Of a larger quantity, only the provider knows what is left.
	if row and row.status == from_status and (row.quantity or 0) <= 1:
		frappe.db.set_value(GOOD, good, "status", to_status)


def get_contact(listing: str) -> str | None:
	"""How to reach the person behind *listing*, when a visitor without an account sent it."""
	row = frappe.db.get_value(
		"Mit Marketplace Listing",
		listing,
		["owner", "contact_name", "phone", "email", "website"],
		as_dict=True,
	)
	if not row or row.owner != "Guest":
		return None
	return ", ".join(value for value in (row.contact_name, row.phone, row.email, row.website) if value)
