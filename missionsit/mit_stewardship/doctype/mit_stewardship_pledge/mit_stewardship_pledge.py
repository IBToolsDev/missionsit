# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Pledge: a commitment from a supporter to give at a set amount and frequency."""

import frappe
from frappe.model.document import Document


class MitStewardshipPledge(Document):
	"""A commitment from a supporter to give at a set amount and frequency."""

	def validate(self):
		if self.amount and self.amount <= 0:
			frappe.throw(frappe._("Pledge amount must be greater than zero."))
		self.validate_from_to_dates("start_date", "end_date")
		self._sync_missionary_from_supporter()

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")
