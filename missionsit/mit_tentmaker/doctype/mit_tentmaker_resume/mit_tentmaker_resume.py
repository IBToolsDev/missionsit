# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Resume: a resume a tentmaker sends with job applications.

It is written in the letter editor (Configs Editor), in blocks, and prints or saves as a PDF. It prints with
none of the letter's parts: no mission name or logo, no signature and no give link, so a resume for a closed
country says nothing of the mission. A tentmaker can keep one for each country or kind of work, and a job
application names the one that was sent.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerResume(TentmakerRecord):
	"""A resume sent with job applications."""
