# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Discipleship: one person discipling another, lesson by lesson.

Its progress is filled in from the lessons done.
"""

from frappe.utils import flt

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitOutreachDiscipleship(OutreachRecord):
	"""One person discipling another."""

	linked = ("decision", "national_leader", "current_lesson")
	date_range = ("start_date", "end_date")

	def validate(self):
		super().validate()
		self.progress = (
			min(100, flt(self.lessons_done) * 100 / self.lessons_total) if self.lessons_total else 0
		)
