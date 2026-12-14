# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Ministry Goal records in the Missionary module."""

import frappe
from frappe.model.document import Document
from frappe.utils import getdate, today

from missionsit.mit_missionary.ministry_goals import get_achieved


class MitMissionaryMinistryGoal(Document):
	"""Ministry Goal: a target for one year of ministry, measured by the missionary's field reports."""

	def before_validate(self):
		if not self.year:
			self.year = getdate(today()).year

	def validate(self):
		self.achieved = get_achieved(self.missionary, self.year, self.measure)
