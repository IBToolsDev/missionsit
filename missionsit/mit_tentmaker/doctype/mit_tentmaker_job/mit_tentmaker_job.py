# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerJob(TentmakerRecord):
	"""A job held or sought."""

	date_range = ("start_date", "end_date")
