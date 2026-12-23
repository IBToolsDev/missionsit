# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Furlough home, read by the shared module home island.

Who is home now and how far through their time they are, how ready the next furlough is (housing, travel,
a car, insurance, checkups, rest, a debrief and the next term plan), who is coming home next, the churches to
see while home, the supplies to take back to the field, and the furloughs already done. Its attention list
also counts the checklists past due, travel not yet booked, checkups that need a follow up, supplies needed
soon and not bought, and gifts for the field not thanked.
"""

import frappe
from frappe import _, _lt

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

FURLOUGH = "Mit Furlough"
VISIT = "Mit Deputation Church Visit"
CHURCH = "Mit Directory Church"
MISSIONARY = "Mit Directory Missionaries"
CHECKLIST = "Mit Furlough Checklist"
TRAVEL = "Mit Furlough Travel"
MEDICAL = "Mit Furlough Medical Visit"
SUPPLY = "Mit Furlough Field Supply"
# Each part of a furlough the readiness checklist asks for: (label, list, the statuses that count as in
# place, and what else a record must say to count).
READY_PARTS = (
	(_lt("Somewhere to stay"), "Mit Furlough Housing", ("Confirmed", "Moved In", "Moved Out"), {}),
	(_lt("Travel booked"), TRAVEL, ("Booked", "Travelled"), {"direction": "To Home Country"}),
	(_lt("A car to drive"), "Mit Furlough Vehicle Loan", ("Confirmed", "In Use", "Returned"), {}),
	(_lt("Health insurance"), "Mit Furlough Insurance", ("Active",), {"insurance_type": "Health"}),
	(_lt("Checkups booked"), MEDICAL, ("Booked", "Done", "Follow Up Needed"), {}),
	(_lt("Time to rest"), "Mit Furlough Rest", ("Planned", "Booked", "Done"), {}),
	(_lt("A debrief"), "Mit Furlough Debrief", ("Planned", "Done"), {}),
	(_lt("The next term plan shared"), "Mit Furlough Next Term Plan", ("Shared", "Approved"), {}),
)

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
			_("{0} should have come home on {1}.").format(
				names.get(f.missionary, f.missionary), frappe.utils.formatdate(f.start_date)
			)
			if days < 0
			else _("Coming home in {1} days: {0}.").format(names.get(f.missionary, f.missionary), days)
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
		headline_reads=FURLOUGH,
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
			mh.money_stat(
				_("Extra support needed"),
				[(f.additional_support_target, f.currency) for f in targets],
				FURLOUGH,
				{"status": ["in", ["Planned", "On Furlough"]]},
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
			_ready(current + planned, names),
			_coming(planned, names),
			_visits(targets),
			_supplies(targets),
			_past(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Furlough, for this home and the Overview."""
	today = mh.today()
	# What was planned for a cancelled furlough no longer waits on anybody.
	going_ahead = _not_cancelled()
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
			{"status": "Open", "due_date": mh.before(today), **going_ahead},
			"list-checks",
		),
		mh.attention(
			_("Travel in the next {0} days not yet booked").format(SETTINGS.ending_days),
			TRAVEL,
			{
				"status": "Planning",
				"travel_date": ["between", [today, mh.days_ahead(SETTINGS.ending_days)]],
				**going_ahead,
			},
			"plane",
		),
		mh.attention(
			_("Field supplies needed within two weeks not bought"),
			SUPPLY,
			{"status": "To Buy", "need_by": mh.on_or_before(mh.days_ahead(14)), **going_ahead},
			"shopping-bag",
		),
		mh.attention(
			_("Gifts for the field not thanked"),
			SUPPLY,
			{"source": "Gift", "thank_you_sent": 0, "status": ["!=", "Not Needed"]},
			"heart-handshake",
		),
		mh.attention(
			_("Checkups that need a follow up"),
			MEDICAL,
			{"status": "Follow Up Needed", **going_ahead},
			"stethoscope",
		),
	]


def _not_cancelled() -> dict:
	"""A filter that leaves out the records of the reader's cancelled furloughs."""
	cancelled = [f.name for f in mh.rows(FURLOUGH, {"status": "Cancelled"})]
	return {"furlough": ["not in", cancelled]} if cancelled else {}


def _span(f) -> str:
	return mh.date_range(f.start_date, f.end_date)


def _home_now(current, names) -> dict:
	"""Each furlough under way: days gone against its length."""
	today = mh.today()
	rows = []
	for f in current:
		start = frappe.utils.getdate(f.start_date) if f.start_date else None
		end = frappe.utils.getdate(f.end_date) if f.end_date else None
		# A furlough saved before the dates were checked can end before it starts.
		length = max((end - start).days + 1, 0) if start and end else 0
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
		reads=FURLOUGH,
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
		reads=VISIT,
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


def _ready(furloughs, names) -> dict | None:
	"""For the furlough under way or the next one planned, which parts of the time home are in place."""
	if not furloughs:
		return None
	f = furloughs[0]
	rows = []
	for label, doctype, in_place, extra in READY_PARTS:
		if not mh.can_read(doctype):
			continue
		filters = {"furlough": f.name, "status": ["in", list(in_place)], **extra}
		rows.append(
			{
				"label": str(label),
				"done": bool(mh.count(doctype, filters)),
				"doctype": doctype,
				"filters": {"furlough": f.name, **extra},
			}
		)
	return mh.section(
		"checklist",
		"ready",
		_("Ready for the time home"),
		note=mh.join(names.get(f.missionary, f.missionary) or f.name, _span(f)),
		rows=rows,
	)


def _supplies(furloughs) -> dict | None:
	"""What is still to buy for the field, the soonest needed first, and how much it comes to."""
	if not mh.can_read(SUPPLY):
		return None
	filters = {"status": "To Buy", **_not_cancelled()}
	if furloughs:
		filters["furlough"] = ["in", [f.name for f in furloughs]]
	to_buy = mh.rows(
		SUPPLY, filters, ["name", "item_name", "category", "quantity", "need_by", "cost", "currency"]
	)
	to_buy.sort(key=lambda r: (r.need_by is None, r.need_by or mh.today()))
	to_thank = mh.count(SUPPLY, {"source": "Gift", "thank_you_sent": 0, "status": ["!=", "Not Needed"]})
	total = mh.amounts_text((r.cost, r.currency) for r in to_buy)
	notes = [
		_("{0} to buy, about {1}.").format(len(to_buy), total) if total else None,
		mh.plural(to_thank, _("1 gift to thank."), _("{0} gifts to thank.")) if to_thank else None,
	]
	today = mh.today()
	return mh.section(
		"list",
		"supplies",
		_("Taking back to the field"),
		area="side",
		count=len(to_buy),
		note=" ".join(n for n in notes if n) or None,
		rows=[
			mh.row(
				r.item_name,
				SUPPLY,
				r.name,
				meta=mh.join(
					_(r.category) if r.category else "",
					_("{0} of them").format(r.quantity) if (r.quantity or 1) > 1 else "",
				),
				amount=r.cost or None,
				currency=r.currency,
				badge=_("Late") if r.need_by and frappe.utils.getdate(r.need_by) < today else None,
				tone="red",
				date=mh.iso(r.need_by),
			)
			for r in to_buy[:6]
		],
		empty=_("Nothing left to buy. Add what you want to take back to the field."),
		more=mh.more(_("All field supplies"), SUPPLY, filters) if len(to_buy) > 6 else None,
	)
