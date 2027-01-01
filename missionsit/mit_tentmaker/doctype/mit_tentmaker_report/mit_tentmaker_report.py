# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tentmaker Report: a report on the work and the ministry for the sending church or the agency.

It is written in the letter editor (Configs Editor), in blocks, and prints or saves as a PDF. It is not
emailed from here, so a careful report stays on paper.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerReport(TentmakerRecord):
	"""A report on the work and the ministry."""
