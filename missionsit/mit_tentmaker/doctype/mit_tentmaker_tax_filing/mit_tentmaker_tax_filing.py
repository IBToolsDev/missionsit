# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tax Filing: a tax return a tentmaker files in the field country or at home.

A tentmaker often files in two countries, so each return is kept with its country and year.
"""

import frappe

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerTaxFiling(TentmakerRecord):
	"""A tax return, in the field country or at home."""

	def validate(self):
		super().validate()
		self.filing_name = f"{self.country} {self.tax_year}"
		if self.status in ("Filed", "Paid", "Refunded") and not self.filed_on:
			self.filed_on = frappe.utils.today()
