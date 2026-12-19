# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Credential: a degree, certificate or licence a tentmaker needs for their work.

Whether the field country recognises it is kept with it.
"""

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord


class MitTentmakerCredential(TentmakerRecord):
	"""A degree, certificate or licence for the work."""

	linked = ("skill",)
	date_range = ("issued_on", "expiry_date")
