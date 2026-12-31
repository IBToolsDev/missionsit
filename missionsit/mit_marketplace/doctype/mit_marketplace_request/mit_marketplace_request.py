# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Request: a missionary asks to use a listing, claim a good or join an event.

Only the one record asked for is kept, and the request takes its title from it. The user who posted that
record is kept as its provider user, who reads the requests for what they posted
(missionsit.mit_marketplace.permissions). Only they or an admin approve, decline or reply. An approved request for an event takes its
people from the event's places left, and an approval that goes over them gives a warning. A good goes to as
many requests as its quantity says, one when it says none.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import UNLIMITED_ROLES
from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order

# What can be asked for: the field that names it, its doctype, and the field that titles it.
TARGETS = {
	"Listing": ("listing", "Mit Marketplace Listing", "listing_title"),
	"Good": ("good", "Mit Marketplace Good", "item_name"),
	"Event": ("event", "Mit Marketplace Event", "event_name"),
}
# A request in one of these has what it asked for.
TAKEN = ("Approved", "Used")
# What the missionary asked for, which stays as it is once somebody approved it.
ASKED = ("request_for", "listing", "good", "event", "people", "from_date", "to_date")
# What a provider changes on somebody else's request, and what a save fills in.
ANSWER = ("status", "reply", "request_title", "provider_user")


class MitMarketplaceRequest(Document):
	"""A missionary asks to use a listing, claim a good or join an event."""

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
		self.request_title, self.provider_user = frappe.db.get_value(
			doctype, self.get(fieldname), [title_field, "owner"]
		)
		check_date_order(self, "from_date", "to_date")
		self.check_who_answers()
		self.check_still_to_be_had()
		self.warn_over_places()

	def check_who_answers(self) -> None:
		"""Let only the person who posted what is asked for, or an admin, answer the request. The missionary
		who asked may ask again, cancel, and mark an approved request used."""
		user = frappe.session.user
		if self.flags.ignore_permissions or set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
			return
		before = self.get_doc_before_save()
		if user == self.provider_user:
			asks = user == frappe.db.get_value("Mit Directory Missionaries", self.missionary, "user")
			if before and not asks and self.get_changed(before, but=ANSWER):
				frappe.throw(_("You can change only the status and the reply."), frappe.PermissionError)
			return
		old = before.status if before else "Requested"
		may_set = self.status in (old, "Requested", "Cancelled") or (old, self.status) == ("Approved", "Used")
		if not may_set or (self.reply or "") != ((before and before.reply) or ""):
			frappe.throw(
				_("Only the person who posted it or an admin can approve, decline or reply."),
				frappe.PermissionError,
			)
		if before and old in TAKEN and set(self.get_changed(before)) & set(ASKED):
			frappe.throw(_("This request is approved. Cancel it and make a new one."), frappe.PermissionError)

	def get_changed(self, before, but: tuple[str, ...] = ()) -> list[str]:
		"""The fields that differ from *before*, leaving out those in *but*. Empty and not set are the same."""
		return [
			field.fieldname
			for field in self.meta.fields
			if field.fieldname not in but
			and (self.get(field.fieldname) or before.get(field.fieldname))
			and self.has_value_changed(field.fieldname)
		]

	def check_still_to_be_had(self) -> None:
		"""Refuse to approve a request for a good when other requests already have all of it."""
		if not self.good or self.status not in TAKEN:
			return
		before = self.get_doc_before_save()
		if before and before.status in TAKEN and before.good == self.good:
			return
		# Locked, so that the second of two approvals sent at once counts the first one.
		quantity = frappe.db.get_value(TARGETS["Good"][1], self.good, "quantity", for_update=True)
		others = {"good": self.good, "status": ["in", TAKEN], "name": ["!=", self.name or ""]}
		if frappe.db.count(self.doctype, others) >= max(quantity or 1, 1):
			frappe.throw(_("{0} already went to another request.").format(self.request_title))

	def warn_over_places(self) -> None:
		"""Say so when an approval goes over the event's places. The provider may have room after all."""
		if not self.event or self.status not in TAKEN:
			return
		before = self.get_doc_before_save()
		had = before.people if before and before.status in TAKEN and before.event == self.event else 0
		added = (self.people or 0) - (had or 0)
		left = frappe.get_doc(TARGETS["Event"][1], self.event).get_places_left()
		if left is not None and added > left:
			frappe.msgprint(
				_("This is {0} more than the places left for the event.").format(added - left),
				indicator="orange",
			)

	def on_update(self):
		before = self.get_doc_before_save()
		for event in {self.event, before and before.event} - {None, ""}:
			frappe.get_doc(TARGETS["Event"][1], event).update_places()

	def after_delete(self):
		# After, not on_trash: the event counts the requests still in the database.
		if self.event:
			frappe.get_doc(TARGETS["Event"][1], self.event).update_places()
