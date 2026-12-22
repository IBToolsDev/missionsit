# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Country: a country's prayer profile, with its needs, how open it is to missionaries, and the
missionaries whose field it is.

There is one profile for each country. The list is shared (see missionsit.mit_prayer_wall.nations). The
missionaries there are read from their own records each time the form opens, so the list is never out of date.
"""

from frappe.model.document import Document

from missionsit.mit_prayer_wall.nations import check_percent, get_missionaries_in


class MitPrayerCountry(Document):
	"""One country's prayer profile."""

	def onload(self):
		self.set_onload("missionaries", get_missionaries_in(self.country))

	def validate(self):
		check_percent(self)
