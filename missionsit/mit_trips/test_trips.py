# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for trips: requirements each participant ticks off, the Trips Map, Trip Updates written in the Editor,
Trip Reports, the budget and payment schedule, travel details for leaders only, and that a missionary reaches
only their own trips."""

import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_configs.editor import renderer
from missionsit.mit_trips.doctype.mit_trips_map.mit_trips_map import get_trip_map
from missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant import (
	get_open_requirements,
	get_payment_progress,
)
from missionsit.mit_trips.page.trips.trips import get_home

TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
UPDATE = "Mit Trips Update"
REPORT = "Mit Trips Report"
REQUIREMENT = "Mit Trips Requirement"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"trips-{key}@example.com",
			"first_name": f"Trips {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Trips {key}", "user": user}
	).name


def point(lat: float, lng: float) -> str:
	return json.dumps(
		{
			"type": "FeatureCollection",
			"features": [
				{
					"type": "Feature",
					"properties": {},
					"geometry": {"type": "Point", "coordinates": [lng, lat]},
				}
			],
		}
	)


def requirement(name: str, **values) -> str:
	if not frappe.db.exists(REQUIREMENT, name):
		make({"doctype": REQUIREMENT, "requirement_name": name, **values})
	return name


def trip(name: str, missionary: str, **values):
	return make(
		{
			"doctype": TRIP,
			"trip_name": name,
			"missionary": missionary,
			"status": "Open",
			"start_date": add_days(today(), 30),
			"end_date": add_days(today(), 40),
			**values,
		}
	)


class TestTrips(IntegrationTestCase):
	def test_participant_gets_the_trip_requirements_and_later_ones(self):
		_user, missionary = make_missionary("req")
		passport, waiver = requirement("Test Passport", needs_expiry=1), requirement("Test Waiver")
		team_trip = trip("Test Requirements Trip", missionary, requirements=[{"requirement": passport}])
		participant = make({"doctype": PARTICIPANT, "trip": team_trip.name, "full_name": "Test Goer"})
		self.assertEqual(
			[(r.requirement, r.status) for r in participant.requirements], [(passport, "Missing")]
		)

		team_trip.append("requirements", {"requirement": waiver})
		team_trip.save(ignore_permissions=True)
		participant.reload()
		self.assertEqual([r.requirement for r in participant.requirements], [passport, waiver])

	def test_open_requirements_include_a_copy_that_expires_before_the_trip_ends(self):
		end = add_days(today(), 40)
		participant = frappe._dict(
			requirements=[
				frappe._dict(requirement="Passport", status="Approved", expiry_date=add_days(today(), 35)),
				frappe._dict(requirement="Visa", status="Approved", expiry_date=add_days(today(), 400)),
				frappe._dict(requirement="Waiver", status="Missing", expiry_date=None),
				frappe._dict(requirement="Training", status="Not Needed", expiry_date=add_days(today(), 1)),
			]
		)
		self.assertEqual(get_open_requirements(participant, end), ["Passport", "Waiver"])

	def test_map_pins_a_trip_at_its_location_or_first_stop_and_numbers_the_stops(self):
		_user, missionary = make_missionary("map")
		trip("Test Pinned Trip", missionary, location=point(40.64, 22.94))
		trip(
			"Test Stops Trip",
			missionary,
			itinerary=[
				{"place": "No pin"},
				{"place": "Philippi", "location": point(41.01, 24.29)},
				{"place": "Berea", "location": point(40.52, 22.20)},
			],
		)
		trip("Test Lost Trip", missionary)
		data = get_trip_map(show="All", missionary=missionary)
		pins = {t["title"]: t for t in data["trips"]}
		self.assertEqual(set(pins), {"Test Pinned Trip", "Test Stops Trip"})
		self.assertEqual(data["unplaced"], 1)
		self.assertEqual((pins["Test Pinned Trip"]["lat"], pins["Test Pinned Trip"]["lng"]), (40.64, 22.94))
		stops = pins["Test Stops Trip"]
		self.assertEqual((stops["lat"], stops["lng"]), (41.01, 24.29))
		self.assertEqual([(s["index"], s["place"]) for s in stops["stops"]], [(2, "Philippi"), (3, "Berea")])
		self.assertEqual(get_trip_map(show="Completed", missionary=missionary)["trips"], [])

	def test_missionary_sees_only_their_own_trips_on_the_map(self):
		user_a, missionary_a = make_missionary("map-a")
		_user_b, missionary_b = make_missionary("map-b")
		trip("Test Own Trip", missionary_a, location=point(37.94, 27.34))
		trip("Test Other Trip", missionary_b, location=point(35.18, 33.90))
		frappe.set_user(user_a)
		try:
			titles = {t["title"] for t in get_trip_map(show="All")["trips"]}
		finally:
			frappe.set_user("Administrator")
		self.assertIn("Test Own Trip", titles)
		self.assertNotIn("Test Other Trip", titles)

	def test_trip_update_is_written_in_the_editor_and_published_on_its_own_route(self):
		_user, missionary = make_missionary("update")
		news_trip = trip("Test Update Trip", missionary)
		config = renderer.get_config(UPDATE)
		self.assertIn("web", config["outputs"])
		self.assertEqual(config["editor_fields"], ["trip"])
		update = make(
			{
				"doctype": UPDATE,
				"title": "Test Packing",
				"trip": news_trip.name,
				"publish_on_web": 1,
				"blocks": [{"block_type": "Prayer Requests", "items": "Visas for the team"}],
			}
		)
		self.assertEqual(update.missionary, missionary)
		self.assertTrue(update.web_id)
		self.assertTrue(renderer.web_path(update).startswith("/trip-update/"))
		self.assertIn(UPDATE, renderer.get_web_doctypes())
		self.assertIn("Visas for the team", renderer.render(update, "email"))

	def test_missionary_cannot_write_about_another_missionarys_trip(self):
		user_a, _missionary_a = make_missionary("upd-a")
		_user_b, missionary_b = make_missionary("upd-b")
		other = trip("Test Not Mine", missionary_b)
		frappe.set_user(user_a)
		try:
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc({"doctype": UPDATE, "title": "Test Sneaky", "trip": other.name}).insert()
		finally:
			frappe.set_user("Administrator")

	def test_trip_has_one_report_and_counts_each_measure_once(self):
		_user, missionary = make_missionary("report")
		done = trip("Test Report Trip", missionary, status="Completed")
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": REPORT,
					"trip": done.name,
					"figures": [{"measure": "Baptisms", "value": 2}, {"measure": "Baptisms", "value": 3}],
				}
			)
		report = make(
			{"doctype": REPORT, "trip": done.name, "figures": [{"measure": "Baptisms", "value": 5}]}
		)
		self.assertEqual(report.missionary, missionary)
		with self.assertRaises(frappe.DuplicateEntryError):
			make({"doctype": REPORT, "trip": done.name})

	def test_home_lists_team_members_with_requirements_to_meet(self):
		_user, missionary = make_missionary("home")
		passport = requirement("Test Home Passport")
		ready_trip = trip("Test Home Trip", missionary, requirements=[{"requirement": passport}])
		waiting = make(
			{
				"doctype": PARTICIPANT,
				"trip": ready_trip.name,
				"full_name": "Test Waiting",
				"status": "Confirmed",
			}
		)
		ready = make(
			{
				"doctype": PARTICIPANT,
				"trip": ready_trip.name,
				"full_name": "Test Ready",
				"status": "Confirmed",
				"requirements": [{"requirement": passport, "status": "Approved"}],
			}
		)
		row = next(
			r for r in get_home()["attention"] if r["doctype"] == PARTICIPANT and "requirements" in r["label"]
		)
		self.assertIn(waiting.name, row["filters"]["name"][1])
		self.assertNotIn(ready.name, row["filters"]["name"][1])

	def test_home_leaves_undated_records_and_trips_under_way_out(self):
		user, missionary = make_missionary("figures")
		away = trip(
			"Away Now", missionary, start_date=add_days(today(), -2), end_date=add_days(today(), 5)
		).name
		trip("Leaving", missionary, start_date=add_days(today(), 10), end_date=add_days(today(), 20))
		trip("No Dates", missionary, start_date=None, end_date=None)
		trip("Over", missionary, start_date=add_days(today(), -9), end_date=add_days(today(), -1))
		flight = {"doctype": "Mit Trips Flight", "trip": away, "status": "Held"}
		make({**flight, "booking_reference": "UNDATED"})
		make({**flight, "booking_reference": "DUE", "ticketing_deadline": add_days(today(), -1)})
		make({"doctype": PARTICIPANT, "trip": away, "full_name": "Goer", "status": "Confirmed"})
		frappe.set_user(user)
		self.addCleanup(frappe.set_user, "Administrator")
		home = get_home()
		self.assertTrue(home["stats"][0]["hint"].startswith("1 leaving"), home["stats"][0]["hint"])
		waiting = {row["label"]: row["count"] for row in home["attention"]}
		self.assertEqual(waiting["Trips past their end date still open"], 1)
		self.assertEqual(waiting["Held flights to ticket this week"], 1)
		self.assertEqual(waiting["Leaving within 30 days or under way with no local contact"], 2)
		alone = next(count for label, count in waiting.items() if label.endswith("no prayer partner"))
		self.assertEqual(alone, 0)

	def test_budget_gives_the_cost_per_person_and_a_new_participants_goal(self):
		_user, missionary = make_missionary("budget")
		planned = trip(
			"Test Budget Trip",
			missionary,
			team_size=4,
			budget=[
				{"category": "Flights", "planned": 500, "per_person": 1},
				{"category": "Lodging", "planned": 1000},
			],
		)
		self.assertEqual((planned.budget_total, planned.cost_per_person), (3000, 750))
		goer = make({"doctype": PARTICIPANT, "trip": planned.name, "full_name": "Test Budget Goer"})
		self.assertEqual(goer.fundraising_goal, 750)
		own_goal = make(
			{
				"doctype": PARTICIPANT,
				"trip": planned.name,
				"full_name": "Test Own Goal",
				"fundraising_goal": 900,
			}
		)
		self.assertEqual(own_goal.fundraising_goal, 900)

	def test_goals_follow_the_trips_cost_unless_somebody_typed_one(self):
		_user, missionary = make_missionary("follow")
		t = trip("Test Cost Later Trip", missionary)
		waiting = make({"doctype": PARTICIPANT, "trip": t.name, "full_name": "Waiting"})
		typed = make({"doctype": PARTICIPANT, "trip": t.name, "full_name": "Typed", "fundraising_goal": 900})
		self.assertEqual(waiting.fundraising_goal, 0)

		def goals() -> tuple:
			return tuple(
				frappe.db.get_value(PARTICIPANT, person.name, "fundraising_goal")
				for person in (waiting, typed)
			)

		t.append("budget", {"category": "Flights", "planned": 500, "per_person": 1})
		t.save()
		self.assertEqual(goals(), (500, 900))
		t.budget[0].planned = 650
		t.save()
		self.assertEqual(goals(), (650, 900))
		t.status = "Completed"
		t.budget[0].planned = 700
		t.save()
		self.assertEqual(goals(), (650, 900))

	def test_payment_progress_counts_gifts_against_payments_in_date_order(self):
		schedule = [
			frappe._dict(label="Deposit", due_date=add_days(today(), -10), amount=300),
			frappe._dict(label="Balance", due_date=add_days(today(), 20), amount=700),
		]
		behind = get_payment_progress(frappe._dict(amount_raised=100), schedule)
		self.assertEqual((behind["status"], behind["short"]), ("Behind", 200))
		on_track = get_payment_progress(frappe._dict(amount_raised=500), schedule)
		self.assertEqual(
			(on_track["status"], on_track["next_label"], on_track["next_amount"]),
			("On Track", "Balance", 500),
		)
		self.assertEqual(get_payment_progress(frappe._dict(amount_raised=1000), schedule)["status"], "Paid")
		self.assertIsNone(get_payment_progress(frappe._dict(amount_raised=0), [])["status"])

	def test_spent_follows_the_stewardship_expenses_that_name_the_trip(self):
		_user, missionary = make_missionary("spent")
		costly = trip("Test Spent Trip", missionary)
		expense = make(
			{
				"doctype": "Mit Stewardship Expense",
				"missionary": missionary,
				"trip": costly.name,
				"amount": 250,
				"expense_date": today(),
			}
		)
		self.assertEqual(frappe.db.get_value(TRIP, costly.name, "spent"), 250)
		expense.amount = 400
		expense.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(TRIP, costly.name, "spent"), 400)
		expense.delete(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(TRIP, costly.name, "spent"), 0)

	def test_travel_details_for_leaders_only_and_the_manifest(self):
		meta = frappe.get_meta(PARTICIPANT)
		for field in (
			"passport_number",
			"date_of_birth",
			"emergency_contact_name",
			"allergies",
			"medical_notes",
		):
			self.assertEqual(meta.get_field(field).permlevel, 1, field)
		self.assertEqual(meta.get_field("arrival_flight").permlevel, 0)
		leaders = {p.role for p in meta.permissions if p.permlevel == 1 and p.read}
		self.assertEqual(leaders, {"System Manager", "Missionary", "Trip Leader"})
		manifest = frappe.get_doc("Report", "Trip Manifest")
		self.assertEqual((manifest.ref_doctype, manifest.report_type), (PARTICIPANT, "Report Builder"))
		self.assertIn("passport_number", manifest.json)

	def test_trip_leader_reaches_trip_expenses_but_not_a_missionarys_own(self):
		_user, missionary = make_missionary("leader")
		_user, other = make_missionary("leader-other")
		costly = trip("Test Leader Trip", missionary)
		nobodys = trip("Test Leader Nobody", None)
		leader = make(
			{
				"doctype": "User",
				"email": "trips-trip-leader@example.com",
				"first_name": "Trips Leader",
				"send_welcome_email": 0,
				"roles": [{"role": "Trip Leader"}],
			}
		).name
		for led in (costly, nobodys):
			led.append("leaders", {"user": leader})
			led.save()
		expense = {"doctype": "Mit Stewardship Expense", "missionary": missionary, "expense_date": today()}
		on_trip = make({**expense, "trip": costly.name, "amount": 100})
		own = make({**expense, "category": "Housing", "amount": 900})
		frappe.set_user(leader)
		try:
			seen = set(frappe.get_list("Mit Stewardship Expense", pluck="name"))
			self.assertIn(on_trip.name, seen)
			self.assertNotIn(own.name, seen)
			self.assertFalse(frappe.has_permission("Mit Stewardship Expense", "read", doc=own.name))
			with self.assertRaises(frappe.ValidationError):
				frappe.get_doc({**expense, "amount": 50}).insert()
			recorded = frappe.get_doc({**expense, "trip": costly.name, "amount": 50}).insert()
			self.assertEqual(recorded.trip, costly.name)
			# They cannot open the missionaries: the trip names its own.
			for given in (None, other):
				filled = frappe.get_doc(
					{**expense, "missionary": given, "trip": costly.name, "amount": 5}
				).insert()
				self.assertEqual(filled.missionary, missionary)
			with self.assertRaisesRegex(frappe.ValidationError, "names no missionary"):
				frappe.get_doc({**expense, "trip": nobodys.name, "amount": 5}).insert()
		finally:
			frappe.set_user("Administrator")
