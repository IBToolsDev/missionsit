# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Furlough home, read by the shared module home island.

Who is home now and how far through their time they are, who is coming home next, the churches
to see while home, and the furloughs already done. Its attention list also counts the checklists
past due, travel not yet booked, and checkups that need a follow up.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

FURLOUGH = "Mit Furlough"
VISIT = "Mit Deputation Church Visit"
CHURCH = "Mit Directory Church"
MISSIONARY = "Mit Directory Missionaries"
CHECKLIST = "Mit Furlough Checklist"
TRAVEL = "Mit Furlough Travel"
MEDICAL = "Mit Furlough Medical Visit"

SETTINGS = ModuleSettings("Mit Configs Furlough Settings")


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	current = mh.rows(
		FURLOUGH,
		{"status": "On Furlough"},
		[
			"name",
			"missionary",
			"furlough_type",
			"home_base",
			"start_date",
			"end_date",
			"additional_support_target",
			"currency",
			"goals",
		],
		order_by="end_date asc",
	)
	planned = mh.rows(
		FURLOUGH,
		{"status": "Planned"},
		[
			"name",
			"missionary",
			"furlough_type",
			"home_base",
			"start_date",
			"end_date",
			"additional_support_target",
			"currency",
		],
		order_by="start_date asc",
	)
	names = mh.titles(MISSIONARY, "missionary_name", [f.missionary for f in current + planned])
	targets = current + planned
	target_total = sum(f.additional_support_target or 0 for f in targets)

	if current:
		f = current[0]
		headline = (
			_("Home on furlough: {0}.").format(names.get(f.missionary, f.missionary))
			if len(current) == 1
			else _("{0} missionaries are home on furlough.").format(len(current))
		)
	elif planned and planned[0].start_date:
		f = planned[0]
		days = (frappe.utils.getdate(f.start_date) - today).days
		headline = (
			_("Coming home in {1} days: {0}.").format(names.get(f.missionary, f.missionary), days)
			if days > 1
			else _("Coming home tomorrow: {0}.").format(names.get(f.missionary, f.missionary))
			if days == 1
			else _("Coming home today: {0}.").format(names.get(f.missionary, f.missionary))
		)
	else:
		headline = _("No furlough planned. Plan the time home well before it comes.")

	coming = {"status": "Planned", "start_date": ["between", [mh.today(), mh.days_ahead(SETTINGS.soon_days)]]}
	return mh.home(
		module="furlough",
		title=_("Furlough"),
		icon="luggage",
		sidebar="Furlough",
		lede=_(
			"Plan your time home: the dates, where you stay, travel, checkups, rest and the plan for the next term."
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Home now"), len(current), FURLOUGH, {"status": "On Furlough"}, hint=_("on furlough today")
			),
			mh.stat(_("Planned"), len(planned), FURLOUGH, {"status": "Planned"}, hint=_("furloughs ahead")),
			mh.stat(
				_("Coming home soon"),
				mh.count(FURLOUGH, coming),
				FURLOUGH,
				coming,
				hint=_("in the next {0} days").format(SETTINGS.soon_days),
			),
			mh.stat(
				_("Extra support needed"),
				target_total,
				FURLOUGH,
				{"status": ["in", ["Planned", "On Furlough"]]},
				money=True,
				currency=mh.one_currency(targets),
				hint=_("a month, while home"),
			),
			mh.stat(
				_("Church visits while home"),
				mh.count(VISIT, {"furlough": ["in", [f.name for f in targets]], "status": "Planned"})
				if targets
				else 0,
				VISIT,
				{"furlough": ["in", [f.name for f in targets]], "status": "Planned"} if targets else {},
				hint=_("booked for the time home"),
			),
		],
		actions=[
			mh.action(_("Plan a furlough"), FURLOUGH, "plus", primary=True),
			mh.action(_("Book a church visit"), VISIT, "calendar-plus"),
			mh.action(_("Start a checklist"), CHECKLIST, "list-checks"),
		],
		attention_rows=get_attention(),
		sections=[
			_home_now(current, names),
			_coming(planned, names),
			_visits(targets),
			_past(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Furlough, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(
			_("Furloughs ending in the next {0} days").format(SETTINGS.ending_days),
			FURLOUGH,
			{
				"status": "On Furlough",
				"end_date": ["between", [today, mh.days_ahead(SETTINGS.ending_days)]],
			},
			"plane-takeoff",
		),
		mh.attention(
			_("Planned furloughs that should have started"),
			FURLOUGH,
			{"status": "Planned", "start_date": mh.before(today)},
			"calendar-x",
		),
		mh.attention(
			_("Furloughs past their end date"),
			FURLOUGH,
			{"status": "On Furlough", "end_date": mh.before(today)},
			"calendar-check",
		),
		mh.attention(
			_("Planned furloughs with no home base"),
			FURLOUGH,
			{"status": "Planned", "home_base": ["is", "not set"]},
			"house",
		),
		mh.attention(
			_("Checklists past their due date"),
			CHECKLIST,
			{"status": "Open", "due_date": mh.before(today)},
			"list-checks",
		),
		mh.attention(
			_("Travel in the next {0} days not yet booked").format(SETTINGS.ending_days),
			TRAVEL,
			{
				"status": "Planning",
				"travel_date": ["between", [today, mh.days_ahead(SETTINGS.ending_days)]],
			},
			"plane",
		),
		mh.attention(
			_("Checkups that need a follow up"),
			MEDICAL,
			{"status": "Follow Up Needed"},
			"stethoscope",
		),
	]


def _span(f) -> str:
	return mh.date_range(f.start_date, f.end_date)


def _home_now(current, names) -> dict:
	"""Each furlough under way: days gone against its length."""
	today = mh.today()
	rows = []
	for f in current:
		start = frappe.utils.getdate(f.start_date) if f.start_date else None
		end = frappe.utils.getdate(f.end_date) if f.end_date else None
		length = (end - start).days + 1 if start and end else 0
		gone = min(max((today - start).days + 1, 0), length) if start and length else 0
		left = (end - today).days if end else None
		rows.append(
			{
				"title": names.get(f.missionary, f.missionary) or f.name,
				"doctype": FURLOUGH,
				"name": f.name,
				"meta": mh.join(f.home_base, _(f.furlough_type) if f.furlough_type else "", _span(f)),
				"value": gone,
				"target": length,
				"unit": "days",
				"note": (
					mh.plural(left, _("1 day left."), _("{0} days left."))
					if left is not None and left >= 0
					else None
				),
			}
		)
	return mh.section(
		"progress",
		"now",
		_("Home now"),
		rows=rows,
		empty=_("No one is on furlough right now."),
		card=True,
	)


def _coming(planned, names) -> dict:
	soon = [f for f in planned if f.start_date][:6]
	return mh.section(
		"list",
		"coming",
		_("Coming home"),
		area="side",
		rows=[
			mh.row(
				names.get(f.missionary, f.missionary) or f.name,
				FURLOUGH,
				f.name,
				meta=mh.join(f.home_base, _span(f)),
				amount=f.additional_support_target or None,
				currency=f.currency,
				date=mh.iso(f.start_date),
			)
			for f in soon
		],
		empty=_("No furlough planned."),
		more=mh.more(_("All planned"), FURLOUGH, {"status": "Planned"}),
	)


def _visits(furloughs) -> dict:
	"""Churches to see while home: planned visits tied to a current or planned furlough."""
	found = (
		mh.rows(
			VISIT,
			{"furlough": ["in", [f.name for f in furloughs]], "status": "Planned"},
			["name", "church", "visit_date", "visit_type"],
			order_by="visit_date asc",
			limit=10,
		)
		if furloughs
		else []
	)
	churches = mh.titles(CHURCH, "church_name", [v.church for v in found])
	return mh.section(
		"days",
		"visits",
		_("Churches to see while home"),
		rows=[
			{
				"date": mh.iso(v.visit_date),
				"title": churches.get(v.church, v.church) or _("Church to be set"),
				"kind": v.visit_type or "Church visit",
				"icon": "church",
				"doctype": VISIT,
				"name": v.name,
			}
			for v in found
			if v.visit_date
		],
		empty=_("No church visits linked to a furlough yet. Set the furlough on a visit to see it here."),
	)


def _past() -> dict:
	found = mh.rows(
		FURLOUGH,
		{"status": "Completed"},
		["name", "missionary", "home_base", "start_date", "end_date"],
		order_by="end_date desc",
		limit=5,
	)
	names = mh.titles(MISSIONARY, "missionary_name", [f.missionary for f in found])
	return mh.section(
		"list",
		"past",
		_("Past furloughs"),
		area="side",
		rows=[
			mh.row(
				names.get(f.missionary, f.missionary) or f.name,
				FURLOUGH,
				f.name,
				meta=mh.join(f.home_base, _span(f)),
			)
			for f in found
		],
		empty=_("No completed furloughs yet."),
		more=mh.more(_("All completed"), FURLOUGH, {"status": "Completed"}),
	)
