# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Meeting: a time to pray together, in a place or on a video call, once or on a schedule, with
who came.

The meeting belongs to its missionary (missionsit.missionary_scope), and its team and the supporters who
came must be the missionary's own (see missionsit.mit_prayer_wall.people).
"""

from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, add_to_date, get_datetime, now_datetime

from missionsit.mit_prayer_wall.people import check_people, check_same_missionary


class MitPrayerMeeting(Document):
	"""One prayer meeting."""

	def validate(self):
		check_same_missionary(
			self, "Mit Prayer Team", "prayer_team", _("Choose a prayer team of the same missionary.")
		)
		check_people(self, "attendees", "attendee_name")


def get_next_meeting(starts_on, repeats: str, after=None):
	"""When a meeting next meets from *after* (now) on: its start, or for a weekly or monthly meeting its
	next week or month; None for a meeting of one time that is past."""
	start, after = get_datetime(starts_on), get_datetime(after) if after else now_datetime()
	if start >= after or repeats not in ("Weekly", "Monthly"):
		return start if start >= after else None
	if repeats == "Weekly":
		weeks = -(-(after - start).days // 7)
		start = add_to_date(start, weeks=weeks)
		return start if start >= after else add_to_date(start, weeks=1)
	months, next_start = 0, start
	while next_start < after:
		months += 1
		next_start = get_datetime(add_months(start, months))
	return next_start
