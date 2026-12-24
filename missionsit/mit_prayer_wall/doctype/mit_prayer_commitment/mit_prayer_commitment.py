# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Commitment: a supporter or a user who prays for a missionary on a set day, every day, one day
each week, or one day each month.

The Prayer Wall home lists who prays today. Once a day the scheduler emails each person whose day it is,
with the missionary's active requests that are shown on the wall or shared with the person's team, and today's
focus from the missionary's prayer calendar. The commitment belongs to its missionary
(missionsit.missionary_scope).
"""

import calendar
from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, getdate, today

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_correspondence.unsubscribe import get_unsubscribe_options

SETTINGS = ModuleSettings("Mit Configs Prayer Wall Settings")

COMMITMENT = "Mit Prayer Commitment"
REQUEST = "Mit Prayer Request"
TEAM = "Mit Prayer Team"
SUPPORTER = "Mit Contacts Supporter"
MISSIONARY = "Mit Directory Missionaries"
CALENDAR = "Mit Prayer Calendar"
CALENDAR_DAY = "Mit Prayer Calendar Day"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class MitPrayerCommitment(Document):
	"""One person's promise to pray for a missionary on a set day."""

	def before_validate(self):
		if self.supporter:
			row = frappe.db.get_value(SUPPORTER, self.supporter, ["full_name", "email"], as_dict=True) or {}
		elif self.user:
			row = frappe.db.get_value("User", self.user, ["full_name", "email"], as_dict=True) or {}
		else:
			row = {}
		self.person_name = self.person_name or row.get("full_name")
		self.email = self.email or row.get("email")

	def validate(self):
		before = self.get_doc_before_save()
		changed_user = self.user if not before or before.user != self.user else None
		check_contact_in_reach(self.missionary, self.supporter, changed_user)
		if not self.person_name:
			frappe.throw(_("Choose a supporter or a user, or enter the name of the person who prays."))
		if self.prayer_team and frappe.db.get_value(TEAM, self.prayer_team, "missionary") != self.missionary:
			frappe.throw(_("Choose a prayer team of the same missionary."))
		if self.frequency == "Monthly" and not 1 <= (self.day_of_month or 0) <= 31:
			frappe.throw(_("The day of the month must be from 1 to 31."))
		if self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("The Until date is before the From date."))
		self.schedule = self.get_schedule()
		if before:
			# Set by the daily reminders, also while the form is open.
			self.last_reminded_on = before.last_reminded_on

	def get_schedule(self) -> str:
		"""When the person prays, in words: Every day, Every Monday, or Day 5 of each month."""
		if self.frequency == "Weekly":
			return _("Every {0}").format(_(self.weekday))
		if self.frequency == "Monthly":
			return _("Day {0} of each month").format(self.day_of_month)
		return _("Every day")

	def prays_on(self, day: date) -> bool:
		return is_prayer_day(self, day)


def is_prayer_day(commitment, day: date) -> bool:
	"""True when *commitment*, a document or a row, falls on *day*."""
	if not commitment.is_active or getdate(commitment.start_date) > day:
		return False
	if commitment.end_date and getdate(commitment.end_date) < day:
		return False
	if commitment.frequency == "Weekly":
		return commitment.weekday == WEEKDAYS[day.weekday()]
	if commitment.frequency == "Monthly":
		last = calendar.monthrange(day.year, day.month)[1]
		return day.day == min(commitment.day_of_month or 0, last)
	return True


def get_praying_on(day: date | str | None = None, ignore_permissions: bool = False) -> list[dict]:
	"""The active commitments that fall on *day*, today when not given, read with the user's rights."""
	day = getdate(day or today())
	reader = frappe.get_all if ignore_permissions else frappe.get_list
	found = reader(
		COMMITMENT,
		filters={"is_active": 1, "start_date": ["<=", day]},
		or_filters=[["end_date", "is", "not set"], ["end_date", ">=", day]],
		fields=[
			"name",
			"person_name",
			"email",
			"supporter",
			"user",
			"missionary",
			"prayer_team",
			"frequency",
			"weekday",
			"day_of_month",
			"start_date",
			"end_date",
			"is_active",
			"send_reminder",
			"last_reminded_on",
			"schedule",
		],
		order_by="person_name asc",
	)
	return [row for row in found if is_prayer_day(row, day)]


def send_reminders() -> int:
	"""Email each person who prays today, once a day, and return how many were reminded. Run daily, unless
	the Prayer Wall settings turn reminders off."""
	if not SETTINGS.send_reminders:
		return 0
	day = getdate(today())
	sent = 0
	for row in get_praying_on(day, ignore_permissions=True):
		if not row.send_reminder or not row.email or str(row.last_reminded_on or "") == str(day):
			continue
		if not _may_contact(row):
			continue
		try:
			frappe.sendmail(
				recipients=[row.email],
				subject=_("Today you pray for {0}").format(_missionary_name(row.missionary)),
				message=get_reminder(row, day),
				reference_doctype=COMMITMENT,
				reference_name=row.name,
				**get_unsubscribe_options(COMMITMENT, row.name, row.email),
			)
		except Exception:
			frappe.log_error(title=_("Prayer reminder not sent"), reference_doctype=COMMITMENT)
			continue
		frappe.db.set_value(COMMITMENT, row.name, "last_reminded_on", day, update_modified=False)
		sent += 1
	return sent


def _may_contact(row) -> bool:
	"""False for a supporter marked Do Not Contact and for a disabled user."""
	if row.supporter:
		return frappe.db.get_value(SUPPORTER, row.supporter, "status") != "Do Not Contact"
	if row.user:
		return bool(frappe.db.get_value("User", row.user, "enabled"))
	return True


def _missionary_name(missionary: str) -> str:
	return frappe.db.get_value(MISSIONARY, missionary, "missionary_name") or missionary


def get_shared_requests(missionary: str, team: str | None = None) -> list[dict]:
	"""*missionary*'s active requests that the people of *team* may see: shown on the wall, or shared with
	the team, which is *team* or no team named on the request."""
	found = frappe.get_all(
		REQUEST,
		filters={"missionary": missionary, "status": "Active"},
		or_filters={"share_with_prayer_team": 1, "wall_status": "Shown"},
		fields=["name", "request_title", "request_text", "wall_status", "prayer_team"],
		order_by="date_requested desc, creation desc",
	)
	return [r for r in found if r.wall_status == "Shown" or not r.prayer_team or r.prayer_team == team]


def get_calendar_focus(missionary: str, day: date, team: str | None = None) -> dict | None:
	"""The focus for *day* that the people of *team* may see: from the team's own calendar of the month,
	else from one that names no team. A day for a request that is not shared with them is left out."""
	calendars = frappe.get_all(
		CALENDAR,
		filters={"missionary": missionary, "month": day.replace(day=1)},
		fields=["name", "prayer_team"],
		order_by="creation desc",
	)
	calendars = [c for c in calendars if not c.prayer_team or c.prayer_team == team]
	shared = {request.name for request in get_shared_requests(missionary, team)}
	for month in sorted(calendars, key=lambda c: not c.prayer_team):
		focus = frappe.db.get_value(
			CALENDAR_DAY,
			{"parenttype": CALENDAR, "parent": month.name, "day": day},
			["focus", "scripture", "details", "prayer_request"],
			as_dict=True,
		)
		if focus and (not focus.prayer_request or focus.prayer_request in shared):
			return focus
	return None


def get_reminder(row, day: date) -> str:
	"""The reminder email for the commitment *row* on *day*."""
	parts = [
		f"<p>{escape_html(_('Dear {0},').format(row.person_name or _('friend')))}</p>",
		f"<p>{escape_html(_('Thank you for praying today for {0}.').format(_missionary_name(row.missionary)))}</p>",
	]
	focus = get_calendar_focus(row.missionary, day, row.prayer_team)
	if focus:
		line = escape_html(focus.focus) + (f" ({escape_html(focus.scripture)})" if focus.scripture else "")
		parts.append(f"<p><b>{escape_html(_('Today on the prayer calendar:'))}</b> {line}</p>")
		if focus.details:
			parts.append(f"<p>{escape_html(focus.details)}</p>")
	requests = get_shared_requests(row.missionary, row.prayer_team)
	if requests:
		items = "".join(
			f"<li><b>{escape_html(r.request_title)}</b>"
			+ (f": {escape_html(r.request_text)}" if r.request_text else "")
			+ "</li>"
			for r in requests
		)
		parts.append(f"<p><b>{escape_html(_('Requests'))}</b></p><ul>{items}</ul>")
	parts.append(f"<p>{escape_html(_('Your schedule: {0}').format(row.schedule or ''))}</p>")
	return "".join(parts)
