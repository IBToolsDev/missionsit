# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Contact Message: a message sent in from the web app's contact form.

A message to one missionary is theirs to answer (missionsit.missionary_scope). A message to the mission
names no missionary, so only admins see it. Whoever answers it also gets it by email. A message from a blocked
sender is marked as spam and closed when it arrives.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, get_url_to_form, split_emails

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked

MISSIONARY = "Mit Directory Missionaries"
SETTINGS = "Mit Configs Web App Settings"


class MitWebAppContactMessage(Document):
	"""A message sent in from the web app."""

	def before_insert(self):
		if is_blocked(self.email):
			self.is_spam = 1
			self.status = "Closed"

	def validate(self):
		if self.missionary:
			check_contact_in_reach(self.missionary, self.supporter)
		if self.status == "Replied" and not self.replied_on:
			self.replied_on = frappe.utils.today()

	def email_to_reader(self) -> None:
		"""Email the message to whoever answers it, with the sender as Reply-To. Without an outgoing email
		account it only waits in the list."""
		recipient = self.get_reader()
		if not recipient:
			return
		sender = " · ".join(filter(None, [self.sender_name, self.email, self.phone]))
		lines = [f"<b>{escape_html(self.subject)}</b>"] if self.subject else []
		lines += [escape_html(line) for line in self.message.splitlines() if line.strip()]
		link = f'<a href="{get_url_to_form(self.doctype, self.name)}">{_("Open the message")}</a>'
		try:
			frappe.sendmail(
				recipients=split_emails(recipient),
				reply_to=self.email,
				subject=_("Message from {0} on the web app").format(self.sender_name),
				message="".join(f"<p>{line}</p>" for line in [escape_html(sender), *lines, link]),
				reference_doctype=self.doctype,
				reference_name=self.name,
				add_unsubscribe_link=0,
			)
		except frappe.OutgoingEmailError:
			frappe.clear_last_message()

	def get_reader(self) -> str | None:
		"""The email address of the missionary it was sent to, else the mission's Notification Email."""
		person = (
			frappe.db.get_value(MISSIONARY, self.missionary, ["user", "email"]) if self.missionary else None
		)
		user, email = person or (None, None)
		return (
			(frappe.db.get_value("User", user, "email") if user else None)
			or email
			or frappe.db.get_single_value(SETTINGS, "notification_email")
		)
