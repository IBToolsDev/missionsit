# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Point: one short line a supporter can pray for the missionary's field, as it stands.

A point may go with one of the missionary's own prayer requests. Only active points are given out. The
point belongs to its missionary (missionsit.missionary_scope).
"""

from frappe import _
from frappe.model.document import Document

from missionsit.mit_prayer_wall.people import check_same_missionary


class MitPrayerPoint(Document):
	"""One thing to pray for."""

	def validate(self):
		check_same_missionary(
			self, "Mit Prayer Request", "prayer_request", _("Choose a prayer request of the same missionary.")
		)
