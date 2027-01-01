# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Contract: paid work for a client, done freelance or through a tentmaker's company.

Income can name the contract it came from.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerContract(TentmakerRecord):
	"""Paid work for a client."""

	linked = ("skill", "company")
	date_range = ("start_date", "end_date")
