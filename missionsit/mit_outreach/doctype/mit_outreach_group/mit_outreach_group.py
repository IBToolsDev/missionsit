# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Group: a Bible study, prayer group or house church that meets.

Its members are kept in a table, and the count of them is filled in.
"""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachGroup(OutreachRecord):
	"""A group that meets to study, pray or worship."""

	linked = ("project", "target_area", "national_leader", "lesson")

	def validate(self):
		super().validate()
		self.member_count = len(self.members)
