# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Target Area: a village, neighborhood or people group a missionary means to reach.

Its status moves from Unreached to Church Planted as groups, campaigns and decisions are added.
"""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachTargetArea(OutreachRecord):
	"""A place or people group to reach."""

	linked = ("project",)
