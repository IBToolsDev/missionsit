# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fund: a named bucket that donations and pledges target."""

import frappe
from frappe.model.document import Document

from missionsit.shared_names import check_name_once


class MitStewardshipFund(Document):
	"""A named bucket that donations and pledges target."""

	def validate(self):
		check_name_once(self)
		if self.is_default:
			self._clear_other_defaults()

	def _clear_other_defaults(self):
		"""Ensure only one fund is marked default for its missionary, or among the funds that every missionary
		shares."""
		filters = {
			"is_default": 1,
			"name": ["!=", self.name],
			"missionary": self.missionary or ["is", "not set"],
		}
		frappe.db.set_value("Mit Stewardship Fund", filters, "is_default", 0)
