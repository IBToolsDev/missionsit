# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Calendar: a month's guide to prayer for a missionary, with one focus for each day.

A day's focus is a request, a person, a city, a ministry or anything else. Fill from requests puts the
missionary's active requests shared with the team on the free days. The calendar prints as a month grid
(the Mit Prayer Calendar print format), and Email to team sends it to each member of the prayer team. The
calendar belongs to its missionary (missionsit.missionary_scope).
"""

import calendar
from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, format_date, getdate, now_datetime

from missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert import (
	get_team_email_options,
	get_team_people,
)
from missionsit.mit_prayer_wall.doctype.mit_prayer_commitment.mit_prayer_commitment import (
	get_shared_requests,
)

CALENDAR = "Mit Prayer Calendar"
REQUEST = "Mit Prayer Request"
TEAM = "Mit Prayer Team"
TEMPLATE = "missionsit/mit_prayer_wall/doctype/mit_prayer_calendar/prayer_calendar.html"


class MitPrayerCalendar(Document):
	"""One month of daily prayer focus for a missionary."""

	def before_validate(self):
		if self.month:
			self.month = getdate(self.month).replace(day=1)
		if self.month and not self.calendar_title:
			self.calendar_title = _("Prayer calendar, {0}").format(self.month_label)
		for row in self.days:
			if row.prayer_request and not row.focus:
				row.focus = frappe.db.get_value(REQUEST, row.prayer_request, "request_title")

	def validate(self):
		if self.prayer_team and frappe.db.get_value(TEAM, self.prayer_team, "missionary") != self.missionary:
			frappe.throw(_("Choose a prayer team of the same missionary."))
		month, seen = getdate(self.month), set()
		for row in self.days:
			day = getdate(row.day)
			if (day.year, day.month) != (month.year, month.month):
				frappe.throw(
					_("Row {0}: {1} is not in {2}.").format(row.idx, format_date(day), self.month_label)
				)
			if day in seen:
				frappe.throw(_("Row {0}: {1} has a focus already.").format(row.idx, format_date(day)))
			seen.add(day)
			if not row.focus:
				frappe.throw(_("Row {0}: enter what to pray for.").format(row.idx))
			if (
				row.prayer_request
				and frappe.db.get_value(REQUEST, row.prayer_request, "missionary") != self.missionary
			):
				frappe.throw(_("Row {0}: choose a prayer request of the same missionary.").format(row.idx))
		self.days.sort(key=lambda row: getdate(row.day))
		for idx, row in enumerate(self.days, start=1):
			row.idx = idx
		before = self.get_doc_before_save()
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Email to team to send the calendar."))

	@property
	def month_label(self) -> str:
		month = getdate(self.month)
		return f"{_(calendar.month_name[month.month])} {month.year}"

	def fill_from_requests(self) -> int:
		"""Put each shared active request on the next free day, and return how many were added."""
		used_days = {getdate(row.day) for row in self.days}
		used_requests = {row.prayer_request for row in self.days if row.prayer_request}
		free = (day for day in self.get_month_days() if day not in used_days)
		added = 0
		for request in get_shared_requests(self.missionary, self.prayer_team):
			if request.name in used_requests:
				continue
			day = next(free, None)
			if not day:
				break
			self.append(
				"days",
				{
					"day": day,
					"focus_type": "Request",
					"prayer_request": request.name,
					"focus": request.request_title,
				},
			)
			added += 1
		self.save()
		return added

	def get_month_days(self) -> list[date]:
		month = getdate(self.month)
		return [add_days(month, n) for n in range(calendar.monthrange(month.year, month.month)[1])]

	def get_weeks(self) -> list[list[dict | None]]:
		"""The month as weeks from Sunday, each day with its focus row; None outside the month."""
		focus = {getdate(row.day): row for row in self.days}
		days = self.get_month_days()
		lead = (days[0].weekday() + 1) % 7
		cells = [None] * lead + [{"day": day, "row": focus.get(day)} for day in days]
		cells += [None] * (-len(cells) % 7)
		return [cells[n : n + 7] for n in range(0, len(cells), 7)]

	def get_html(self, layout: str = "grid") -> str:
		"""The calendar as HTML: a month *layout* of "grid" to print, or a "list" of days for email."""
		missionary = frappe.db.get_value("Mit Directory Missionaries", self.missionary, "missionary_name")
		weekdays = [
			_(name) for name in ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
		]
		return frappe.render_template(
			TEMPLATE,
			{"doc": self, "layout": layout, "missionary": missionary, "weekdays": weekdays},
		)

	def send(self) -> int:
		"""Email the calendar to each member of the prayer team, and return how many it reached."""
		if not self.prayer_team:
			frappe.throw(_("Choose the prayer team to send the calendar to."))
		if not self.days:
			frappe.throw(_("Add at least one day before you send the calendar."))
		people = [person for person in get_team_people(self.prayer_team) if person["email"]]
		if not people:
			frappe.throw(
				_(
					"No one on the prayer team can get this email. A supporter needs an email address and Email Consent."
				)
			)
		html = self.get_html("list")
		for person in people:
			frappe.sendmail(
				recipients=[person["email"]],
				subject=self.calendar_title,
				message=html,
				reference_doctype=self.doctype,
				reference_name=self.name,
				**get_team_email_options(person),
			)
		self.status, self.sent_on, self.sent_count = "Sent", now_datetime(), len(people)
		self.flags.status_change = True
		self.save()
		return len(people)


@frappe.whitelist(methods=["POST"])
def fill_calendar(name: str) -> int:
	"""Add the missionary's shared requests to the free days of the calendar *name*. Changes data."""
	doc = frappe.get_doc(CALENDAR, name)
	doc.check_permission("write")
	return doc.fill_from_requests()


@frappe.whitelist(methods=["POST"])
def send_calendar(name: str) -> int:
	"""Email the calendar *name* to its prayer team, and return how many it reached. Changes data."""
	doc = frappe.get_doc(CALENDAR, name)
	doc.check_permission("write")
	return doc.send()
