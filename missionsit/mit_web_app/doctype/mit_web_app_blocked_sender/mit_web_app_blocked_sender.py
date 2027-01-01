# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Blocked Sender: an email address, or a whole domain, that the web app's forms refuse.

A contact message from a blocked sender is kept as spam, and a signup for updates is refused. The forms for
prayer requests, Marketplace posts, churches and trip applications drop what they send, and thank them as
they thank everyone (is_blocked). Each refusal is counted.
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
	"""True when *email*, or its domain, is blocked. Counts the refusal."""
	email = (email or "").strip().lower()
	if "@" not in email:
		return False
	found = frappe.get_all(
		BLOCKED, filters={"sender": ["in", [email, "@" + email.split("@")[-1]]]}, pluck="name"
	)
	for name in found:
		refused = frappe.db.get_value(BLOCKED, name, "refused") or 0
		frappe.db.set_value(BLOCKED, name, "refused", refused + 1, update_modified=False)
	return bool(found)
