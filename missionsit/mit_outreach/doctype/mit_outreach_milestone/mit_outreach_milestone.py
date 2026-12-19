# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Milestone: a step an outreach project means to reach, and when.

It takes its missionary from the project, and its done date when it is marked Done.
"""

import frappe

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachMilestone(OutreachRecord):
	"""A step a project means to reach."""

	parent_link = "project"

	def validate(self):
		super().validate()
		if self.status == "Done" and not self.done_on:
			self.done_on = frappe.utils.today()
