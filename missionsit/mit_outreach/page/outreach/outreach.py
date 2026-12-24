# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Outreach home, read by the shared module home island.

What the gifts are accomplishing on the field: the projects under way, the people reached each
month, the decisions and baptisms that came of it, the groups meeting, the campaigns ahead, the
believers waiting for follow up, and the areas still to reach. Another app, such as EvangelizeIT,
adds the reader's own totals through the `ibt_outreach_totals` hook.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

PROJECT = "Mit Outreach Project"
ACTIVITY = "Mit Outreach Activity"
PARTNER = "Mit Outreach Partner"
CAMPAIGN = "Mit Outreach Campaign"
DECISION = "Mit Outreach Decision"
BAPTISM = "Mit Outreach Baptism"
GROUP = "Mit Outreach Group"
MILESTONE = "Mit Outreach Milestone"
DISCIPLESHIP = "Mit Outreach Discipleship"
TRAINING = "Mit Outreach Training Session"
AREA = "Mit Outreach Target Area"

TOTALS_HOOK = "ibt_outreach_totals"
SETTINGS = ModuleSettings("Mit Configs Outreach Settings")
MEETING_GROUPS = ["Starting", "Meeting"]
WAITING = ["Not Yet", "Following Up"]
AREA_ORDER = ["Unreached", "Engaged", "Group Started", "Church Planted"]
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
	# What is planned for later has not reached anyone yet.
	so_far = {"activity_date": ["between", [months[0], today]]}
	activities = mh.rows(ACTIVITY, so_far, ["name", "activity_date", "attendance", "project"])
	campaigns = mh.rows(
		CAMPAIGN, {"start_date": ["between", [months[0], today]]}, ["name", "start_date", "attendance"]
	)
	reached = sum(a.attendance or 0 for a in activities + campaigns)
	active = mh.rows(PROJECT, {"status": "Active"}, ["name"])
	this_year = {"decision_date": [">=", months[0]]}
	decisions = mh.count(DECISION, this_year)
	baptisms = mh.count(BAPTISM, {"baptism_date": [">=", months[0]]})

	if decisions:
		headline = _("{0} and {1} in the last year.").format(
			mh.plural(decisions, _("1 decision"), _("{0} decisions")),
			mh.plural(baptisms, _("1 baptism"), _("{0} baptisms")),
		)
	elif activities:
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
			"Report what the funds are accomplishing on the field: projects and activities, the "
			"decisions, baptisms and groups that come of them, and the leaders being trained."
		),
		headline=headline,
		headline_reads=ACTIVITY,
		stats=[
			mh.stat(
				_("Active projects"), len(active), PROJECT, {"status": "Active"}, hint=_("under way now")
			),
			mh.stat(
				_("People reached"),
				reached,
				ACTIVITY,
				so_far,
				hint=_("at activities and campaigns, the last 12 months"),
			),
			mh.stat(_("Decisions"), decisions, DECISION, this_year, hint=_("the last 12 months")),
			mh.stat(
				_("Baptisms"),
				baptisms,
				BAPTISM,
				{"baptism_date": [">=", months[0]]},
				hint=_("the last 12 months"),
			),
			mh.stat(
				_("Groups meeting"),
				mh.count(GROUP, {"status": ["in", MEETING_GROUPS]}),
				GROUP,
				{"status": ["in", MEETING_GROUPS]},
				hint=_("Bible studies and house churches"),
			),
		],
		actions=[
			mh.action(_("Log an activity"), ACTIVITY, "plus", primary=True),
			mh.action(_("Record a decision"), DECISION, "heart"),
			mh.action(_("New project"), PROJECT, "folder-plus"),
		],
		attention_rows=get_attention(active),
		sections=[
			*_totals_from_other_apps(months),
			_trend(activities, campaigns, months),
			_projects(),
			_campaigns(today),
			_follow_up(),
			_recent(),
			_areas(),
			_partners(),
		],
	)


def _totals_from_other_apps(months: list) -> list[dict]:
	"""A block of figures for each `ibt_outreach_totals` hook that has any: the reader's own totals
	in that app for the page's 12 months. A hook that fails is logged and left out."""
	from_date, to_date = str(months[0]), str(mh.today())
	blocks = []
	for index, path in enumerate(frappe.get_hooks(TOTALS_HOOK)):
		messages = len(frappe.local.message_log)
		try:
			totals = frappe.get_attr(path)(frappe.session.user, from_date, to_date)
			rows = [mh.stat(str(total["label"]), int(total["value"])) for total in totals]
			app = path.split(".")[0]
			title = (frappe.get_hooks("app_title", app_name=app) or [app])[0]
		except Exception:
			# frappe.throw leaves its message, which the page would show as an error dialog.
			del frappe.local.message_log[messages:]
			# The page is a GET request, which Frappe rolls back at its end.
			frappe.log_error(title=_("Outreach totals from {0} failed").format(path), defer_insert=True)
			continue
		if rows:
			blocks.append(
				mh.section(
					"stats",
					f"totals-{index}",
					title,
					rows=rows,
					note=_("Your own totals in the last 12 months."),
					card=True,
				)
			)
	return blocks


def get_attention(active: list | None = None) -> list:
	"""The work waiting on the reader in Outreach, for this home and the Overview. *active* is the active
	projects, when the caller has them already."""
	today = mh.today()
	months = mh.month_keys()
	if active is None:
		active = mh.rows(PROJECT, {"status": "Active"}, ["name"])
	return [
		mh.attention(
			_("Decisions with no follow up after {0} days").format(SETTINGS.follow_up_days),
			DECISION,
			{"status": "Not Yet", "decision_date": mh.before(mh.days_ago(SETTINGS.follow_up_days))},
			"heart",
		),
		mh.attention(
			_("Discipleship meetings overdue"),
			DISCIPLESHIP,
			{"status": "Active", "next_meeting_on": mh.before(today)},
			"footprints",
		),
		mh.attention(
			_("Milestones past their target date"),
			MILESTONE,
			{"status": "Planned", "target_date": mh.before(today)},
			"milestone",
		),
		_quiet_projects(active),
		mh.attention(
			_("Active projects past their target date"),
			PROJECT,
			{"status": "Active", "target_date": mh.before(today)},
			"calendar-x",
		),
		mh.attention(_("Projects on hold"), PROJECT, {"status": "On Hold"}, "circle-pause"),
		mh.attention(
			_("Activities with no attendance recorded"),
			ACTIVITY,
			{"activity_date": ["between", [months[0], today]], "attendance": 0},
			"users",
		),
		mh.attention(
			_("Training sessions held with no one marked as came"),
			TRAINING,
			{"status": "Held", "attendance": 0},
			"graduation-cap",
		),
	]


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
				{
					"project": ["in", names],
					"activity_date": ["between", [mh.days_ago(SETTINGS.quiet_days), mh.today()]],
				},
				["name", "project"],
			)
		}
		if names
		else set()
	)
	quiet = [n for n in names if n not in busy]
	return {
		"label": _("Active projects with nothing logged in {0} days").format(SETTINGS.quiet_days),
		"doctype": PROJECT,
		"filters": {"name": ["in", quiet]} if quiet else {},
		"icon": "activity",
		"count": len(quiet),
	}


def _trend(activities, campaigns, months) -> dict:
	at_activities = mh.by_month(activities, "activity_date", months, lambda a: a.attendance or 0)
	at_campaigns = mh.by_month(campaigns, "start_date", months, lambda c: c.attendance or 0)
	return mh.section(
		"chart",
		"trend",
		_("People reached each month"),
		area="full",
		reads=(ACTIVITY, CAMPAIGN),
		labels=mh.month_labels(months),
		values=[a + c for a, c in zip(at_activities, at_campaigns, strict=True)],
		type="bar",
		total_label=_("people at activities and campaigns in the last 12 months"),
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
		_("Partners"),
		area="side",
		reads=PARTNER,
		rows=mh.bar_rows(PARTNER, "partner_type", {"status": "Active"}),
		total_label=_("active partners"),
		empty=_("No active partners yet."),
		card=True,
	)


def _campaigns(today) -> dict:
	found = mh.rows(
		CAMPAIGN,
		{"status": ["in", ["Planned", "Running"]]},
		["name", "campaign_name", "campaign_type", "start_date", "end_date", "place", "status"],
		# A campaign without an End Date is still ahead until the day it starts.
		or_filters={"start_date": [">=", today], "end_date": [">=", today]},
		order_by="start_date asc",
		limit=6,
	)
	return mh.section(
		"days",
		"campaigns",
		_("Campaigns coming up"),
		reads=CAMPAIGN,
		rows=[
			{
				"date": mh.iso(c.start_date),
				"title": c.campaign_name,
				"meta": mh.join(
					_(c.campaign_type) if c.campaign_type else "",
					c.place,
					_("Running") if c.status == "Running" else mh.date_range(c.start_date, c.end_date),
				),
				"icon": "megaphone",
				"doctype": CAMPAIGN,
				"name": c.name,
			}
			for c in found
		],
		empty=_("No campaigns ahead."),
	)


def _follow_up() -> dict:
	found = mh.rows(
		DECISION,
		{"status": ["in", WAITING]},
		["name", "person_name", "decision_type", "decision_date", "follow_up_by", "status"],
		order_by="decision_date asc",
		limit=6,
	)
	return mh.section(
		"list",
		"follow_up",
		_("Waiting for follow up"),
		area="side",
		rows=[
			mh.row(
				d.person_name,
				DECISION,
				d.name,
				meta=mh.join(_(d.decision_type) if d.decision_type else "", d.follow_up_by),
				badge=d.status,
				tone="orange" if d.status == "Not Yet" else "accent",
				date=mh.iso(d.decision_date),
			)
			for d in found
		],
		empty=_("Everyone who made a decision is being followed up."),
		more=mh.more(_("All decisions"), DECISION),
	)


def _areas() -> dict:
	return mh.section(
		"bars",
		"areas",
		_("Target areas"),
		area="side",
		reads=AREA,
		rows=mh.bar_rows(AREA, "status", order=AREA_ORDER),
		total_label=_("areas to reach"),
		empty=_("No target areas yet. Add the villages or people groups you mean to reach."),
		card=True,
	)
