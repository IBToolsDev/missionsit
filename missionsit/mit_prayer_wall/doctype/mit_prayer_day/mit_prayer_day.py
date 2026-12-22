# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Day: a set day in the year to pray for one country or one people group.

A day that is every year comes back on the same date each year. The list is shared (see
missionsit.mit_prayer_wall.nations).
"""

from frappe.model.document import Document


class MitPrayerDay(Document):
	"""One day of prayer."""

	def validate(self):
		# Keep only the link that the day prays for.
		if self.focus == "Country":
			self.people_group = None
		else:
			self.country = None
