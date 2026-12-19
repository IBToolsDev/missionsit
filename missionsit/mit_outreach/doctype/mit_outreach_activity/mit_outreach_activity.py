# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Activity: a service, Bible study, class or other ministry a missionary holds, once or again and again."""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachActivity(OutreachRecord):
	"""A ministry held once or again and again."""

	linked = ("project",)
