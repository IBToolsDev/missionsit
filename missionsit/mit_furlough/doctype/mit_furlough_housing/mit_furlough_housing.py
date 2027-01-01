# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Housing: where a missionary's family stays while home on furlough.

Housing is often a church's mission house or a supporter's spare home, so the church or host is kept with it.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughHousing(FurloughRecord):
	"""Where the family stays while home on furlough."""

	date_range = ("move_in_date", "move_out_date")
