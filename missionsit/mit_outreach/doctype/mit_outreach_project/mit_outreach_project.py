# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Project: a church plant, Bible institute, camp or other work a missionary leads.

Activities, partners, milestones, campaigns, groups and the other outreach lists name the project they
belong to.
"""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachProject(OutreachRecord):
	"""A work a missionary leads."""

	date_range = ("start_date", "target_date")
