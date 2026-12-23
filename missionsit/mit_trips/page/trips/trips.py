# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Trips home, read by the shared module home island.

Each upcoming trip with how close its team is to fully funded, and who on the team still needs support.
Work waiting: applications, incidents not closed, trips leaving soon with an emergency plan not ready or no
local contact, flights to ticket, activities not ready, and team members who are under funded, behind on
payments, short of requirements or with no one praying for them. Coming up: a day by day list of the next 60 days (trips
leaving and coming home, team meetings, activities and flights). Then the applications waiting for an
answer, the latest news from the trips, and where the money went. The trips map sits under the page
(trips.js).
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant import (
	get_open_requirements,
	get_payment_progress,
	get_payment_schedule,
)

TRIP = "Mit Trips"
APPLICATION = "Mit Trips Application"
PARTICIPANT = "Mit Trips Participant"
# Trip expenses are kept in Stewardship, each naming its trip.
EXPENSE = "Mit Stewardship Expense"
UPDATE = "Mit Trips Update"
INCIDENT = "Mit Trips Incident"
MEETING = "Mit Trips Meeting"
FLIGHT = "Mit Trips Flight"
FLIGHT_LEG = "Mit Trips Flight Leg"
PARTNER_ROW = "Mit Trips Prayer Partner"
ACTIVITY = "Mit Trips Activity"
LOCAL_CONTACT = "Mit Trips Local Contact"
REQUIREMENT_ROW = "Mit Trips Participant Requirement"

UPCOMING = ["Planning", "Open", "Full"]
ON_TEAM = ["Accepted", "Confirmed"]
SETTINGS = ModuleSettings("Mit Configs Trips Settings")

APPLICATION_TONE = {
	"Submitted": "accent",
	"Under Review": "orange",
	"Accepted": "green",
	"Rejected": "gray",
	"Waitlist": "gray",
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	upcoming_filters = {"status": ["in", UPCOMING]}
	trips, team = _trips_and_team()
	to_review = {"status": ["in", ["Submitted", "Under Review"]]}

	away = [t for t in trips if t.start_date and frappe.utils.getdate(t.start_date) <= today]
	ahead = [t for t in trips if t not in away]
	if away:
		headline = _("Under way now: {0}.").format(away[0].trip_name or away[0].name)
	elif ahead:
		nxt = ahead[0]
		headline = (
			_("Next out: {0}, on {1}.").format(
				nxt.trip_name or nxt.name, frappe.utils.formatdate(nxt.start_date, "d MMMM")
			)
			if nxt.start_date
			else _("Next out: {0}, date to be set.").format(nxt.trip_name or nxt.name)
		)
	else:
		headline = _("No trips on the calendar. Plan the next one.")

	return mh.home(
		module="trips",
		title=_("Trips"),
		icon="plane",
		sidebar="Trips",
		lede=_(
			"Short-term missions trips: plans, the team and its training, flights, safety, news and money."
		),
		headline=headline,
		headline_reads=TRIP,
		stats=[
			mh.stat(
				_("Upcoming trips"),
				len(trips),
				TRIP,
				upcoming_filters,
				hint=_("{0} leaving in the next {1} days").format(_count_soon(trips), SETTINGS.soon_days),
			),
			mh.stat(
				_("On the teams"),
				len(team),
				PARTICIPANT,
				{"trip": ["in", [t.name for t in trips]], "status": ["in", ON_TEAM]} if trips else {},
				hint=_("accepted or confirmed"),
			),
			_support_raised(trips, team),
			mh.stat(
				_("Applications to review"),
				mh.count(APPLICATION, to_review),
				APPLICATION,
				to_review,
				hint=_("waiting for an answer"),
			),
			_prayer_partners(trips, team),
		],
		actions=[
			mh.action(_("New trip"), TRIP, "plus", primary=True),
			mh.action(_("Add a participant"), PARTICIPANT, "user-plus"),
			mh.action(_("Record an expense"), EXPENSE, "receipt"),
		],
		attention_rows=get_attention(trips, team),
		sections=[
			_trips(trips, team),
			_team(team, trips),
			_coming_up(trips),
			_applications(),
			_updates(),
			_expenses(),
		],
	)


def get_attention(trips: list | None = None, team: list | None = None) -> list:
	"""The work waiting on the reader in Trips, for this home and the Overview. *trips* and *team* are the
	upcoming trips and their team, when the caller has them already."""
	if trips is None:
		trips, team = _trips_and_team()
	today = mh.today()
	to_review = {"status": ["in", ["Submitted", "Under Review"]]}
	return [
		mh.attention(_("Applications to review"), APPLICATION, to_review, "file-check"),
		mh.attention(
			_("Serious incidents not closed"),
			INCIDENT,
			{"status": ["!=", "Closed"], "severity": ["in", ["High", "Critical"]]},
			"siren",
		),
		mh.attention(_("Incidents to follow up"), INCIDENT, {"status": ["!=", "Closed"]}, "triangle-alert"),
		_no_emergency_plan(trips),
		_no_local_contact(trips),
		mh.attention(
			_("Held flights to ticket this week"),
			FLIGHT,
			{"status": "Held", "ticketing_deadline": mh.on_or_before(mh.days_ahead(7))},
			"plane-takeoff",
		),
		mh.attention(
			_("Activities in the next two weeks not ready"),
			ACTIVITY,
			{"status": "Planned", "activity_date": ["between", [mh.today(), mh.days_ahead(14)]]},
			"list-todo",
		),
		_underfunded(trips, team),
		_not_ready(trips, team),
		_behind_on_payments(trips, team),
		_no_prayer_partner(trips, team),
		mh.attention(
			_("Open trips with no description"),
			TRIP,
			{"status": "Open", "description": ["is", "not set"]},
			"file-pen",
		),
		mh.attention(
			_("Trips past their end date still open"),
			TRIP,
			{"status": ["in", UPCOMING], "end_date": mh.before(today)},
			"calendar-x",
		),
	]


def _trips_and_team() -> tuple[list, list]:
	"""The trips not yet over, soonest first, and the people on their teams."""
	trips = _upcoming(
		mh.rows(
			TRIP,
			{"status": ["in", UPCOMING]},
			[
				"name",
				"trip_name",
				"status",
				"destination",
				"start_date",
				"end_date",
				"total_goal",
				"currency",
			],
		)
	)
	team = (
		mh.rows(
			PARTICIPANT,
			{"trip": ["in", [t.name for t in trips]], "status": ["in", ON_TEAM]},
			["name", "trip", "full_name", "supporter", "status", "fundraising_goal", "amount_raised"],
		)
		if trips
		else []
	)
	return trips, team


def _count_soon(trips) -> int:
	"""How many of *trips* leave in the next sixty days."""
	return sum(1 for t in trips if _leaves_soon(t))


def _leaves_soon(trip) -> bool:
	"""Whether *trip* is still to leave, and does so in the next sixty days."""
	if not trip.start_date:
		return False
	start = frappe.utils.getdate(trip.start_date)
	return mh.today() <= start <= frappe.utils.getdate(mh.days_ahead(SETTINGS.soon_days))


def _support_raised(trips, team) -> dict:
	"""What the teams have raised, as a share of the goals of the upcoming trips that have one. Trips in
	another currency than the site's are left out, because their amounts cannot be added to the others."""
	with_goal = [t for t in trips if t.total_goal]
	currency = frappe.db.get_default("currency") or mh.one_currency(with_goal)
	goals = {t.name: t.total_goal for t in with_goal if not t.currency or t.currency == currency}
	others = len(with_goal) - len(goals)
	raised = sum(p.amount_raised or 0 for p in team if p.trip in goals)
	total = sum(goals.values())
	return mh.stat(
		_("Support raised"),
		f"{min(100, round(raised / total * 100))}%" if total else None,
		TRIP,
		{"name": ["in", list(goals)]} if goals else {},
		hint=_support_hint(total, others),
	)


def _support_hint(total, others: int) -> str:
	"""What the share of the goals stands for, and how many trips in another currency it leaves out."""
	if others:
		return mh.plural(
			others,
			_("1 trip in another currency is not counted."),
			_("{0} trips in other currencies are not counted."),
		)
	return _("of the trip goals") if total else _("set a goal on a trip")


def _prayer_partners(trips, team) -> dict:
	"""How many people pray for the upcoming teams, and for how many team members."""
	# The team was read with the reader's permissions, so its rows may be read directly.
	covered = frappe.get_all(
		PARTNER_ROW,
		filters={"parenttype": PARTICIPANT, "parent": ["in", [p.name for p in team] or [""]]},
		pluck="parent",
	)
	return mh.stat(
		_("Prayer partners"),
		len(covered),
		PARTICIPANT,
		{"name": ["in", sorted(set(covered))]} if covered else {},
		hint=_("praying for {0} of {1} on the teams").format(len(set(covered)), len(team)),
	)


def _upcoming(trips) -> list:
	"""Trips not yet over, soonest first. A trip with no dates yet is still being planned, so it
	counts, after the dated ones."""
	today = mh.today()

	def over(t):
		last = t.end_date or t.start_date
		return bool(last) and frappe.utils.getdate(last) < today

	live = [t for t in trips if not over(t)]
	return sorted(
		live, key=lambda t: (not t.start_date, frappe.utils.getdate(t.start_date) if t.start_date else today)
	)


def _underfunded(trips, team) -> dict | None:
	"""Team members under half funded on a trip that leaves in the next sixty days."""
	if not mh.can_read(PARTICIPANT):
		return None
	soon = {t.name for t in trips if _leaves_soon(t)}
	short = [
		p.name
		for p in team
		if p.trip in soon and p.fundraising_goal and (p.amount_raised or 0) < p.fundraising_goal / 2
	]
	return {
		"label": _("Leaving within {0} days and under half funded").format(SETTINGS.soon_days),
		"doctype": PARTICIPANT,
		"filters": {"name": ["in", short]} if short else {},
		"icon": "trending-down",
		"count": len(short),
	}


def _not_ready(trips, team) -> dict | None:
	"""Team members with a requirement still missing or incomplete, or a copy that runs out before their
	trip ends."""
	if not mh.can_read(PARTICIPANT) or not team:
		return None
	ends = {t.name: t.end_date or t.start_date for t in trips}
	rows: dict[str, list] = {}
	# The team was read with the reader's permissions, so its rows may be read directly.
	for row in frappe.get_all(
		REQUIREMENT_ROW,
		filters={"parenttype": PARTICIPANT, "parent": ["in", [p.name for p in team]]},
		fields=["parent", "requirement", "status", "expiry_date", "attachment"],
	):
		rows.setdefault(row.parent, []).append(row)
	short = [
		p.name
		for p in team
		if get_open_requirements(frappe._dict(requirements=rows.get(p.name, [])), ends.get(p.trip))
	]
	return {
		"label": _("Team members with requirements to meet"),
		"doctype": PARTICIPANT,
		"filters": {"name": ["in", short]} if short else {},
		"icon": "clipboard-x",
		"count": len(short),
	}


def _no_emergency_plan(trips) -> dict | None:
	"""Trips leaving within 30 days or under way whose emergency plan is not marked Ready."""
	if not mh.can_read(TRIP):
		return None
	soon = [t.name for t in trips if t.start_date and frappe.utils.getdate(t.start_date) <= mh.days_ahead(30)]
	ready = (
		{r.name for r in mh.rows(TRIP, {"name": ["in", soon], "emergency_status": "Ready"}, ["name"])}
		if soon
		else set()
	)
	missing = [name for name in soon if name not in ready]
	return {
		"label": _("Leaving within 30 days or under way with no emergency plan ready"),
		"doctype": TRIP,
		"filters": {"name": ["in", missing]} if missing else {},
		"icon": "shield-alert",
		"count": len(missing),
	}


def _no_local_contact(trips) -> dict | None:
	"""Trips leaving within 30 days or under way with no local contact."""
	if not mh.can_read(LOCAL_CONTACT):
		return None
	soon = [t.name for t in trips if t.start_date and frappe.utils.getdate(t.start_date) <= mh.days_ahead(30)]
	have = (
		{r.trip for r in mh.rows(LOCAL_CONTACT, {"trip": ["in", soon]}, ["name", "trip"])} if soon else set()
	)
	missing = [name for name in soon if name not in have]
	return {
		"label": _("Leaving within 30 days or under way with no local contact"),
		"doctype": TRIP,
		"filters": {"name": ["in", missing]} if missing else {},
		"icon": "contact",
		"count": len(missing),
	}


def _behind_on_payments(trips, team) -> dict | None:
	"""Team members whose gifts do not yet cover the payments due by today on their trip's schedule."""
	if not mh.can_read(PARTICIPANT) or not team:
		return None
	schedules = {t.name: get_payment_schedule(t.name) for t in trips}
	behind = [p.name for p in team if get_payment_progress(p, schedules.get(p.trip))["status"] == "Behind"]
	return {
		"label": _("Behind on trip payments"),
		"doctype": PARTICIPANT,
		"filters": {"name": ["in", behind]} if behind else {},
		"icon": "wallet",
		"count": len(behind),
	}


def _trips(trips, team) -> dict:
	"""Each upcoming trip, with its team's raised support against the trip's goal."""
	raised, people = {}, {}
	for p in team:
		raised[p.trip] = raised.get(p.trip, 0) + (p.amount_raised or 0)
		people[p.trip] = people.get(p.trip, 0) + 1

	return mh.section(
		"progress",
		"upcoming",
		_("Upcoming trips"),
		money=True,
		rows=[
			{
				"title": t.trip_name or t.name,
				"doctype": TRIP,
				"name": t.name,
				"meta": mh.join(
					t.destination,
					mh.date_range(t.start_date, t.end_date),
					_(t.status),
					mh.plural(people.get(t.name, 0), _("1 on the team"), _("{0} on the team")),
				),
				"value": raised.get(t.name, 0),
				"target": t.total_goal or 0,
				"currency": t.currency,
				"note": None if t.total_goal else _("Set a total goal on the trip to track its support."),
			}
			for t in trips[:6]
		],
		empty=_("No upcoming trips."),
		more=mh.more(_("All trips"), TRIP),
	)


def _team(team, trips) -> dict:
	"""Team members furthest from their goal, so support raising goes where it is needed."""
	names = {t.name: t.trip_name or t.name for t in trips}
	short = sorted(
		(p for p in team if p.fundraising_goal),
		key=lambda p: (p.amount_raised or 0) / p.fundraising_goal,
	)
	currency = {t.name: t.currency for t in trips}
	supporters = mh.titles(*mh.PERSON_LINKS["supporter"], [p.supporter for p in short])
	return mh.section(
		"progress",
		"team",
		_("Support raising"),
		area="side",
		reads=PARTICIPANT,
		money=True,
		note=_("Team members furthest from their goal first."),
		rows=[
			{
				"title": p.full_name or supporters.get(p.supporter, p.supporter) or p.name,
				"doctype": PARTICIPANT,
				"name": p.name,
				"meta": names.get(p.trip, p.trip),
				"value": p.amount_raised or 0,
				"target": p.fundraising_goal,
				"currency": currency.get(p.trip),
			}
			for p in short[:6]
		],
		empty=_("No one on an upcoming team has a fundraising goal yet."),
	)


def _no_prayer_partner(trips, team) -> dict | None:
	"""Team members on a trip leaving in the next sixty days with no one praying for them yet."""
	if not mh.can_read(PARTICIPANT) or not team:
		return None
	soon = {t.name for t in trips if _leaves_soon(t)}
	members = [p.name for p in team if p.trip in soon]
	# The team was read with the reader's permissions, so its rows may be read directly.
	covered = set(
		frappe.get_all(
			PARTNER_ROW,
			filters={"parenttype": PARTICIPANT, "parent": ["in", members or [""]]},
			pluck="parent",
		)
	)
	alone = [name for name in members if name not in covered]
	return {
		"label": _("Leaving within {0} days with no prayer partner").format(SETTINGS.soon_days),
		"doctype": PARTICIPANT,
		"filters": {"name": ["in", alone]} if alone else {},
		"icon": "hand-heart",
		"count": len(alone),
	}


def _coming_up(trips) -> dict:
	"""What happens on each of the next sixty days: trips leaving and coming home, meetings, activities
	and flights."""
	start, until = mh.today(), mh.days_ahead(SETTINGS.soon_days)
	window = ["between", [start, until]]
	found = []

	def add(date, title, doctype, name, icon, meta=None):
		if date and start <= frappe.utils.getdate(date) <= until:
			found.append(
				{
					"date": str(frappe.utils.getdate(date)),
					"title": title,
					"doctype": doctype,
					"name": name,
					"icon": icon,
					"meta": meta,
					"time": str(date),
				}
			)

	for t in trips:
		add(t.start_date, t.trip_name or t.name, TRIP, t.name, "plane-takeoff", _("Team leaves"))
		add(t.end_date, t.trip_name or t.name, TRIP, t.name, "plane-landing", _("Team comes home"))
	for r in mh.rows(
		MEETING, {"status": "Planned", "starts_on": window}, ["name", "title", "trip", "starts_on"]
	):
		add(r.starts_on, r.title, MEETING, r.name, "users", _("Team meeting"))
	for r in mh.rows(
		ACTIVITY,
		{"status": ["in", ["Planned", "Ready"]], "activity_date": window},
		["name", "title", "activity_type", "activity_date"],
	):
		add(
			r.activity_date,
			r.title,
			ACTIVITY,
			r.name,
			"list-todo",
			_(r.activity_type) if r.activity_type else None,
		)
	flights = {
		f.name: f for f in mh.rows(FLIGHT, {"status": ["!=", "Cancelled"]}, ["name", "airline", "direction"])
	}
	# The flights were read with the reader's permissions, so their legs may be read directly.
	for leg in frappe.get_all(
		FLIGHT_LEG,
		filters={"parenttype": FLIGHT, "parent": ["in", list(flights) or [""]], "departs": window},
		fields=["parent", "flight_number", "from_airport", "to_airport", "departs"],
	):
		f = flights[leg.parent]
		add(
			leg.departs,
			mh.join(f.airline, leg.flight_number),
			FLIGHT,
			f.name,
			"plane",
			_("{0} to {1}").format(leg.from_airport or "", leg.to_airport or ""),
		)
	found.sort(key=lambda r: r["time"])
	for r in found:
		del r["time"]
	return mh.section(
		"days",
		"coming",
		_("Coming up"),
		area="side",
		reads=(ACTIVITY, FLIGHT, MEETING),
		note=_("The next {0} days.").format(SETTINGS.soon_days),
		rows=found[:12],
		empty=_("Nothing on the trips calendar in the next {0} days.").format(SETTINGS.soon_days),
	)


def _applications() -> dict:
	found = mh.rows(
		APPLICATION,
		{},
		["name", "applicant_name", "trip", "status", "application_date"],
		order_by="application_date desc, creation desc",
		limit=6,
	)
	return mh.section(
		"list",
		"applications",
		_("Recent applications"),
		area="side",
		rows=[
			mh.row(
				r.applicant_name,
				APPLICATION,
				r.name,
				meta=r.trip,
				badge=r.status,
				tone=APPLICATION_TONE.get(r.status),
				date=mh.iso(r.application_date),
			)
			for r in found
		],
		empty=_("No applications yet. Open a trip to let people apply in the web app."),
		more=mh.more(_("All applications"), APPLICATION),
	)


def _updates() -> dict:
	"""The latest news from the trips."""
	found = mh.rows(
		UPDATE,
		{},
		["name", "title", "trip", "status", "update_date"],
		order_by="update_date desc, creation desc",
		limit=5,
	)
	return mh.section(
		"list",
		"updates",
		_("Trip updates"),
		area="side",
		rows=[
			mh.row(
				r.title,
				UPDATE,
				r.name,
				meta=r.trip,
				badge=_(r.status) if r.status else None,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.update_date),
			)
			for r in found
		],
		empty=_("No trip updates yet. Write one from a trip to tell supporters how to pray."),
		more=mh.more(_("All trip updates"), UPDATE),
	)


def _expenses() -> dict:
	since = mh.today().replace(month=1, day=1)
	bars, currency, left_out = mh.sum_rows(
		EXPENSE, "category", "amount", {"trip": ["is", "set"], "expense_date": [">=", since]}
	)
	return mh.section(
		"bars",
		"expenses",
		_("Trip expenses this year"),
		reads=EXPENSE,
		rows=bars,
		money=True,
		currency=currency,
		total_label=_("spent since 1 January"),
		note=mh.left_out_text(left_out),
		empty=_("No trip expenses recorded this year."),
		card=True,
	)
