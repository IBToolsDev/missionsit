# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Training Session: a time of training for national leaders.

The leaders invited are kept in a table, and the count of those who came is filled in.
"""

import frappe
from frappe import _

from missionsit.mit_outreach.outreach_record import OutreachRecord

LEADER = "Mit Outreach National Leader"


class MitOutreachTrainingSession(OutreachRecord):
	"""A time of training for leaders."""

	linked = ("lesson", "project")

	def validate(self):
		super().validate()
		self.check_leaders_in_reach()
		self.attendance = sum(1 for row in self.attendees if row.attended)

	def check_leaders_in_reach(self) -> None:
		"""Refuse a leader of another missionary."""
		for row in self.attendees:
			if frappe.db.get_value(LEADER, row.national_leader, "missionary") != self.missionary:
				frappe.throw(
					_("Row {0}: {1} is not one of this missionary's leaders.").format(
						row.idx, row.leader_name or row.national_leader
					)
				)
