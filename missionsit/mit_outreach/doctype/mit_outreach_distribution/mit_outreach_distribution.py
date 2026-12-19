# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Distribution: Bibles, tracts or other material given out.

It can name the campaign, area or project it was part of.
"""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachDistribution(OutreachRecord):
	"""Bibles, tracts or other material given out."""

	linked = ("target_area", "campaign", "project")
