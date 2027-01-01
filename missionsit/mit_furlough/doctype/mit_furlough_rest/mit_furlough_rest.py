# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rest: time set apart from meetings for rest, such as a family holiday or a retreat.

A furlough fills with meetings; this keeps the rest on the calendar too.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughRest(FurloughRecord):
	"""Time set apart for rest."""

	date_range = ("start_date", "end_date")
