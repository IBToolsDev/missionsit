# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

"""Financial Period: a month, quarter or year that budgets and ledger lines are counted in."""

from frappe.model.document import Document

from missionsit.mit_stewardship import ledger


class MitStewardshipFinancialPeriod(Document):
	"""A month, quarter or year that budgets and ledger lines are counted in."""

	def validate(self):
		self.validate_from_to_dates("start_date", "end_date")

	def on_update(self):
		if self.has_value_changed("start_date") or self.has_value_changed("end_date"):
			for period in filter(None, (self.get_doc_before_save(), self)):
				ledger.set_periods(period.start_date, period.end_date)

	def on_trash(self):
		ledger.set_periods(self.start_date, self.end_date, without=self.name)
