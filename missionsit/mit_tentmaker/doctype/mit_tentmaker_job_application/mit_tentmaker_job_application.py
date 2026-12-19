# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Job Application: a job a tentmaker has applied for, from the first letter to the answer.

An accepted application links to the job it became.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerJobApplication(TentmakerRecord):
	"""A job applied for, and how it went."""

	linked = ("job", "resume")
	date_range = ("applied_on", "answer_by_date")
