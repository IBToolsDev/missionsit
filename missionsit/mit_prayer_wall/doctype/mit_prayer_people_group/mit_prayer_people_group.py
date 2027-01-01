# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""People Group: a people, often unreached, with where they live, their language and how to pray for them.

The list is shared (see missionsit.mit_prayer_wall.nations).
"""

from frappe.model.document import Document

from missionsit.mit_prayer_wall.nations import check_percent


class MitPrayerPeopleGroup(Document):
	"""One people group."""

	def validate(self):
		check_percent(self)
