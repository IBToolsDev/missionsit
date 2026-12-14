# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Deployment records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitMissionaryDeployment(Document):
	"""Deployment: one time of service on the field, with its place, role and dates."""

	def validate(self):
		if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("The End Date must be after the Start Date."))
