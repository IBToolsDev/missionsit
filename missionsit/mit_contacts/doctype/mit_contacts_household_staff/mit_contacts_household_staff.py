# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Household Staff: a person a missionary employs at home on the field."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitContactsHouseholdStaff(Document):
	"""A person a missionary employs at home, such as a house helper, nanny, driver or guard."""

	def validate(self):
		if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("The End Date must be after the Start Date."))
		if self.end_date and getdate(self.end_date) < getdate():
			self.status = "Former"
