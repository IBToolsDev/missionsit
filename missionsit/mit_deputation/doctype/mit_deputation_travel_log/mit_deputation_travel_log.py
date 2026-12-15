# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Travel Log: the miles driven and the costs of travel on deputation.

Missionaries need these for their taxes and for the reports their sending board asks for. A
mileage entry works out its amount from the miles and the rate per mile.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.mit_deputation import permissions


class MitDeputationTravelLog(Document):
	"""One trip's miles, or one travel cost."""

	def validate(self):
		permissions.set_own_missionary(self)
		if self.church_visit and not self.schedule:
			self.schedule = frappe.db.get_value("Mit Deputation Church Visit", self.church_visit, "schedule")
		if self.expense_type == "Mileage" and flt(self.miles) and flt(self.mileage_rate):
			self.amount = round(flt(self.miles) * flt(self.mileage_rate), 2)
		if not self.reimbursed:
			self.reimbursed_by = None


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions("Mit Deputation Travel Log", user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
