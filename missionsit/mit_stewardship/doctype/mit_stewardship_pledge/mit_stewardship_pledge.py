# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Pledge: a commitment from a supporter to give at a set amount and frequency."""

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import fill_fund


class MitStewardshipPledge(Document):
	"""A commitment from a supporter to give at a set amount and frequency."""

	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(frappe._("Pledge amount must be greater than zero."))
		if self.end_date and self.start_date and self.end_date < self.start_date:
			frappe.throw(frappe._("End Date cannot be before Start Date."))
		self._sync_missionary_from_supporter()
		fill_fund(self)

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")
