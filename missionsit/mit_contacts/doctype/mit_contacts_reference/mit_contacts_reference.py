# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Reference: a person who gives a missionary a reference, and where the reference stands."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitContactsReference(Document):
	"""A person who gives a missionary a reference for an agency, a church, a visa or a job."""

	def validate(self):
		if self.received_on:
			self.status = "Received"
		if self.requested_on and self.due_date and getdate(self.due_date) < getdate(self.requested_on):
			frappe.throw(_("The Due Date must be after the date the reference was requested."))
