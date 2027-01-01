# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Contact Message: a message sent in from the web app's contact form.

A message to one missionary is theirs to answer (missionsit.missionary_scope). A message to the mission
names no missionary, so only admins see it. A message from a blocked sender is marked as spam and closed
when it arrives.
"""

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked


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
