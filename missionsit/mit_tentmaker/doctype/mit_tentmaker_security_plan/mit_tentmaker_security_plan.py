# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Security Plan: how a tentmaker stays safe in a country where the gospel is not welcome.

It keeps what to say about the work, the words to keep out of messages, who to call and the plan to
leave.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerSecurityPlan(TentmakerRecord):
	"""How the tentmaker stays safe in a country."""

	date_range = ("reviewed_on", "next_review_date")
