# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Outreach home, read by the shared module home island.

What the gifts are accomplishing on the field: the projects under way, the people reached each
month, the decisions and baptisms that came of it, the groups meeting, the campaigns and training
ahead, the follow-ups to make, the people with none planned, the leaders and the areas still to reach.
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
FOLLOW_UP = "Mit Outreach Follow Up"
BAPTISM = "Mit Outreach Baptism"
GROUP = "Mit Outreach Group"
MILESTONE = "Mit Outreach Milestone"
DISCIPLESHIP = "Mit Outreach Discipleship"
TRAINING = "Mit Outreach Training Session"
AREA = "Mit Outreach Target Area"
LEADER = "Mit Outreach National Leader"

SETTINGS = ModuleSettings("Mit Configs Outreach Settings")
MEETING_GROUPS = ["Starting", "Meeting"]
WAITING = ["Not Yet", "Following Up"]
AREA_ORDER = ["Unreached", "Engaged", "Group Started", "Church Planted"]
LEADER_ORDER = ["Learning", "Serving", "Leading", "Training Others", "Stepped Back"]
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
	# What is planned for later has not happened yet, so it does not count.
	so_far = ["between", [months[0], today]]
	activities = mh.rows(
		ACTIVITY, {"activity_date": so_far}, ["name", "activity_date", "attendance", "project"]
	)
	campaigns = mh.rows(CAMPAIGN, {"start_date": so_far}, ["name", "start_date", "attendance"])
	reached = sum(a.attendance or 0 for a in activities + campaigns)
	active = mh.rows(PROJECT, {"status": "Active"}, ["name"])
	this_year = {"decision_date": so_far}
	decisions = mh.count(DECISION, this_year)
	baptisms = mh.count(BAPTISM, {"baptism_date": so_far})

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
		stats=[
			mh.stat(
				_("Active projects"), len(active), PROJECT, {"status": "Active"}, hint=_("under way now")
			),
			mh.stat(
				_("People reached"),
				reached,
				ACTIVITY,
				{"activity_date": so_far},
				hint=_("at activities and campaigns, the last 12 months"),
			),
			mh.stat(_("Decisions"), decisions, DECISION, this_year, hint=_("the last 12 months")),
			mh.stat(
				_("Baptisms"),
				baptisms,
				BAPTISM,
				{"baptism_date": so_far},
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
			mh.action(_("Log a follow-up"), FOLLOW_UP, "phone-call"),
		],
		attention_rows=get_attention(active),
		sections=[
			_trend(activities, campaigns, months),
			_follow_ups(today),
			_projects(),
			_coming_up(today),
			_areas(),
			_unplanned(),
			_journey(months),
			_recent(),
			_leaders(),
			_partners(),
		],
	)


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
			_("Follow-ups past their date"),
			DECISION,
			{"status": ["in", WAITING], "next_follow_up_on": mh.before(today)},
			"phone-call",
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
			ACTIVITY,
			{"project": ["in", [p.name for p in found]], "activity_date": mh.on_or_before(mh.today())},
			["name", "project", "activity_date"],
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
		{"activity_date": mh.on_or_before(mh.today())},
		["name", "activity_name", "activity_type", "project", "location", "attendance", "activity_date"],
		order_by="activity_date desc, creation desc",
		limit=6,
	)
	projects = mh.titles(PROJECT, "project_name", [a.project for a in found])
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
					projects.get(a.project) or a.location,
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
		rows=mh.bar_rows(PARTNER, "partner_type", {"status": "Active"}),
		total_label=_("active partners"),
		empty=_("No active partners yet."),
		card=True,
	)


def _coming_up(today) -> dict:
	"""The campaigns and training sessions ahead, soonest first. A campaign with no end date counts until the
	day it starts, and after that while it is Running."""
	campaigns = [
		c
		for c in mh.rows(
			CAMPAIGN,
			{"status": ["in", ["Planned", "Running"]]},
			["name", "campaign_name", "campaign_type", "start_date", "end_date", "place", "status"],
			order_by="start_date asc",
		)
		if (c.end_date or c.start_date) >= today or (not c.end_date and c.status == "Running")
	]
	sessions = mh.rows(
		TRAINING,
		{"status": "Planned", "session_date": [">=", today]},
		["name", "session_title", "session_date", "place"],
		order_by="session_date asc",
		limit=6,
	)
	found = [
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
		for c in campaigns
	] + [
		{
			"date": mh.iso(t.session_date),
			"title": t.session_title,
			"meta": mh.join(_("Training Session"), t.place),
			"icon": "graduation-cap",
			"doctype": TRAINING,
			"name": t.name,
		}
		for t in sessions
	]
	return mh.section(
		"days",
		"coming_up",
		_("Campaigns and training coming up"),
		rows=sorted(found, key=lambda row: row["date"] or "")[:6],
		empty=_("No campaigns or training sessions ahead."),
	)


def _follow_ups(today) -> dict:
	"""The next visits and calls to people who made a decision, the late ones first."""
	found = mh.rows(
		DECISION,
		{"status": ["in", WAITING], "next_follow_up_on": ["is", "set"]},
		["name", "person_name", "follow_up_by", "last_follow_up_on", "next_follow_up_on"],
		order_by="next_follow_up_on asc",
		limit=6,
	)
	return mh.section(
		"days",
		"follow_ups",
		_("Follow-ups to make"),
		rows=[
			{
				"date": mh.iso(d.next_follow_up_on),
				"title": d.person_name,
				"meta": mh.join(
					_("Overdue") if d.next_follow_up_on < today else "",
					d.follow_up_by,
					_("Last follow-up {0}").format(mh.date_range(d.last_follow_up_on)),
				),
				"icon": "phone-call",
				"doctype": DECISION,
				"name": d.name,
			}
			for d in found
		],
		empty=_("No follow-ups planned. Set the next one when you log a visit or a call."),
		more=mh.more(_("All follow-ups"), FOLLOW_UP),
	)


def _unplanned() -> dict:
	"""People who made a decision and have no next follow-up, the longest waiting first."""
	found = mh.rows(
		DECISION,
		{"status": ["in", WAITING], "next_follow_up_on": ["is", "not set"]},
		["name", "person_name", "decision_type", "decision_date", "follow_up_by", "status"],
		order_by="decision_date asc",
		limit=6,
	)
	return mh.section(
		"list",
		"unplanned",
		_("No follow-up planned"),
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
		empty=_("Everyone waiting for follow up has a next day."),
		more=mh.more(_("All decisions"), DECISION),
	)


def _journey(months) -> dict:
	"""How many people took each step in the last 12 months."""
	since = ["between", [months[0], mh.today()]]
	steps = [
		(_("Made a decision"), DECISION, {"decision_date": since}),
		(_("Followed up"), DECISION, {"last_follow_up_on": since}),
		(_("Baptized"), BAPTISM, {"baptism_date": since}),
		(_("Began discipleship"), DISCIPLESHIP, {"start_date": since}),
	]
	return mh.section(
		"bars",
		"journey",
		_("From decision to disciple"),
		area="side",
		rows=[
			{"label": label, "value": mh.count(doctype, filters), "doctype": doctype, "filters": filters}
			for label, doctype, filters in steps
			if mh.can_read(doctype)
		],
		note=_("Each step in the last 12 months."),
		empty=_("No decisions recorded in the last 12 months."),
		card=True,
	)


def _leaders() -> dict:
	return mh.section(
		"bars",
		"leaders",
		_("National leaders"),
		area="side",
		rows=mh.bar_rows(LEADER, "status", order=LEADER_ORDER),
		total_label=_("leaders"),
		empty=_("No national leaders yet. Add the people you are training to lead."),
		card=True,
	)


def _areas() -> dict:
	return mh.section(
		"bars",
		"areas",
		_("Target areas"),
		rows=mh.bar_rows(AREA, "status", order=AREA_ORDER),
		total_label=_("areas to reach"),
		empty=_("No target areas yet. Add the villages or people groups you mean to reach."),
		card=True,
	)
