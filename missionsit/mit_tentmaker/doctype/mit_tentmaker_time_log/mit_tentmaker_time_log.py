# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Time Log: one tentmaker's hours in one week, at the job, in ministry, in language study and in other work.

The hours show that the job is real work, which the permit and the security plan rely on, and give the
reports their figures. Each week is saved under its Monday, and a tentmaker has one log a week. The log
belongs to its tentmaker (missionsit.tentmaker_scope), and its job must be theirs.
"""

import frappe
from frappe import _
from frappe.utils import add_days, getdate

from missionsit.mit_tentmaker.tentmaker_record import TentmakerRecord

TIME_LOG = "Mit Tentmaker Time Log"
HOURS = ("job_hours", "ministry_hours", "language_hours", "other_hours")
WEEK_HOURS = 168


class MitTentmakerTimeLog(TentmakerRecord):
	"""One week of a tentmaker's hours."""

	linked = ("job",)

	def validate(self):
		super().validate()
		self.week_start_date = get_week_start(self.week_start_date)
		if frappe.db.exists(
			TIME_LOG,
			{"tentmaker": self.tentmaker, "week_start_date": self.week_start_date, "name": ["!=", self.name]},
		):
			frappe.throw(_("This week already has a time log. Open it and add to it."))
		if any((self.get(field) or 0) < 0 for field in HOURS):
			frappe.throw(_("Hours cannot be below zero."))
		self.total_hours = sum(self.get(field) or 0 for field in HOURS)
		if self.total_hours > WEEK_HOURS:
			frappe.throw(_("A week has only {0} hours.").format(WEEK_HOURS))
		shared = (self.job_hours or 0) + (self.ministry_hours or 0)
		self.ministry_share = round(100 * (self.ministry_hours or 0) / shared, 1) if shared else 0


def get_week_start(day):
	"""The Monday of the week that *day* falls in."""
	day = getdate(day)
	return add_days(day, -day.weekday())
