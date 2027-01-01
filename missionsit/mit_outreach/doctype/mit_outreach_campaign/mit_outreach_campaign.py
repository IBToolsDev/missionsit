# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Campaign: evangelistic meetings, a Vacation Bible School or another outreach over a few days.

It counts the decisions that name it.
"""

from missionsit.mit_outreach.doctype.mit_outreach_decision.mit_outreach_decision import get_decision_count
from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachCampaign(OutreachRecord):
	"""An outreach over a few days."""

	linked = ("project", "target_area")
	date_range = ("start_date", "end_date")

	def validate(self):
		super().validate()
		self.decision_count = get_decision_count(self.name)
