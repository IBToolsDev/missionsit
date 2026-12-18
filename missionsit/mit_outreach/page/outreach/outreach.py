# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Outreach home, read by the shared module home island.

What the gifts are accomplishing on the field: the projects under way, the work done each
month and the people it reached, and the partners who stand alongside.
"""

import frappe
from frappe import _

from missionsit import module_home as mh

PROJECT = "Mit Outreach Project"
ACTIVITY = "Mit Outreach Activity"
PARTNER = "Mit Outreach Partner"
MISSIONARY = "Mit Directory Missionaries"

QUIET_DAYS = 90
PROJECT_TONE = {
	"Active": "green",
	"Planning": "accent",
	"On Hold": "orange",
	"Completed": "gray",
	"Closed": "gray",
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	months = mh.month_keys()
	activities = mh.rows(
		ACTIVITY, {"activity_date": [">=", months[0]]}, ["name", "activity_date", "attendance", "project"]
	)
	reached = sum(a.attendance or 0 for a in activities)
	active = mh.rows(PROJECT, {"status": "Active"}, ["name"])

	if activities:
		headline = _("{0} gatherings in the last year, reaching {1} people.").format(
			len(activities), f"{reached:,}"
		)
	elif active:
		headline = mh.plural(len(active), _("1 project is under way."), _("{0} projects are under way."))
	else:
		headline = _("No outreach recorded yet. Add the work your support makes possible.")

	return mh.home(
		module="outreach",
		title=_("Outreach"),
		icon="heart-handshake",
		sidebar="Outreach",
		lede=_(
			"Report what the funds are accomplishing on the field: projects, activities and the "
			"ministry partners behind them."
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Active projects"), len(active), PROJECT, {"status": "Active"}, hint=_("under way now")
			),
			mh.stat(
				_("This month"),
				mh.count(ACTIVITY, {"activity_date": [">=", mh.days_ago(30)]}),
				ACTIVITY,
				{"activity_date": [">=", mh.days_ago(30)]},
				hint=_("activities in the last 30 days"),
			),
			mh.stat(
				_("Activities"),
				len(activities),
				ACTIVITY,
				{"activity_date": [">=", months[0]]},
				hint=_("the last 12 months"),
			),
			mh.stat(
				_("People reached"),
				reached,
				ACTIVITY,
				{"activity_date": [">=", months[0]]},
				hint=_("attendance, the last 12 months"),
			),
			mh.stat(
				_("Active partners"),
				mh.count(PARTNER, {"status": "Active"}),
				PARTNER,
				{"status": "Active"},
				hint=_("working with you now"),
			),
		],
		actions=[
			mh.action(_("Log an activity"), ACTIVITY, "plus", primary=True),
			mh.action(_("New project"), PROJECT, "folder-plus"),
			mh.action(_("Add a partner"), PARTNER, "handshake"),
		],
		attention_rows=[
			_quiet_projects(active),
			mh.attention(
				_("Active projects past their target date"),
				PROJECT,
				{"status": "Active", "target_date": ["<", today]},
				"calendar-x",
			),
			mh.attention(_("Projects on hold"), PROJECT, {"status": "On Hold"}, "circle-pause"),
			mh.attention(
				_("Activities with no attendance recorded"),
				ACTIVITY,
				{"activity_date": [">=", months[0]], "attendance": 0},
				"users",
			),
		],
		sections=[
			_trend(activities, months),
			_projects(),
			_recent(),
			_partners(),
		],
	)


def _quiet_projects(active) -> dict | None:
	"""Active projects with nothing logged in ninety days, so the report does not go stale."""
	if not mh.can_read(PROJECT):
		return None
	names = [p.name for p in active]
	busy = (
		{
			a.project
			for a in mh.rows(
				ACTIVITY,
				{"project": ["in", names], "activity_date": [">=", mh.days_ago(QUIET_DAYS)]},
				["name", "project"],
			)
		}
		if names
		else set()
	)
	quiet = [n for n in names if n not in busy]
	return {
		"label": _("Active projects with nothing logged in {0} days").format(QUIET_DAYS),
		"doctype": PROJECT,
		"filters": {"name": ["in", quiet]} if quiet else {},
		"icon": "activity",
		"count": len(quiet),
	}


def _trend(activities, months) -> dict:
	return mh.section(
		"chart",
		"trend",
		_("People reached each month"),
		area="full",
		labels=mh.month_labels(months),
		values=mh.by_month(activities, "activity_date", months, lambda a: a.attendance or 0),
		type="bar",
		total_label=_("people at activities in the last 12 months"),
		empty=_("No attendance recorded in the last 12 months."),
	)


def _projects() -> dict:
	found = mh.rows(
		PROJECT,
		{"status": ["in", ["Active", "Planning", "On Hold"]]},
		["name", "project_name", "project_type", "status", "city", "country", "missionary", "target_date"],
		order_by="modified desc",
		limit=8,
	)
	counts, last = {}, {}
	if found:
		for a in mh.rows(
			ACTIVITY, {"project": ["in", [p.name for p in found]]}, ["name", "project", "activity_date"]
		):
			counts[a.project] = counts.get(a.project, 0) + 1
			if a.activity_date and (a.project not in last or a.activity_date > last[a.project]):
				last[a.project] = a.activity_date
	order = {"Active": 0, "Planning": 1, "On Hold": 2}
	found.sort(key=lambda p: order.get(p.status, 3))
	return mh.section(
		"list",
		"projects",
		_("Projects"),
		rows=[
			mh.row(
				p.project_name,
				PROJECT,
				p.name,
				meta=mh.join(
					_(p.project_type) if p.project_type else "",
					", ".join(x for x in (p.city, p.country) if x),
					mh.plural(counts.get(p.name, 0), _("1 activity"), _("{0} activities")),
				),
				badge=p.status,
				tone=PROJECT_TONE.get(p.status),
				date=mh.iso(last.get(p.name)),
			)
			for p in found
		],
		empty=_("No projects yet. A church plant, a school or a camp: add the work the support goes to."),
		more=mh.more(_("All projects"), PROJECT),
	)


def _recent() -> dict:
	found = mh.rows(
		ACTIVITY,
		{},
		["name", "activity_name", "activity_type", "project", "location", "attendance", "activity_date"],
		order_by="activity_date desc, creation desc",
		limit=6,
	)
	return mh.section(
		"list",
		"recent",
		_("Latest activities"),
		area="side",
		rows=[
			mh.row(
				a.activity_name,
				ACTIVITY,
				a.name,
				meta=mh.join(
					_(a.activity_type) if a.activity_type else "",
					a.project or a.location,
					mh.plural(a.attendance, _("1 attended"), _("{0} attended")) if a.attendance else "",
				),
				date=mh.iso(a.activity_date),
			)
			for a in found
		],
		empty=_("No activities logged yet."),
		more=mh.more(_("All activities"), ACTIVITY),
	)


def _partners() -> dict:
	return mh.section(
		"bars",
		"partners",
		_("Ministry partners"),
		area="side",
		rows=mh.bar_rows(PARTNER, "partner_type", {"status": "Active"}),
		total_label=_("active partners"),
		empty=_("No active partners yet."),
		card=True,
	)
