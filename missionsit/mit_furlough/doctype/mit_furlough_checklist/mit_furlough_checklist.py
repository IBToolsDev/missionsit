# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Checklist: tasks to finish before leaving the field, while home, or before going back.

Its progress and status follow the tasks ticked.
"""

import frappe

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughChecklist(FurloughRecord):
	"""Tasks for one stage of the furlough."""

	def validate(self):
		super().validate()
		for item in self.items:
			item.done_on = (item.done_on or frappe.utils.today()) if item.is_done else None
		done = sum(1 for item in self.items if item.is_done)
		self.progress = round(done * 100 / len(self.items)) if self.items else 0
		self.status = "Done" if self.items and done == len(self.items) else "Open"
