# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Next Term Plan: the plan for the next term on the field, written while home.

It is written in the letter editor (Configs Editor), in blocks, and prints or saves as a PDF to share
with the sending church or the board.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughNextTermPlan(FurloughRecord):
	"""The plan for the next term on the field."""

	date_range = ("term_start_date", "term_end_date")
