# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Deputation home, read by the shared module home island.

The road ahead (visits by day, each with its follow-up to plan), how far each itinerary has
come against its target, how far support has come against its goal, the churches still to hear
back from, the church questionnaires still to answer, how the visits went, and the presentations to
take along.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

VISIT = "Mit Deputation Church Visit"
TASK = "Mit Correspondence Ministry Task"
SCHEDULE = "Mit Deputation Schedule"
PRESENTATION = "Mit Deputation Presentation"
LOG = "Mit Deputation Log"
REQUEST = "Mit Deputation Meeting Request"
GOAL = "Mit Deputation Support Goal"
OFFERING = "Mit Deputation Love Offering"
CONFERENCE = "Mit Deputation Missions Conference"
MATERIAL = "Mit Deputation Material"
QUESTIONNAIRE = "Mit Deputation Questionnaire"
QUESTION = "Mit Deputation Questionnaire Question"
TO_ANSWER = ["Received", "Answering"]
WAITING = ["Contacted", "Awaiting Reply"]
CHURCH = "Mit Directory Church"
PLAN_API = "missionsit.mit_overview.page.overview.overview.plan_action"

SETTINGS = ModuleSettings("Mit Configs Deputation Settings")
OUTCOME_COLORS = {
	"Positive": "#3e7a5c",
	"Follow-up Needed": "#a8741c",
	"Neutral": "#9ca3af",
	"Negative": "#c33a3a",
}
VISIT_ICONS = {
	"Sunday Service": "church",
	"Meeting with Pastor": "user-round",
	"Mission Committee": "users",
	"Presentation": "presentation",
	"Furlough Report": "luggage",
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	year_ago = mh.days_ago(365)
	ahead = {"status": "Planned", "visit_date": ["between", [today, mh.days_ahead(SETTINGS.ahead_days)]]}
	planned = mh.count(VISIT, ahead)
	completed = mh.rows(VISIT, {"status": "Completed", "visit_date": [">=", year_ago]}, ["name", "outcome"])
	positive = sum(1 for v in completed if v.outcome == "Positive")

	if planned:
		headline = (
			_("1 church visit in the next {0} days.").format(SETTINGS.ahead_days)
			if planned == 1
			else _("{0} church visits in the next {1} days.").format(planned, SETTINGS.ahead_days)
		)
	else:
		headline = _("No visits booked for the next {0} days. Time to call a pastor.").format(
			SETTINGS.ahead_days
		)

	return mh.home(
		module="deputation",
		title=_("Deputation"),
		icon="handshake",
		sidebar="Deputation",
		lede=_("Plan an itinerary, schedule visits, and reuse the presentations you take with you."),
		headline=headline,
		headline_reads=VISIT,
		stats=[
			mh.stat(
				_("Visits ahead"), planned, VISIT, ahead, hint=_("next {0} days").format(SETTINGS.ahead_days)
			),
			mh.stat(
				_("Visited this year"),
				len(completed),
				VISIT,
				{"status": "Completed", "visit_date": [">=", year_ago]},
				hint=_("the last 12 months"),
			),
			mh.stat(
				_("Went well"),
				positive,
				VISIT,
				{"status": "Completed", "outcome": "Positive", "visit_date": [">=", year_ago]},
				hint=_("{0}% of visits").format(round(positive / len(completed) * 100))
				if completed
				else None,
			),
			_support_stat(),
			mh.stat(
				_("Waiting to hear back"),
				mh.count(REQUEST, {"status": ["in", WAITING]}),
				REQUEST,
				{"status": ["in", WAITING]},
				hint=_("meeting requests"),
			),
		],
		actions=[
			mh.action(_("Book a visit"), VISIT, "calendar-plus", primary=True),
			mh.action(_("Ask a church"), REQUEST, "phone-outgoing"),
			mh.action(_("Add a log"), LOG, "notebook-pen"),
		],
		attention_rows=get_attention(),
		sections=[
			_road_ahead(),
			_support_goals(),
			_itineraries(),
			_questionnaires(),
			_outcomes(year_ago),
			_presentations(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Deputation, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(
			_("Churches to follow up with today"),
			REQUEST,
			{"status": ["in", WAITING], "next_follow_up": mh.on_or_before(today)},
			"phone-forwarded",
		),
		mh.attention(
			_("Churches that said yes, with no visit booked"),
			REQUEST,
			{"status": "Accepted", "church_visit": ["is", "not set"]},
			"calendar-plus",
		),
		mh.attention(
			_("Conference applications due in the next two weeks"),
			CONFERENCE,
			{"status": "Considering", "application_deadline": ["between", [today, mh.days_ahead(14)]]},
			"megaphone",
		),
		mh.attention(
			_("Questionnaires due within a week"),
			QUESTIONNAIRE,
			{"status": ["in", TO_ANSWER], "due_on": mh.on_or_before(mh.days_ahead(7))},
			"file-question-mark",
		),
		mh.attention(
			_("Love offerings with no thank-you sent"),
			OFFERING,
			{"thank_you_sent": 0},
			"mail",
		),
		mh.attention(
			_("Materials run out"),
			MATERIAL,
			{"status": "Active", "on_hand": ["<=", 0]},
			"package-x",
		),
		mh.attention(
			_("Past visits still marked planned"),
			VISIT,
			{"status": "Planned", "visit_date": ["<", today]},
			"calendar-x",
		),
		mh.attention(
			_("Visits needing follow-up with no task"),
			VISIT,
			{"status": "Completed", "outcome": "Follow-up Needed", "follow_up_task": ["is", "not set"]},
			"phone-forwarded",
		),
		mh.attention(
			_("Completed visits with no outcome"),
			VISIT,
			{"status": "Completed", "outcome": ["is", "not set"]},
			"circle-question-mark",
		),
	]


def _road_ahead() -> dict:
	"""Planned visits in the next sixty days by day, each with its follow-up to plan."""
	today = mh.today()
	found = mh.rows(
		VISIT,
		{"status": "Planned", "visit_date": ["between", [today, mh.days_ahead(SETTINGS.ahead_days)]]},
		["name", "church", "visit_date", "visit_type", "follow_up_task"],
		order_by="visit_date asc",
		limit=20,
	)
	churches = mh.titles(CHURCH, "church_name", [v.church for v in found])
	can_plan = frappe.has_permission(TASK, "create")
	return mh.section(
		"days",
		"ahead",
		_("The road ahead"),
		rows=[
			{
				"date": mh.iso(v.visit_date),
				"title": churches.get(v.church, v.church) or _("Church to be set"),
				"kind": v.visit_type or "Church visit",
				"icon": VISIT_ICONS.get(v.visit_type, "church"),
				"doctype": VISIT,
				"name": v.name,
				"action": {
					**mh.row_action(
						_("Plan follow-up"),
						PLAN_API,
						{
							"doctype": VISIT,
							"name": v.name,
							"kind": "Church visit",
							"date": mh.iso(v.visit_date),
						},
						_("Follow-up planned"),
						"phone-forwarded",
					),
					"already": bool(v.follow_up_task),
				}
				if can_plan
				else None,
			}
			for v in found
		],
		empty=_("Nothing booked in the next {0} days.").format(SETTINGS.ahead_days),
		more=mh.more(_("All planned visits"), VISIT, {"status": "Planned"}),
	)


def _active_goals():
	return mh.rows(
		GOAL,
		{"status": ["in", ["Active", "Reached"]]},
		[
			"name",
			"goal_name",
			"missionary",
			"monthly_goal",
			"pledged_monthly",
			"currency",
			"target_date",
			"status",
		],
		order_by="modified desc",
		limit=4,
	)


def _support_stat() -> dict | None:
	"""How far the reader's support has come, when they have a goal."""
	goals = _active_goals() if mh.can_read(GOAL) else []
	if len(goals) != 1 or not goals[0].monthly_goal:
		return None
	goal = goals[0]
	return mh.stat(
		_("Support raised"),
		f"{min(100, round((goal.pledged_monthly or 0) / goal.monthly_goal * 100))}%",
		GOAL,
		{"name": goal.name},
		hint=_("of the monthly goal"),
	)


def _support_goals() -> dict | None:
	"""Monthly support pledged against each goal."""
	if not mh.can_read(GOAL):
		return None
	goals = _active_goals()
	return mh.section(
		"progress",
		"support",
		_("Support raised"),
		area="side",
		money=True,
		rows=[
			{
				"title": g.goal_name or g.name,
				"doctype": GOAL,
				"name": g.name,
				"meta": mh.join(
					_("a month"),
					_("by {0}").format(frappe.format(g.target_date, {"fieldtype": "Date"}))
					if g.target_date
					else None,
					_(g.status) if g.status != "Active" else None,
				),
				"value": g.pledged_monthly or 0,
				"target": g.monthly_goal or 0,
				"currency": g.currency,
			}
			for g in goals
		],
		empty=_("No support goal yet. Set the monthly support you need to reach the field."),
		more=mh.more(_("All support goals"), GOAL),
	)


def _itineraries() -> dict:
	"""Each open itinerary: churches visited against its target."""
	schedules = mh.rows(
		SCHEDULE,
		{"status": ["in", ["Planning", "Active"]]},
		["name", "schedule_name", "region", "start_date", "end_date", "target_churches", "status"],
		order_by="start_date asc",
		limit=6,
	)
	visited, booked = {}, {}
	if schedules:
		for v in mh.rows(
			VISIT,
			{"schedule": ["in", [s.name for s in schedules]], "status": ["!=", "Cancelled"]},
			["name", "schedule", "church", "status"],
		):
			bucket = visited if v.status == "Completed" else booked
			bucket.setdefault(v.schedule, set()).add(v.church or v.name)

	return mh.section(
		"progress",
		"itineraries",
		_("Itineraries"),
		area="side",
		rows=[
			{
				"title": s.schedule_name or s.name,
				"doctype": SCHEDULE,
				"name": s.name,
				"meta": mh.join(s.region, mh.date_range(s.start_date, s.end_date), _(s.status)),
				"value": len(visited.get(s.name, ())),
				"target": s.target_churches or 0,
				"note": mh.plural(
					len(booked.get(s.name, ())), _("1 more church booked."), _("{0} more churches booked.")
				)
				if booked.get(s.name)
				else None,
			}
			for s in schedules
		],
		empty=_("No itinerary in planning. An itinerary groups visits in a region toward a target."),
		more=mh.more(_("All itineraries"), SCHEDULE),
	)


def _outcomes(since) -> dict:
	rows = mh.bar_rows(
		VISIT,
		"outcome",
		{"status": "Completed", "visit_date": [">=", since]},
		order=list(OUTCOME_COLORS),
	)
	for r in rows:
		outcome = r["filters"].get("outcome")
		r["color"] = OUTCOME_COLORS.get(outcome) if isinstance(outcome, str) else None
	return mh.section(
		"bars",
		"outcomes",
		_("How the visits went"),
		area="side",
		reads=VISIT,
		rows=rows,
		total_label=_("visits in the last 12 months"),
		empty=_("No completed visits in the last 12 months."),
		card=True,
	)


def _presentations() -> dict:
	found = mh.rows(
		PRESENTATION,
		{"status": ["!=", "Archived"]},
		["name", "presentation_name", "presentation_type", "status", "modified"],
		order_by="modified desc",
		limit=5,
	)
	return mh.section(
		"list",
		"presentations",
		_("Presentations"),
		rows=[
			mh.row(
				r.presentation_name,
				PRESENTATION,
				r.name,
				meta=_(r.presentation_type) if r.presentation_type else "",
				badge=r.status if r.status != "Active" else None,
				tone="orange" if r.status == "Draft" else None,
			)
			for r in found
		],
		empty=_("No presentations yet. Add the slides, video or display board you take to churches."),
		more=mh.more(_("All presentations"), PRESENTATION),
	)


def _questionnaires() -> dict:
	"""Questionnaires still to answer, the soonest due first, with how many questions are answered."""
	filters = {"status": ["in", TO_ANSWER]}
	total = mh.count(QUESTIONNAIRE, filters)
	fields = ["name", "questionnaire_title", "church", "due_on"]
	# Those with a due date, soonest first, then those with none.
	found = mh.rows(
		QUESTIONNAIRE, {**filters, "due_on": ["is", "set"]}, fields, order_by="due_on asc", limit=5
	)
	if len(found) < 5:
		found += mh.rows(
			QUESTIONNAIRE,
			{**filters, "due_on": ["is", "not set"]},
			fields,
			order_by="creation asc",
			limit=5 - len(found),
		)
	churches = mh.titles(CHURCH, "church_name", [r.church for r in found])
	answered = _answered_counts([r.name for r in found])
	today, soon = mh.today(), mh.days_ahead(7)
	rows = []
	for r in found:
		done, asked = answered.get(r.name, (0, 0))
		due = frappe.utils.getdate(r.due_on) if r.due_on else None
		late = bool(due and due < today)
		rows.append(
			mh.row(
				churches.get(r.church, r.church),
				QUESTIONNAIRE,
				r.name,
				meta=mh.join(
					r.questionnaire_title,
					_("{0} of {1} answered").format(done, asked) if asked else _("No questions entered"),
				),
				badge=_("Late") if late else (_("Due soon") if due and due <= soon else None),
				tone="red" if late else "orange",
				date=mh.iso(r.due_on),
			)
		)
	return mh.section(
		"list",
		"questionnaires",
		_("Questionnaires to answer"),
		area="side",
		reads=QUESTIONNAIRE,
		count=total,
		rows=rows,
		empty=_("No questionnaires waiting. When a church sends one, add it here."),
		more=mh.more(_("All questionnaires"), QUESTIONNAIRE, filters) if total > len(found) else None,
	)


def _answered_counts(names: list[str]) -> dict[str, tuple[int, int]]:
	"""For each questionnaire in *names*, how many of its questions have an answer, and how many there are."""
	counts = {}
	if names:
		for row in frappe.get_all(
			QUESTION,
			filters={"parent": ["in", names], "parenttype": QUESTIONNAIRE},
			fields=["parent", "answer"],
		):
			done, asked = counts.get(row.parent, (0, 0))
			counts[row.parent] = (done + bool((row.answer or "").strip()), asked + 1)
	return counts
