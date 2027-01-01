# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Schooling: where a missionary's child goes to school while home.

The records to bring from the field are kept with it.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughSchooling(FurloughRecord):
	"""Where a child goes to school while home."""

	date_range = ("start_date", "end_date")
