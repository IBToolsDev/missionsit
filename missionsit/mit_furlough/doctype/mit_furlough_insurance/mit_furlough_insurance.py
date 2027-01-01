# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Furlough Insurance: health, travel or car cover for the time home.

Field insurance often stops at the border, so cover for home is kept here.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughInsurance(FurloughRecord):
	"""Health, travel or car cover for the time home."""

	date_range = ("start_date", "end_date")
