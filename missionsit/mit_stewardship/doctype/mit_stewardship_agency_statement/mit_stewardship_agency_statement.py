# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Agency Statement: the monthly statement from a missionary's agency, checked against the gifts recorded
here.

It works out what is left for ministry after the fee, salary and other deductions, and the difference
between the support the agency received and the gifts recorded here, so a gift missing on either side
shows. It posts nothing to the General Ledger: the gifts it covers already post their own lines.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

DONATION = "Mit Stewardship Donation"


class MitStewardshipAgencyStatement(Document):
	"""A monthly statement from the agency."""

	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("{0} cannot be before {1}.").format(_("To"), _("From")))
		deductions = flt(self.admin_fee) + flt(self.salary_paid) + flt(self.other_deductions)
		self.net_to_ministry = flt(self.support_received) - deductions
		gifts = frappe.get_all(
			DONATION,
			filters={
				"missionary": self.missionary,
				"donation_date": ["between", [self.from_date, self.to_date]],
			},
			pluck="amount",
		)
		self.recorded_gifts = sum(flt(amount) for amount in gifts)
		self.difference = flt(self.support_received) - self.recorded_gifts
