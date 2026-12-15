# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Postal Mailing: a batch of paper letters or cards sent to a missionary's supporters.

Get recipients takes the members of the mailing list, or, without a list, the active supporters who prefer
paper. Each recipient carries their mailing address, and the Address Labels print format prints a sheet of
labels. Mark sent writes one Correspondence Log entry for each recipient, so each supporter's history shows
the letter. The mailing belongs to its missionary (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.contacts.doctype.address.address import get_address_display
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list.mit_correspondence_mailing_list import (
	get_member_supporters,
)

MAILING = "Mit Correspondence Postal Mailing"
LIST = "Mit Correspondence Mailing List"
LETTER = "Mit Correspondence Prayer Letter"
SUPPORTER = "Mit Contacts Supporter"
LOG = "Mit Correspondence Log"
LOG_TYPE = {"Card": "Thank You Card"}


class MitCorrespondencePostalMailing(Document):
	"""One batch of letters or cards in the post."""

	def validate(self):
		if self.mailing_list and _missionary_of(LIST, self.mailing_list) != self.missionary:
			frappe.throw(_("Choose a mailing list of the same missionary."))
		if self.prayer_letter and _missionary_of(LETTER, self.prayer_letter) != self.missionary:
			frappe.throw(_("Choose a prayer letter of the same missionary."))
		before = self.get_doc_before_save()
		if before and before.status == "Sent" and _supporters(before) != _supporters(self):
			frappe.throw(_("This mailing has been sent."))
		seen, recipients = set(), []
		for row in self.recipients:
			if row.supporter in seen:
				continue
			check_contact_in_reach(self.missionary, row.supporter)
			if frappe.db.get_value(SUPPORTER, row.supporter, "status") == "Do Not Contact":
				frappe.throw(_("Row {0}: {1} is marked Do Not Contact.").format(row.idx, row.supporter))
			seen.add(row.supporter)
			_fill(row)
			recipients.append(row)
		self.recipients = recipients
		for idx, row in enumerate(self.recipients, start=1):
			row.idx = idx
		self.piece_count = len(self.recipients)
		self.total_postage = flt(self.postage_per_piece) * self.piece_count
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Mark sent to change the status."))

	def get_recipients(self) -> tuple[int, int]:
		"""Add the list's members, or the supporters who prefer paper, and return how many were added and
		how many were left out for having no address."""
		if self.status != "Draft":
			frappe.throw(_("This mailing has been sent."))
		if self.mailing_list:
			names = get_member_supporters(self.mailing_list)
		else:
			names = frappe.get_all(
				SUPPORTER,
				filters={
					"missionary": self.missionary,
					"status": "Active",
					"media_preference": ["in", ["Paper", "Both"]],
				},
				pluck="name",
				order_by="full_name asc",
			)
		have = {row.supporter for row in self.recipients}
		added = no_address = 0
		for name in names:
			if name in have:
				continue
			supporter = frappe.db.get_value(SUPPORTER, name, ["full_name", "address", "status"], as_dict=True)
			if supporter.status == "Do Not Contact":
				continue
			if not supporter.address:
				no_address += 1
				continue
			self.append("recipients", {"supporter": name, "recipient_name": supporter.full_name})
			added += 1
		self.save()
		return added, no_address

	def mark_sent(self) -> int:
		"""Mark the mailing sent, log it for each recipient, and return how many were logged."""
		if self.status != "Draft":
			frappe.throw(_("This mailing has been sent."))
		if not self.recipients:
			frappe.throw(_("Add the recipients first."))
		for row in self.recipients:
			frappe.get_doc(
				{
					"doctype": LOG,
					"missionary": self.missionary,
					"supporter": row.supporter,
					"correspondence_date": self.mailing_date,
					"correspondence_type": LOG_TYPE.get(self.piece, "Letter"),
					"direction": "Outgoing",
					"subject": self.mailing_title,
				}
			).insert(ignore_permissions=True)
		self.status = "Sent"
		self.flags.status_change = True
		self.save()
		return len(self.recipients)


def _missionary_of(doctype: str, name: str) -> str | None:
	return frappe.db.get_value(doctype, name, "missionary")


def _supporters(doc) -> list[str]:
	return [row.supporter for row in doc.recipients]


def _fill(row) -> None:
	"""The recipient's name and address from their supporter record. The address is always the supporter's
	own, so a row cannot be used to read another Address."""
	supporter = frappe.db.get_value(SUPPORTER, row.supporter, ["full_name", "address"], as_dict=True) or {}
	row.recipient_name = row.recipient_name or supporter.get("full_name")
	row.address = supporter.get("address")
	if row.address:
		address = frappe.db.get_value("Address", row.address, "*", as_dict=True)
		row.address_display = _format_address(address) if address else None


def _format_address(address: dict) -> str:
	"""*address* as lines for a label: by the site's Address Template, or line by line when it has none."""
	if frappe.db.exists("Address Template", {"is_default": 1}):
		return get_address_display(address)
	city = " ".join(part for part in (address.get("city"), address.get("pincode")) if part)
	parts = (
		address.get("address_line1"),
		address.get("address_line2"),
		city,
		address.get("state"),
		address.get("country"),
	)
	return "<br>".join(part for part in parts if part)


@frappe.whitelist(methods=["POST"])
def get_recipients(name: str) -> dict:
	"""Add the recipients of the mailing *name*; return how many were added and left out. Changes data."""
	doc = frappe.get_doc(MAILING, name)
	doc.check_permission("write")
	added, no_address = doc.get_recipients()
	return {"added": added, "no_address": no_address}


@frappe.whitelist(methods=["POST"])
def mark_sent(name: str) -> int:
	"""Mark the mailing *name* sent and log it for each recipient. Changes data."""
	doc = frappe.get_doc(MAILING, name)
	doc.check_permission("write")
	return doc.mark_sent()
