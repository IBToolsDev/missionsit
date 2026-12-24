# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for trips: requirements each participant ticks off, the Trips Map, Trip Updates written in the Editor,
Trip Reports, the budget and payment schedule, travel details for leaders only, and that a missionary reaches
only their own trips."""

import json
from unittest.mock import patch

import frappe
from frappe.desk.search import search_link
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_configs.editor import api as editor
from missionsit.mit_configs.editor import renderer
from missionsit.mit_trips.doctype.mit_trips_map.mit_trips_map import get_trip_map
from missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant import (
	get_open_requirements,
	get_payment_progress,
)
from missionsit.mit_trips.page.trips.trips import _support_raised, _trips_and_team, get_home

TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
UPDATE = "Mit Trips Update"
REPORT = "Mit Trips Report"
REQUIREMENT = "Mit Trips Requirement"
MISSIONARY = "Mit Directory Missionaries"
ORGANIZATION = "Mit Directory Organizations"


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


def make_leader(key: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"trips-trip-{key}@example.com",
			"first_name": "Trips Leader",
			"send_welcome_email": 0,
			"roles": [{"role": "Trip Leader"}],
		}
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
				frappe._dict(
					requirement="Unlisted Passport", status="Approved", expiry_date=add_days(today(), 35)
				),
				frappe._dict(
					requirement="Unlisted Visa", status="Approved", expiry_date=add_days(today(), 400)
				),
				frappe._dict(requirement="Unlisted Waiver", status="Missing", expiry_date=None),
				frappe._dict(
					requirement="Unlisted Training", status="Not Needed", expiry_date=add_days(today(), 1)
				),
			]
		)
		self.assertEqual(get_open_requirements(participant, end), ["Unlisted Passport", "Unlisted Waiver"])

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
		self.assertEqual(leaders, {"System Manager", "Missionary", "Trip Leader", "Organization Admin"})
		manifest = frappe.get_doc("Report", "Trip Manifest")
		self.assertEqual((manifest.ref_doctype, manifest.report_type), (PARTICIPANT, "Report Builder"))
		self.assertIn("passport_number", manifest.json)

	def test_trip_leader_reaches_trip_expenses_but_not_a_missionarys_own(self):
		_user, missionary = make_missionary("leader")
		costly = trip("Test Leader Trip", missionary)
		leader = make_leader("leader")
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
		finally:
			frappe.set_user("Administrator")

	def test_trip_leader_chooses_a_missionary_and_an_organization_by_name_only(self):
		_user, missionary = make_missionary("chosen")
		frappe.db.set_value(MISSIONARY, missionary, "email", "chosen@example.com")
		organization = make({"doctype": ORGANIZATION, "organization_name": "Trips Chosen Agency"}).name
		with self.set_user(make_leader("chooser")):
			for doctype, name in ((MISSIONARY, missionary), (ORGANIZATION, organization)):
				self.assertIn(name, [row["value"] for row in search_link(doctype, name)])
				self.assertTrue(frappe.has_permission(doctype, "select", doc=name))
				self.assertFalse(frappe.has_permission(doctype, "read", doc=name))
			fields = ["name", "missionary_name", "email"]
			found = frappe.get_list(MISSIONARY, filters={"name": missionary}, fields=fields)
			self.assertEqual(found, [{"name": missionary, "missionary_name": "Trips chosen"}])
			self.assertFalse(frappe.has_permission("Mit Contacts Supporter", "select"))
			led = frappe.get_doc(
				{
					"doctype": TRIP,
					"trip_name": "Test Chosen Trip",
					"missionary": missionary,
					"organization": organization,
				}
			).insert()
			update = frappe.get_doc(
				{"doctype": UPDATE, "trip": led.name, "title": "Test Chosen Update"}
			).insert()
			self.assertEqual(editor.get_look(UPDATE, update.missionary)["display_name"], "Trips chosen")
			self.assertTrue(editor.preview(UPDATE, update.as_dict()))

	def test_who_only_reads_an_update_sees_it_as_it_is_saved(self):
		_user, missionary = make_missionary("shown")
		admin = make(
			{
				"doctype": "User",
				"email": "trips-admin@example.com",
				"first_name": "Trips Admin",
				"send_welcome_email": 0,
				"roles": [{"role": "Organization Admin"}],
			}
		).name
		organization = {"doctype": ORGANIZATION, "organization_name": "Trips Shown Agency"}
		organization = make({**organization, "admin_user": admin}).name
		ours = make(
			{"doctype": UPDATE, "trip": trip("Test Shown Trip", missionary).name, "title": "As Saved"}
		)
		edited = {**ours.as_dict(), "title": "Not Saved"}
		self.assertIn("Not Saved", editor.preview(UPDATE, edited))
		with self.set_user(admin):
			self.assertRaises(frappe.PermissionError, editor.preview, UPDATE, edited)
		frappe.db.set_value(MISSIONARY, missionary, "organization", organization)
		with self.set_user(admin):
			self.assertFalse(frappe.has_permission(UPDATE, "write", doc=ours.name))
			shown = editor.preview(UPDATE, edited)
		self.assertIn("As Saved", shown)
		self.assertNotIn("Not Saved", shown)

	def test_an_expense_takes_the_missionary_of_its_trip_and_keeps_it(self):
		_user, missionary = make_missionary("spender")
		_user, successor = make_missionary("successor")
		shared = trip("Test Shared Trip", missionary)
		values = {"doctype": "Mit Stewardship Expense", "trip": shared.name, "amount": 50}
		with self.set_user(make_leader("spender")):
			expense = frappe.get_doc({**values, "expense_date": today()}).insert()
		self.assertEqual(expense.missionary, missionary)
		shared.missionary = successor
		shared.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(expense.doctype, expense.name, "missionary"), missionary)

	def test_a_members_goal_and_raised_amount_are_in_the_trips_currency(self):
		_user, missionary = make_missionary("currency")
		euro_trip = trip("Test Euro Trip", missionary, currency="EUR", total_goal=500)
		goer = make({"doctype": PARTICIPANT, "trip": euro_trip.name, "full_name": "Test Euro Goer"})
		self.assertEqual(frappe.db.get_value(PARTICIPANT, goer.name, "currency"), "EUR")
		for doctype, fieldname in ((TRIP, "total_goal"), (PARTICIPANT, "fundraising_goal")):
			self.assertEqual(frappe.get_meta(doctype).get_field(fieldname).options, "currency")

		euro_trip.currency = "KES"
		euro_trip.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value(PARTICIPANT, goer.name, "currency"), "KES")

		frappe.db.set_value(PARTICIPANT, goer.name, "currency", None)
		goer.recalculate_amount_raised()  # what the update runs for each participant
		self.assertEqual(frappe.db.get_value(PARTICIPANT, goer.name, "currency"), "KES")

	def test_support_raised_leaves_out_trips_in_another_currency(self):
		user, missionary = make_missionary("share")
		ours = trip("Test Share Trip", missionary, currency=frappe.db.get_default("currency"), total_goal=100)
		theirs = trip("Test Share Other Trip", missionary, currency="KES", total_goal=100000)
		goer = make(
			{"doctype": PARTICIPANT, "trip": ours.name, "full_name": "Test Share Goer", "status": "Confirmed"}
		)
		frappe.db.set_value(PARTICIPANT, goer.name, "amount_raised", 50)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user(user)
		stat = next(s for s in get_home()["stats"] if s and s["label"] == "Support raised")
		self.assertEqual(stat["value"], "50%")
		self.assertIn("1 trip", stat["hint"])

		# With more trips in another currency than in the site's own, the figure is about those.
		trip("Test Share Third Trip", missionary, currency="KES", total_goal=100000)
		goer.db_set({"trip": theirs.name, "amount_raised": 50000})
		stat = _support_raised(*_trips_and_team())
		self.assertEqual(stat["value"], "25%")
		self.assertIn("1 trip", stat["hint"])

	def test_home_warns_only_of_trips_it_names(self):
		user, missionary = make_missionary("warn")
		self.addCleanup(frappe.set_user, "Administrator")

		def counts():
			frappe.set_user(user)
			home = get_home()
			frappe.set_user("Administrator")
			found = {a["label"]: a["count"] for a in home["attention"] if a}
			found["leaving"] = next(s for s in home["stats"] if s and s["label"] == "Upcoming trips")["hint"]
			return found

		make({"doctype": TRIP, "trip_name": "Test Warn Undated", "missionary": missionary})
		make({"doctype": "Mit Trips Flight", "trip": "Test Warn Undated", "status": "Held"})
		under_way = trip(
			"Test Warn Under Way", missionary, start_date=add_days(today(), -3), end_date=add_days(today(), 4)
		)
		make(
			{
				"doctype": PARTICIPANT,
				"trip": under_way.name,
				"full_name": "Test Away",
				"status": "Confirmed",
				"fundraising_goal": 100,
			}
		)
		found = counts()
		self.assertEqual(found["Trips past their end date still open"], 0)
		self.assertEqual(found["Held flights to ticket this week"], 0)
		self.assertEqual(found["Leaving within 60 days and under half funded"], 0)
		self.assertEqual(found["Leaving within 60 days with no prayer partner"], 0)
		self.assertTrue(found["leaving"].startswith("0 "))
		self.assertEqual(found["Leaving within 30 days or under way with no emergency plan ready"], 1)
		self.assertEqual(found["Leaving within 30 days or under way with no local contact"], 1)

	def test_a_copy_of_a_trip_leaves_the_team_behind(self):
		_user, missionary = make_missionary("copy")
		original = trip("Test Copied Trip", missionary)
		goer = make({"doctype": PARTICIPANT, "trip": original.name, "full_name": "Test Copy Goer"})
		original.append(
			"duties", {"duty_date": original.start_date, "duty": "Cook", "participant": goer.name}
		)
		original.append("gear", {"item": "Tent", "assigned_to": goer.name, "packed": 1})
		original.save(ignore_permissions=True)

		copy = frappe.copy_doc(original, ignore_no_copy=False)
		copy.trip_name = "Test Copy Of Trip"
		copy.insert(ignore_permissions=True)
		self.assertEqual((copy.duties, copy.phone_tree, copy.emergency_status), ([], [], "Draft"))
		self.assertEqual((original.status, copy.status), ("Open", "Planning"))
		self.assertEqual([(r.item, r.assigned_to, r.packed) for r in copy.gear], [("Tent", None, 0)])

		copy.append("gear", {"item": "Stove", "assigned_to": goer.name})
		with self.assertRaisesRegex(frappe.ValidationError, "Test Copy Goer is not on this trip"):
			copy.save(ignore_permissions=True)

	def test_a_team_member_shows_by_name(self):
		_user, missionary = make_missionary("title")
		team_trip = trip("Test Title Trip", missionary)
		goer = make({"doctype": PARTICIPANT, "trip": team_trip.name, "full_name": "Test Title Goer"})
		self.assertTrue(frappe.get_meta(PARTICIPANT).show_title_field_in_link)
		found = search_link(PARTICIPANT, "Title Goer", filters={"trip": team_trip.name})
		self.assertEqual([(r["value"], r["label"]) for r in found], [(goer.name, "Test Title Goer")])

	def test_the_cost_per_person_and_goals_follow_the_team(self):
		_user, missionary = make_missionary("follow")
		t = trip(
			"Test Follow Trip",
			missionary,
			budget=[
				{"category": "Flights", "planned": 1200, "per_person": 1},
				{"category": "Lodging", "planned": 1000},
			],
		)
		self.assertEqual(t.cost_per_person, 1200)

		def join(name: str, **values):
			return make(
				{"doctype": PARTICIPANT, "trip": t.name, "full_name": name, "status": "Confirmed", **values}
			)

		def goals(*people) -> list:
			return [frappe.db.get_value(PARTICIPANT, p.name, "fundraising_goal") for p in people]

		first = join("Test First")
		self.assertEqual((first.fundraising_goal, goals(first)), (2200, [2200]))
		first.save(ignore_permissions=True)
		typed = join("Test Typed", fundraising_goal=900)
		second = join("Test Second")
		cost = frappe.db.get_value(TRIP, t.name, "cost_per_person")
		self.assertAlmostEqual(cost, 1200 + 1000 / 3)
		self.assertEqual([round(g) for g in goals(first, typed, second)], [1533, 900, 1533])

		second.delete(ignore_permissions=True)
		self.assertEqual(goals(first, typed), [1700, 900])

		t = frappe.get_doc(TRIP, t.name)
		t.team_size = 4
		t.save(ignore_permissions=True)
		self.assertEqual(goals(first, typed), [1450, 900])

	def test_a_requirement_with_no_copy_or_date_is_not_met(self):
		asked = requirement("Test Full Passport", needs_expiry=1, needs_attachment=1)

		def open_rows(status: str, **values) -> list[str]:
			row = frappe._dict(requirement=asked, status=status, expiry_date=None, attachment=None)
			row.update(values)
			return get_open_requirements(frappe._dict(requirements=[row]), add_days(today(), 40))

		later = add_days(today(), 400)
		self.assertEqual(open_rows("Approved"), [asked])
		self.assertEqual(open_rows("Submitted", attachment="/private/files/a.pdf"), [asked])
		self.assertEqual(open_rows("Approved", expiry_date=later), [asked])
		self.assertEqual(open_rows("Approved", expiry_date=later, attachment="/private/files/a.pdf"), [])
		self.assertEqual(open_rows("Not Needed"), [])

	def test_a_moved_participant_gets_the_new_trips_requirements(self):
		_user, missionary = make_missionary("move")
		old = trip(
			"Test Move Old", missionary, requirements=[{"requirement": requirement("Test Move Passport")}]
		)
		new = trip("Test Move New", missionary, requirements=[{"requirement": requirement("Test Move Visa")}])
		goer = make({"doctype": PARTICIPANT, "trip": old.name, "full_name": "Test Mover"})
		frappe.db.set_value(PARTICIPANT, goer.name, "requirements_reminded_on", today())
		goer = frappe.get_doc(PARTICIPANT, goer.name)
		goer.trip = new.name
		goer.save(ignore_permissions=True)
		self.assertEqual([(r.idx, r.requirement) for r in goer.requirements], [(1, "Test Move Visa")])
		self.assertIsNone(goer.requirements_reminded_on)

		goer.requirements[0].status = "Submitted"
		goer.trip = old.name
		goer.save(ignore_permissions=True)
		self.assertEqual(
			[(r.requirement, r.status) for r in goer.requirements],
			[("Test Move Visa", "Submitted"), ("Test Move Passport", "Missing")],
			"what they brought for the other trip stays",
		)

	def test_a_merged_trip_counts_the_whole_team(self):
		_user, missionary = make_missionary("merge")
		budget = [{"category": "Lodging", "planned": 1000}]
		visa = requirement("Test Merge Visa")
		kept = trip("Test Merge Kept", missionary, budget=budget, requirements=[{"requirement": visa}])
		gone = trip("Test Merge Gone", missionary, budget=budget)
		people = [
			make({"doctype": PARTICIPANT, "trip": t.name, "full_name": t.name, "status": "Confirmed"})
			for t in (kept, gone)
		]
		frappe.rename_doc(TRIP, gone.name, kept.name, merge=True, force=True)
		self.assertEqual(frappe.db.get_value(TRIP, kept.name, "cost_per_person"), 500)
		for person in people:
			person.reload()
			self.assertEqual((person.trip, person.fundraising_goal), (kept.name, 500))
			self.assertEqual([r.requirement for r in person.requirements], [visa])

	def test_the_trip_form_leads_to_its_local_contacts(self):
		links = [(link.link_doctype, link.link_fieldname) for link in frappe.get_meta(TRIP).links]
		self.assertIn(("Mit Trips Local Contact", "trip"), links)
