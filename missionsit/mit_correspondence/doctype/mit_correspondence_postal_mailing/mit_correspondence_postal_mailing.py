# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Postal Mailing: a batch of paper letters or cards sent to a missionary's supporters.

Get recipients takes the members of the mailing list, or, without a list, the active supporters who prefer
paper. Each recipient carries their mailing address, and the Address Labels print format prints a sheet of
labels. A household with a mailing address gets one piece: its members keep a row each, but share one label.
Mark sent writes one Correspondence Log entry for each recipient, so each supporter's history shows the
letter, and marks the prayer letter in it Sent. The mailing belongs to its missionary (missionsit.missionary_scope).
"""

import re
from textwrap import wrap
from unicodedata import east_asian_width

import frappe
from frappe import _
from frappe.contacts.doctype.address.address import get_address_display
from frappe.model.document import Document
from frappe.utils import escape_html, flt, strip_html

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_contacts.doctype.mit_contacts_household.mit_contacts_household import (
	get_mailing_households,
)
from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list.mit_correspondence_mailing_list import (
	get_member_supporters,
)
from missionsit.mit_correspondence.letters import mark_letter_sent

MAILING = "Mit Correspondence Postal Mailing"
LIST = "Mit Correspondence Mailing List"
LETTER = "Mit Correspondence Prayer Letter"
SUPPORTER = "Mit Contacts Supporter"
LOG = "Mit Correspondence Log"
LOG_TYPE = {"Card": "Thank You Card"}
# What the server writes in a recipient's row.
FILLED = ("household", "address", "address_display")


class MitCorrespondencePostalMailing(Document):
	"""One batch of letters or cards in the post."""

	def validate(self):
		if self.mailing_list and _missionary_of(LIST, self.mailing_list) != self.missionary:
			frappe.throw(_("Choose a mailing list of the same missionary."))
		if self.prayer_letter and _missionary_of(LETTER, self.prayer_letter) != self.missionary:
			frappe.throw(_("Choose a prayer letter of the same missionary."))
		before = self.get_doc_before_save()
		if before and before.status == "Sent":
			self.keep_recipients(before)
		else:
			self.fill_recipients()
		self.piece_count = len(self.get_pieces())
		self.total_postage = flt(self.postage_per_piece) * self.piece_count
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Mark sent to change the status."))

	def keep_recipients(self, sent) -> None:
		"""Refuse another recipient, and keep the addresses that the letters of *sent* went to."""
		if _supporters(sent) != _supporters(self):
			frappe.throw(_("This mailing has been sent."))
		for row, sent_row in zip(self.recipients, sent.recipients, strict=True):
			row.update({field: sent_row.get(field) for field in FILLED})

	def fill_recipients(self) -> None:
		"""One row for each supporter, checked, with the name and address on their piece."""
		households = self.get_households([row.supporter for row in self.recipients])
		seen, recipients = set(), []
		for row in self.recipients:
			if row.supporter in seen:
				continue
			check_contact_in_reach(self.missionary, row.supporter)
			if frappe.db.get_value(SUPPORTER, row.supporter, "status") == "Do Not Contact":
				frappe.throw(_("Row {0}: {1} is marked Do Not Contact.").format(row.idx, row.supporter))
			seen.add(row.supporter)
			_fill(row, households.get(row.supporter))
			recipients.append(row)
		self.recipients = recipients
		for idx, row in enumerate(self.recipients, start=1):
			row.idx = idx

	def get_households(self, supporters: list[str]) -> dict[str, dict]:
		return get_mailing_households(SUPPORTER, supporters, self.missionary)

	def get_pieces(self) -> list:
		"""The recipients who get a letter or card of their own: one for each household."""
		pieces = {}
		for row in self.recipients:
			pieces.setdefault(row.household or f"{SUPPORTER} {row.supporter}", row)
		return list(pieces.values())

	def get_labels(self) -> list[dict]:
		"""The name and address lines of each piece, in the largest type that fits a label one inch high."""
		labels = []
		for row in self.get_pieces():
			lines = [line.strip() for line in re.split(r"<br\s*/?>|\n", row.address_display or "")]
			lines = [line for line in lines if line]
			if lines:
				size = _font_size([row.recipient_name or "", *(strip_html(line) for line in lines)])
				labels.append({"name": row.recipient_name, "lines": lines, "font_size": size})
		return labels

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
		households = self.get_households(names)
		have = {row.supporter for row in self.recipients}
		added = no_address = 0
		for name in names:
			if name in have:
				continue
			supporter = frappe.db.get_value(SUPPORTER, name, ["address", "status"], as_dict=True)
			if supporter.status == "Do Not Contact":
				continue
			if not supporter.address and name not in households:
				no_address += 1
				continue
			self.append("recipients", {"supporter": name})
			added += 1
		self.save()
		return added, no_address

	def mark_sent(self) -> int:
		"""Mark the mailing and its prayer letter sent, log it for each recipient, and return how many were
		logged."""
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
		# The form hides the letter when the piece is another one.
		if self.piece == "Prayer Letter" and self.prayer_letter:
			mark_letter_sent(LETTER, self.prayer_letter, self.mailing_date)
		return len(self.recipients)


def _missionary_of(doctype: str, name: str) -> str | None:
	return frappe.db.get_value(doctype, name, "missionary")


def _supporters(doc) -> list[str]:
	return [row.supporter for row in doc.recipients]


def _fill(row, household: dict | None) -> None:
	"""The name and address on the recipient's piece: those of their *household*, else their own. The address
	always comes from these two, so a row cannot be used to read another Address."""
	supporter = frappe.db.get_value(SUPPORTER, row.supporter, ["full_name", "address"], as_dict=True) or {}
	home = household["name"] if household else None
	if not row.recipient_name or (row.household or None) != home:
		row.recipient_name = household["household_name"] if household else supporter.get("full_name")
	row.household = home
	row.address = None if household else supporter.get("address")
	row.address_display = None
	if household:
		row.address_display = _format_household_address(household)
	elif address := row.address and frappe.db.get_value("Address", row.address, "*", as_dict=True):
		row.address_display = _format_address(address)


def _format_household_address(household: dict) -> str:
	lines = household["mailing_address"].splitlines()
	country = household["country"]
	if country and country.lower() not in household["mailing_address"].lower():
		lines.append(country)
	return "<br>\n".join(escape_html(line.strip()) for line in lines if line.strip())


def _format_address(address: dict) -> str:
	"""*address* as lines for a label: by the site's Address Template, or line by line when it has none."""
	if frappe.db.exists("Address Template", {"is_default": 1}):
		# A label shows where the letter goes, not how to call the person.
		return get_address_display({**address, "phone": None, "fax": None, "email_id": None})
	city = " ".join(part for part in (address.get("city"), address.get("pincode")) if part)
	parts = (
		address.get("address_line1"),
		address.get("address_line2"),
		city,
		address.get("state"),
		address.get("country"),
	)
	return "<br>\n".join(part for part in parts if part)


def _font_size(lines: list[str]) -> int:
	"""The largest size, in points, at which *lines* fit a label that is 72 points high and 167 wide."""
	# A Chinese, Japanese or Korean character is as wide as two letters.
	lines = ["".join(c * 2 if east_asian_width(c) in "WF" else c for c in line) for line in lines]
	for size in (9, 8, 7):
		# A letter is a little over half as wide as the type is high, and a line is 1.15 of it.
		if sum(len(wrap(line, 300 // size)) for line in lines) * size * 1.15 <= 72:
			return size
	return 6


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
