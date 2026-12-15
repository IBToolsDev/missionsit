# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Trips home, read by the shared module home island.

Each upcoming trip with how close its team is to fully funded, who on the team still needs
support, the applications waiting for an answer, and where the money went.
"""

import frappe
from frappe import _

from missionsit import module_home as mh

TRIP = "Mit Trips"
APPLICATION = "Mit Trips Application"
PARTICIPANT = "Mit Trips Participant"
EXPENSE = "Mit Trips Expense"

UPCOMING = ["Planning", "Open", "Full"]
ON_TEAM = ["Accepted", "Confirmed"]
SOON_DAYS = 60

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
	trips = _upcoming(
		mh.rows(
			TRIP,
			upcoming_filters,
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
		lede=_("Short-term missions trips: planning, applications, participants and expenses."),
		headline=headline,
		stats=[
			mh.stat(_("Upcoming trips"), len(trips), TRIP, upcoming_filters),
			mh.stat(
				_("Open to apply"),
				sum(1 for t in trips if t.status == "Open"),
				TRIP,
				{**upcoming_filters, "status": "Open"},
			),
			mh.stat(
				_("On the teams"),
				len(team),
				PARTICIPANT,
				{"trip": ["in", [t.name for t in trips]], "status": ["in", ON_TEAM]} if trips else {},
			),
			mh.stat(_("Applications to review"), mh.count(APPLICATION, to_review), APPLICATION, to_review),
		],
		actions=[
			mh.action(_("New trip"), TRIP, "plus", primary=True),
			mh.action(_("Add a participant"), PARTICIPANT, "user-plus"),
			mh.action(_("Record an expense"), EXPENSE, "receipt"),
		],
		attention_rows=[
			mh.attention(_("Applications to review"), APPLICATION, to_review, "file-check"),
			_underfunded(trips, team),
			mh.attention(
				_("Open trips with no description"),
				TRIP,
				{"status": "Open", "description": ["is", "not set"]},
				"file-pen",
			),
			mh.attention(
				_("Trips past their end date still open"),
				TRIP,
				{"status": ["in", UPCOMING], "end_date": ["<", today]},
				"calendar-x",
			),
		],
		sections=[
			_trips(trips, team),
			_team(team, trips),
			_applications(),
			_expenses(),
		],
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
	soon = {
		t.name
		for t in trips
		if t.start_date and frappe.utils.getdate(t.start_date) <= mh.days_ahead(SOON_DAYS)
	}
	short = [
		p.name
		for p in team
		if p.trip in soon and p.fundraising_goal and (p.amount_raised or 0) < p.fundraising_goal / 2
	]
	return {
		"label": _("Leaving within {0} days and under half funded").format(SOON_DAYS),
		"doctype": PARTICIPANT,
		"filters": {"name": ["in", short]} if short else {},
		"icon": "trending-down",
		"count": len(short),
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


def _expenses() -> dict:
	since = mh.today().replace(month=1, day=1)
	bars, currency = mh.sum_rows(EXPENSE, "category", "amount", {"expense_date": [">=", since]})
	return mh.section(
		"bars",
		"expenses",
		_("Trip expenses this year"),
		rows=bars,
		money=True,
		currency=currency,
		total_label=_("spent since 1 January"),
		empty=_("No trip expenses recorded this year."),
		card=True,
	)
