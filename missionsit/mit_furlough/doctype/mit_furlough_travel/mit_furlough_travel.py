# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Furlough Travel: the journey home at the start of a furlough, and back to the field at its end.

Its route is filled in from where it starts and ends.
"""

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughTravel(FurloughRecord):
	"""The journey home, and back to the field."""

	def validate(self):
		super().validate()
		self.route = " to ".join(place for place in (self.from_place, self.to_place) if place) or None
