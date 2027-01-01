# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Household bill records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, get_last_day, getdate, today

# How many months each frequency moves the next due date on. A one-time bill stops once it is paid.
MONTHS = {"Monthly": 1, "Every Two Months": 2, "Quarterly": 3, "Annual": 12}


class MitMissionaryHouseholdBill(Document):
	"""Household Bill: rent, a utility, internet or another bill a missionary pays, and when it is due next."""

	def validate(self):
		if self.residence and (
			frappe.db.get_value("Mit Missionary Residence", self.residence, "missionary") != self.missionary
		):
			frappe.throw(_("{0} is not a residence of this missionary.").format(self.residence))
		self.keep_due_day()

	def keep_due_day(self) -> None:
		"""Keep the day of the month that a person chose: a short month moves the date, not the day."""
		if self.flags.is_being_paid or not self.next_due_date:
			return
		if self.is_new() or self.has_value_changed("next_due_date"):
			self.due_day = getdate(self.next_due_date).day

	def mark_paid(self) -> None:
		"""Record a payment today and move the bill on to its next due date."""
		self.last_paid_on = today()
		months = MONTHS.get(self.frequency)
		if months:
			self.due_day = self.due_day or getdate(self.next_due_date).day
			due = getdate(add_months(self.next_due_date, months))
			self.next_due_date = due.replace(day=min(self.due_day, get_last_day(due).day))
		else:
			self.status = "Stopped"
		self.flags.is_being_paid = True
		self.save()
		self.flags.is_being_paid = False
