# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fasting Day: a day, or a few days, of fasting and prayer for one need, with who joins.

The fast may go with one of the missionary's own prayer requests. It belongs to its missionary
(missionsit.missionary_scope), and the supporters who join must be the missionary's own (see
missionsit.mit_prayer_wall.people).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from missionsit.mit_prayer_wall.people import check_people, check_same_missionary


class MitPrayerFastingDay(Document):
	"""One fast."""

	def validate(self):
		if self.end_date and getdate(self.end_date) < getdate(self.fast_date):
			frappe.throw(_("The Until date is before the From date."))
		check_same_missionary(
			self, "Mit Prayer Request", "prayer_request", _("Choose a prayer request of the same missionary.")
		)
		check_people(self, "participants", "participant_name")
