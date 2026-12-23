# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Request: a missionary asks to use a listing, claim a good or join an event.

Only the one record asked for is kept, and the request takes its title from it. The user who posted that
record is kept as its provider user, so they read and answer the requests for what they posted
(missionsit.mit_marketplace.permissions). A listing that a visitor sent from the web app has no provider
user, and the request shows how to reach the person. An approved request for an event
takes its people from the event's places left.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order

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

	def on_update(self):
		self.update_event()

	def on_trash(self):
		self.update_event()

	def update_event(self) -> None:
		if self.event:
			frappe.get_doc("Mit Marketplace Event", self.event).update_places()


def get_contact(listing: str) -> str | None:
	"""How to reach the person behind *listing*, when a visitor without an account sent it."""
	row = frappe.db.get_value(
		"Mit Marketplace Listing", listing, ["owner", "contact_name", "phone", "email"], as_dict=True
	)
	if not row or row.owner != "Guest":
		return None
	return ", ".join(value for value in (row.contact_name, row.phone, row.email) if value)
