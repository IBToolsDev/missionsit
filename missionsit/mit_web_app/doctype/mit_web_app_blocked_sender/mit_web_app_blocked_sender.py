# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Blocked Sender: an email address, or a whole domain, that the web app's forms refuse.

A contact message from a blocked sender is kept as spam. Every other form drops what they send, and answers
as if it had arrived (is_blocked). Each refusal is counted.
"""

import frappe
from frappe import _
from frappe.model.document import Document

BLOCKED = "Mit Web App Blocked Sender"


class MitWebAppBlockedSender(Document):
	"""An email address or domain the web app refuses."""

	def validate(self):
		# Counted by is_blocked, also while the form is open.
		if before := self.get_doc_before_save():
			self.refused = before.refused
		self.sender = (self.sender or "").strip().lower()
		if self.sender.startswith("@"):
			if "." not in self.sender or " " in self.sender:
				frappe.throw(_("Enter a whole email address, or @ and a domain."))
		elif not frappe.utils.validate_email_address(self.sender):
			frappe.throw(_("Enter a whole email address, or @ and a domain."))


def is_blocked(email: str | None) -> bool:
	"""True when an address in *email*, or its domain, is blocked. Counts the refusal."""
	addresses = frappe.utils.validate_email_address((email or "").lower()).split(", ")
	domains = ["@" + address.split("@")[-1] for address in addresses]
	found = frappe.get_all(BLOCKED, filters={"sender": ["in", addresses + domains]}, pluck="name")
	if found:
		# The database adds one, so refusals at the same moment all count.
		blocked = frappe.qb.DocType(BLOCKED)
		frappe.qb.update(blocked).set(blocked.refused, blocked.refused + 1).where(
			blocked.name.isin(found)
		).run()
	return bool(found)
