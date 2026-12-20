# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Household bill records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, today

# How many months each frequency moves the next due date on. A one-time bill stops once it is paid.
MONTHS = {"Monthly": 1, "Every Two Months": 2, "Quarterly": 3, "Annual": 12}


class MitMissionaryHouseholdBill(Document):
	"""Household Bill: rent, a utility, internet or another bill a missionary pays, and when it is due next."""

	def validate(self):
		if self.residence and (
			frappe.db.get_value("Mit Missionary Residence", self.residence, "missionary") != self.missionary
		):
			frappe.throw(_("{0} is not a residence of this missionary.").format(self.residence))

	def mark_paid(self) -> None:
		"""Record a payment today and move the bill on to its next due date."""
		self.last_paid_on = today()
		months = MONTHS.get(self.frequency)
		if months:
			self.next_due_date = add_months(self.next_due_date, months)
		else:
			self.status = "Stopped"
		self.save()
