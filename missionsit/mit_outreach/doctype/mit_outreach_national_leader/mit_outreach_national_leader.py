# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""National Leader: a local pastor or worker a missionary trains to lead without them.

Their stage moves from Learning to Training Others. Training sessions record when they came.
"""

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachNationalLeader(OutreachRecord):
	"""A local leader in training."""

	linked = ("target_area",)
