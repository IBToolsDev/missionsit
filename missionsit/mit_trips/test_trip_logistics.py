# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for running a trip: incidents, team meetings that meet a training requirement, packing lists and
team gear, duties, feedback after the trip through its own link, the daily reminder emails, prayer partners,
the trip's emergency plan, group flights and ministry activities."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_trips import reminders
from missionsit.mit_trips.doctype.mit_trips_feedback.mit_trips_feedback import (
	get_feedback_link,
	get_participant_for_key,
	save_feedback,
)
from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import (
	get_partners_to_email,
)
from missionsit.mit_trips.page.trips.trips import get_home
from missionsit.mit_trips.test_trips import make, make_missionary, requirement, trip
from missionsit.patches.mark_trip_reminders_sent import execute as mark_trip_reminders_sent
from missionsit.www.trip_feedback import submit_feedback

PARTICIPANT = "Mit Trips Participant"
INCIDENT = "Mit Trips Incident"
MEETING = "Mit Trips Meeting"
FEEDBACK = "Mit Trips Feedback"


def member(trip_name: str, name: str, **values):
	return make(
		{"doctype": PARTICIPANT, "trip": trip_name, "full_name": name, "status": "Confirmed", **values}
	)


class Outbox:
	"""Catches frappe.sendmail calls: who each went to, and what it said."""

	def __init__(self):
		self.sent = []
		self.patcher = patch("frappe.sendmail", side_effect=lambda **kw: self.sent.append(kw))

	def __enter__(self):
		self.patcher.start()
		return self

	def __exit__(self, *args):
		self.patcher.stop()

	def to(self, address: str) -> list[str]:
		"""The subject and message of each email sent to *address*."""
		return [f"{m['subject']} {m['message']}" for m in self.sent if address in m["recipients"]]


class TestTripLogistics(IntegrationTestCase):
	def test_incident_stays_on_its_trip_and_a_serious_one_emails_the_missionary(self):
		user, missionary = make_missionary("incident")
		t = trip("Incident Trip", missionary)
		other = trip("Other Incident Trip", missionary)
		stranger = member(other.name, "Stranger")
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": INCIDENT,
					"trip": t.name,
					"participant": stranger.name,
					"incident_type": "Injury",
					"description": "Fell.",
				}
			)
		with Outbox() as outbox:
			low = make(
				{"doctype": INCIDENT, "trip": t.name, "incident_type": "Illness", "description": "A cold."}
			)
			self.assertFalse(outbox.to(user))
			make(
				{
					"doctype": INCIDENT,
					"trip": t.name,
					"incident_type": "Injury",
					"severity": "High",
					"description": "Broke an arm.",
				}
			)
			self.assertTrue([m for m in outbox.to(user) if "Broke an arm." in m])
			low.severity = "Critical"
			low.save()
			self.assertTrue([m for m in outbox.to(user) if "A cold." in m])
		low.status = "Closed"
		low.save()
		self.assertEqual(str(low.resolution_date), today())

	def test_missionary_reads_only_the_incidents_of_their_own_trips(self):
		user, missionary = make_missionary("incident-own")
		_, other_missionary = make_missionary("incident-other")
		mine = make(
			{
				"doctype": INCIDENT,
				"trip": trip("Mine Incident", missionary).name,
				"incident_type": "Other",
				"description": "Mine.",
			}
		)
		theirs = make(
			{
				"doctype": INCIDENT,
				"trip": trip("Theirs Incident", other_missionary).name,
				"incident_type": "Other",
				"description": "Theirs.",
			}
		)
		frappe.set_user(user)
		try:
			seen = frappe.get_list(INCIDENT, pluck="name")
			self.assertIn(mine.name, seen)
			self.assertNotIn(theirs.name, seen)
		finally:
			frappe.set_user("Administrator")

	def test_meetings_list_the_team_and_approve_training_once_enough_are_attended(self):
		_, missionary = make_missionary("meeting")
		training = requirement("Logistics Training", category="Training", meetings_needed=2)
		frappe.db.set_value("Mit Trips Requirement", training, "meetings_needed", 2)
		t = trip("Meeting Trip", missionary, requirements=[{"requirement": training}])
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")

		def meeting(title, came, status="Held"):
			doc = make(
				{
					"doctype": MEETING,
					"trip": t.name,
					"title": title,
					"status": status,
					"starts_on": f"{today()} 19:00:00",
					"requirement": training,
				}
			)
			self.assertEqual({r.participant for r in doc.attendance}, {anna.name, ben.name})
			for row in doc.attendance:
				row.attended = int(row.participant in came)
			doc.save()

		def status(person):
			return frappe.db.get_value(
				"Mit Trips Participant Requirement",
				{"parent": person.name, "requirement": training},
				"status",
			)

		meeting("One", {anna.name, ben.name})
		self.assertEqual(status(anna), "Missing")
		meeting("Two", {anna.name})
		meeting("Called off", {ben.name}, status="Cancelled")
		self.assertEqual(status(anna), "Approved")
		self.assertEqual(status(ben), "Missing")

		stranger = member(trip("Other Meeting Trip", missionary).name, "Stranger")
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": MEETING,
					"trip": t.name,
					"title": "Bad",
					"starts_on": f"{today()} 19:00:00",
					"attendance": [{"participant": stranger.name}],
				}
			)

	def test_packing_list_fills_team_gear_and_duties_go_only_to_the_team(self):
		_, missionary = make_missionary("packing")
		packing = make(
			{
				"doctype": "Mit Trips Packing List",
				"list_name": "Logistics Test List",
				"items": [
					{"item": "Toothbrush", "quantity": 1},
					{"item": "First aid kit", "quantity": 1, "for_team": 1},
					{"item": "Tent", "quantity": 3, "for_team": 1},
				],
			}
		)
		t = trip("Packing Trip", missionary, packing_list=packing.name)
		self.assertEqual([(g.item, g.quantity) for g in t.gear], [("First aid kit", 1), ("Tent", 3)])
		anna = member(t.name, "Anna")
		t.reload()
		t.append("duties", {"duty": "Cooking", "participant": anna.name})
		t.gear[0].assigned_to = anna.name
		t.save()
		stranger = member(trip("Other Packing Trip", missionary).name, "Stranger")
		t.append("duties", {"duty": "Driving", "participant": stranger.name})
		with self.assertRaises(frappe.ValidationError):
			t.save()

	def test_feedback_comes_once_through_the_team_members_own_link(self):
		_, missionary = make_missionary("feedback")
		t = trip(
			"Feedback Trip", missionary, start_date=add_days(today(), -10), end_date=add_days(today(), -2)
		)
		anna = member(t.name, "Anna")
		link = get_feedback_link(anna.name)
		key = link.rsplit("/", 1)[-1]
		self.assertEqual(get_feedback_link(anna.name), link)
		anna.save()
		self.assertEqual(get_feedback_link(anna.name), link, "a form opened before the email keeps the link")
		person = get_participant_for_key(key)
		self.assertEqual(person.name, anna.name)
		self.assertIsNone(get_participant_for_key("short"))
		name = save_feedback(
			person, {"overall_rating": 4, "leadership_rating": 9, "would_go_again": "Perhaps"}
		)
		saved = frappe.get_doc(FEEDBACK, name)
		self.assertEqual((saved.overall_rating, saved.leadership_rating), (0.8, 1.0))
		self.assertFalse(saved.would_go_again)
		self.assertEqual(saved.missionary, missionary)
		with self.assertRaises(frappe.ValidationError):
			save_feedback(person, {"overall_rating": 1})
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				submit_feedback(key="x" * 24)
		finally:
			frappe.set_user("Administrator")

	def test_reminders_for_requirements_payments_and_feedback(self):
		_, missionary = make_missionary("remind")
		passport = requirement("Logistics Passport")
		soon = trip(
			"Remind Soon",
			missionary,
			requirements=[{"requirement": passport}],
			payment_schedule=[{"label": "Deposit", "due_date": add_days(today(), 7), "amount": 300}],
		)
		member(soon.name, "Anna", email="trips-remind-anna@example.com")
		with Outbox() as outbox:
			reminders.send_reminders()
		sent = outbox.to("trips-remind-anna@example.com")
		self.assertTrue([m for m in sent if "Logistics Passport" in m])
		self.assertTrue([m for m in sent if "Deposit" in m])

		done = trip(
			"Remind Done", missionary, start_date=add_days(today(), -10), end_date=add_days(today(), -1)
		)
		ben = member(done.name, "Ben", email="trips-remind-ben@example.com")
		quiet = trip(
			"Remind Quiet",
			missionary,
			send_reminders=0,
			start_date=add_days(today(), -10),
			end_date=add_days(today(), -1),
		)
		member(quiet.name, "Cara", email="trips-remind-cara@example.com")
		with Outbox() as outbox:
			reminders.send_reminders()
			reminders.send_reminders()
		asked = [m for m in outbox.to("trips-remind-ben@example.com") if "/trip-feedback/" in m]
		self.assertEqual(len(asked), 1)
		self.assertEqual(str(frappe.db.get_value(PARTICIPANT, ben.name, "feedback_requested_on")), today())
		self.assertFalse(outbox.to("trips-remind-cara@example.com"))

	def test_home_lists_incidents_to_follow_up(self):
		_, missionary = make_missionary("home-incident")
		before = {a["label"]: a["count"] for a in get_home()["attention"] if a}
		make(
			{
				"doctype": INCIDENT,
				"trip": trip("Home Incident Trip", missionary).name,
				"incident_type": "Security",
				"severity": "Critical",
				"description": "Home.",
			}
		)
		after = {a["label"]: a["count"] for a in get_home()["attention"] if a}
		self.assertEqual(after["Incidents to follow up"], before.get("Incidents to follow up", 0) + 1)
		self.assertEqual(
			after["Serious incidents not closed"], before.get("Serious incidents not closed", 0) + 1
		)


class TestTripPlans(IntegrationTestCase):
	def test_prayer_partners_get_each_sent_update_once_and_thanks_with_the_report(self):
		_, missionary = make_missionary("partners")
		t = trip("Partner Trip", missionary)
		anna = member(t.name, "Anna")
		supporter = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Partner Supporter",
				"first_name": "Partner",
				"email": "trips-partner-supporter@example.com",
				"missionary": missionary,
			}
		)
		blocked = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Blocked Supporter",
				"first_name": "Blocked",
				"email": "trips-partner-blocked@example.com",
				"status": "Do Not Contact",
				"missionary": missionary,
			}
		)
		anna.append("prayer_partners", {"supporter": supporter.name})
		anna.append("prayer_partners", {"supporter": blocked.name})
		anna.append(
			"prayer_partners", {"partner_name": "Twice", "email": "TRIPS-partner-supporter@example.com"}
		)
		anna.save()
		partner = anna.prayer_partners[0]
		self.assertEqual(
			(partner.partner_name, partner.email),
			("Partner Supporter", "trips-partner-supporter@example.com"),
		)
		anna.append("prayer_partners", {"email": "nobody@example.com"})
		with self.assertRaises(frappe.ValidationError):
			anna.save()

		with Outbox() as outbox:
			update = make(
				{
					"doctype": "Mit Trips Update",
					"title": "News for partners",
					"trip": t.name,
					"status": "Draft",
					"blocks": [{"block_type": "Text", "content": "<p>Dear {first_name}, pray.</p>"}],
				}
			)
			self.assertFalse(outbox.sent)
			update.status = "Sent"
			update.save()
			update.save()
		self.assertEqual(len(outbox.to("trips-partner-supporter@example.com")), 1)
		self.assertIn("Dear Partner,", outbox.to("trips-partner-supporter@example.com")[0])
		self.assertFalse(outbox.to("trips-partner-blocked@example.com"))

		form = frappe.get_doc(anna.doctype, anna.name)
		with Outbox() as outbox:
			report = make(
				{
					"doctype": "Mit Trips Report",
					"trip": t.name,
					"status": "Draft",
					"figures": [{"measure": "Baptisms", "value": 3}],
				}
			)
			report.status = "Final"
			report.save()
			report.save()
		thanks = outbox.to("trips-partner-supporter@example.com")
		self.assertEqual(len(thanks), 1)
		self.assertIn("3 Baptisms", thanks[0])
		form.save()
		self.assertTrue(
			frappe.db.get_value("Mit Trips Prayer Partner", partner.name, "thanked_on"),
			"a form opened before the report keeps who was thanked",
		)

	def test_emergency_plan_on_the_trip_is_ready_only_when_filled_in(self):
		_, missionary = make_missionary("plan")
		t = trip("Plan Trip", missionary)
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")
		t.reload()
		t.append("phone_tree", {"caller": anna.name, "calls": ben.name})
		t.emergency_status = "Ready"
		with self.assertRaises(frappe.ValidationError):
			t.save()
		t.reload()
		t.append("phone_tree", {"caller": anna.name, "calls": ben.name})
		t.update(
			{
				"emergency_status": "Ready",
				"hospital_name": "H",
				"hospital_phone": "1",
				"ambulance_number": "112",
				"meeting_point": "M",
			}
		)
		t.save()
		t.append("phone_tree", {"caller": ben.name, "calls": ben.name})
		with self.assertRaises(frappe.ValidationError):
			t.save()
		t.reload()
		self.assertEqual([c.full_name for c in t.get_team_contacts()], ["Anna", "Ben"])
		card = frappe.get_print("Mit Trips", t.name, "Emergency Card")
		self.assertIn("112", card)
		self.assertIn("calls Ben", card)

	def test_home_lists_what_is_coming_up_and_who_has_no_prayer_partner(self):
		_, missionary = make_missionary("coming")
		t = trip("Coming Trip", missionary, start_date=add_days(today(), 10), end_date=add_days(today(), 20))
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")
		anna.append("prayer_partners", {"partner_name": "Lois"})
		anna.save()
		make(
			{
				"doctype": "Mit Trips Meeting",
				"title": "Coming briefing",
				"trip": t.name,
				"status": "Planned",
				"starts_on": f"{add_days(today(), 3)} 19:00:00",
			}
		)
		home = get_home()
		coming = next(s for s in home["sections"] if s["key"] == "coming")["rows"]
		titles = [(r["title"], r["meta"]) for r in coming]
		self.assertIn(("Coming briefing", "Team meeting"), titles)
		self.assertIn(("Coming Trip", "Team leaves"), titles)
		self.assertIn(("Coming Trip", "Team comes home"), titles)
		self.assertEqual([r["date"] for r in coming], sorted(r["date"] for r in coming))
		alone = next(a for a in home["attention"] if a and "prayer partner" in a["label"])
		self.assertIn(ben.name, alone["filters"]["name"][1])
		self.assertNotIn(anna.name, alone["filters"]["name"][1])

	def test_group_flight_lists_the_team_and_gives_them_their_arrival_and_departure(self):
		_, missionary = make_missionary("flight")
		t = trip("Flight Trip", missionary)
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")
		start = t.start_date
		out = make(
			{
				"doctype": "Mit Trips Flight",
				"trip": t.name,
				"direction": "Outbound",
				"airline": "Air",
				"booking_reference": "OUT1",
				"legs": [
					{
						"flight_number": "B2",
						"from_airport": "ATH",
						"to_airport": "SKG",
						"departs": f"{start} 09:40:00",
						"arrives": f"{start} 10:30:00",
					},
					{
						"flight_number": "B1",
						"from_airport": "JFK",
						"to_airport": "ATH",
						"departs": f"{add_days(start, -1)} 17:00:00",
						"arrives": f"{start} 08:00:00",
					},
				],
			}
		)
		self.assertEqual({p.participant for p in out.passengers}, {anna.name, ben.name})
		self.assertEqual([leg.flight_number for leg in out.legs], ["B1", "B2"])
		arrival = frappe.db.get_value(PARTICIPANT, anna.name, ["arrival_flight", "arrival_time"])
		self.assertEqual((arrival[0], str(arrival[1])), ("Air B2", f"{start} 10:30:00"))
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": "Mit Trips Flight",
					"trip": t.name,
					"booking_reference": "BAD",
					"legs": [
						{
							"flight_number": "C1",
							"from_airport": "A",
							"to_airport": "B",
							"departs": f"{start} 09:00:00",
							"arrives": f"{start} 12:00:00",
						},
						{
							"flight_number": "C2",
							"from_airport": "B",
							"to_airport": "C",
							"departs": f"{start} 11:00:00",
							"arrives": f"{start} 13:00:00",
						},
					],
				}
			)
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": "Mit Trips Flight",
					"trip": t.name,
					"booking_reference": "TWICE",
					"passengers": [{"participant": anna.name}, {"participant": anna.name}],
				}
			)
		before = {a["label"]: a["count"] for a in get_home()["attention"] if a}
		make(
			{
				"doctype": "Mit Trips Flight",
				"trip": t.name,
				"booking_reference": "HELD",
				"status": "Held",
				"ticketing_deadline": add_days(today(), 3),
			}
		)
		after = {a["label"]: a["count"] for a in get_home()["attention"] if a}
		self.assertEqual(
			after["Held flights to ticket this week"], before["Held flights to ticket this week"] + 1
		)

	def test_activity_is_ready_only_with_a_plan_and_every_material(self):
		_, missionary = make_missionary("activity")
		t = trip("Activity Trip", missionary)
		anna = member(t.name, "Anna")
		stranger = member(trip("Other Activity Trip", missionary).name, "Stranger")
		with self.assertRaises(frappe.ValidationError):
			make({"doctype": "Mit Trips Activity", "trip": t.name, "title": "Bad", "leader": stranger.name})
		activity = make(
			{
				"doctype": "Mit Trips Activity",
				"trip": t.name,
				"title": "Lesson",
				"leader": anna.name,
				"materials": [{"item": "Crayons", "ready": 0}],
			}
		)
		activity.status = "Ready"
		with self.assertRaises(frappe.ValidationError):
			activity.save()
		activity.reload()
		activity.status = "Ready"
		activity.materials[0].ready = 1
		with self.assertRaises(frappe.ValidationError):
			activity.save()
		activity.reload()
		activity.update({"status": "Ready", "plan": "<p>Tell the story.</p>"})
		activity.materials[0].ready = 1
		activity.save()
		self.assertEqual(frappe.db.get_value("Mit Trips Activity", activity.name, "status"), "Ready")


def flight(trip_name: str, legs: list[tuple], **values):
	"""A group flight whose *legs* are (number, from, to, departs, arrives)."""
	fields = ("flight_number", "from_airport", "to_airport", "departs", "arrives")
	return make(
		{
			"doctype": "Mit Trips Flight",
			"trip": trip_name,
			"legs": [dict(zip(fields, leg, strict=True)) for leg in legs],
			**values,
		}
	)


def travel(participant: str) -> tuple:
	flight_number, time = frappe.db.get_value(PARTICIPANT, participant, ["arrival_flight", "arrival_time"])
	return flight_number or None, str(time) if time else None


class TestTripTravel(IntegrationTestCase):
	def test_a_flight_east_may_land_at_an_earlier_local_time(self):
		_user, missionary = make_missionary("pacific")
		t = trip("Pacific Trip", missionary)
		day, before = t.start_date, add_days(t.start_date, -2)
		home = flight(t.name, [("PR102", "MNL", "LAX", f"{day} 21:30:00", f"{day} 18:30:00")])
		self.assertEqual(home.legs[0].flight_number, "PR102")
		across = flight(
			t.name,
			[
				("NH186", "NRT", "Honolulu", f"{day} 21:00:00", f"{day} 09:00:00"),
				("HA10", "HNL", "LAX", f"{day} 12:00:00", f"{day} 20:00:00"),
			],
		)
		self.assertEqual([leg.flight_number for leg in across.legs], ["NH186", "HA10"])
		mixed_up = flight(
			t.name,
			[("B2", "LHR", "JFK", f"{day} 10:00:00", None), ("B1", "JFK", "LHR", f"{before} 06:00:00", None)],
		)
		self.assertEqual([leg.flight_number for leg in mixed_up.legs], ["B1", "B2"])
		with self.assertRaisesRegex(frappe.ValidationError, "must land after it leaves"):
			flight(t.name, [("XX1", "MNL", "LAX", f"{day} 21:30:00", f"{before} 18:30:00")])

	def test_a_cancelled_deleted_or_changed_booking_takes_its_flight_back(self):
		_user, missionary = make_missionary("takeback")
		t = trip("Take Back Trip", missionary)
		day = t.start_date
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")
		leg = ("B1", "JFK", "ATH", f"{day} 08:00:00", f"{day} 10:00:00")
		given = ("Air B1", f"{day} 10:00:00")
		booking = flight(t.name, [leg], airline="Air")
		self.assertEqual((travel(anna.name), travel(ben.name)), (given, given))

		booking.passengers = [row for row in booking.passengers if row.participant == anna.name]
		booking.save()
		self.assertEqual((travel(anna.name), travel(ben.name)), (given, (None, None)))

		booking.status = "Cancelled"
		booking.save()
		self.assertEqual(travel(anna.name), (None, None))

		booking.status = "Held"
		booking.save()
		frappe.db.set_value(PARTICIPANT, anna.name, "arrival_flight", "By train")
		booking.delete()
		self.assertEqual(travel(anna.name)[0], "By train")

		flight(t.name, [leg], airline="Old")
		flight(t.name, [leg], airline="Air")
		last = flight(t.name, [leg], airline="New")
		self.assertEqual(travel(anna.name)[0], "New B1")
		last.delete()
		self.assertEqual(travel(anna.name), given)

	def test_one_date_of_a_trip_or_meeting_can_be_changed_as_text(self):
		_user, missionary = make_missionary("dates")
		t = trip("Text Date Trip", missionary)
		doc = frappe.get_doc("Mit Trips", t.name)
		doc.end_date = str(add_days(today(), 50))
		doc.save()
		doc.start_date = str(add_days(today(), 60))
		self.assertRaises(frappe.ValidationError, doc.save)
		meeting = make(
			{"doctype": MEETING, "trip": t.name, "title": "Brief", "starts_on": f"{today()} 19:00:00"}
		)
		meeting.reload()
		meeting.ends_on = f"{today()} 20:00:00"
		meeting.save()


class TestTripReminders(IntegrationTestCase):
	def run_job(self, address: str, days_later: int = 0) -> list[str]:
		with Outbox() as outbox:
			reminders.send_reminders(add_days(today(), days_later))
		return outbox.to(address)

	def test_a_late_member_is_reminded_once_from_each_reminder_day(self):
		_user, missionary = make_missionary("late")
		passport = requirement("Late Passport")
		t = trip(
			"Late Trip",
			missionary,
			start_date=add_days(today(), 25),
			requirements=[{"requirement": passport}],
		)
		address = "trips-late@example.com"
		member(t.name, "Late", email=address)
		self.assertIn("25 days", self.run_job(address)[0])
		self.assertEqual(self.run_job(address), [])
		self.assertEqual(self.run_job(address, 10), [])
		self.assertIn("5 days", self.run_job(address, 20)[0])
		self.assertEqual(self.run_job(address, 21), [])

	def test_a_payment_reminder_names_the_payment_due_and_goes_once(self):
		_user, missionary = make_missionary("payer")
		t = trip(
			"Payer Trip",
			missionary,
			start_date=add_days(today(), 90),
			end_date=add_days(today(), 99),
			payment_schedule=[
				{"label": "Deposit", "due_date": add_days(today(), -20), "amount": 300},
				{"label": "Balance", "due_date": add_days(today(), 4), "amount": 700},
			],
		)
		address = "trips-payer@example.com"
		member(t.name, "Payer", email=address)
		sent = self.run_job(address)
		self.assertEqual(len(sent), 1)
		self.assertIn("Balance is due", sent[0])
		self.assertEqual(self.run_job(address), [])
		self.assertEqual(self.run_job(address, 1), [])

	def test_the_payment_due_first_is_named_first(self):
		_user, missionary = make_missionary("nearest")
		t = trip(
			"Nearest Payment Trip",
			missionary,
			start_date=add_days(today(), 90),
			end_date=add_days(today(), 99),
			payment_schedule=[
				{"label": "Deposit", "due_date": add_days(today(), 1), "amount": 300},
				{"label": "Balance", "due_date": add_days(today(), 6), "amount": 700},
			],
		)
		address = "trips-nearest@example.com"
		member(t.name, "Nearest", email=address)
		first, second = self.run_job(address), self.run_job(address, 1)
		self.assertIn("Deposit is due", first[0])
		self.assertIn("300.00 short", first[0])
		self.assertIn("Balance is due", second[0])
		self.assertEqual((len(first), len(second), self.run_job(address, 2)), (1, 1, []))

	def test_the_update_marks_reminders_whose_day_has_come(self):
		_user, missionary = make_missionary("marks")
		passport = requirement("Marks Passport")
		t = trip(
			"Marks Trip",
			missionary,
			start_date=add_days(today(), 20),
			requirements=[{"requirement": passport}],
			payment_schedule=[{"label": "Deposit", "due_date": add_days(today(), 3), "amount": 300}],
		)
		address = "trips-marks@example.com"
		member(t.name, "Marks", email=address)
		mark_trip_reminders_sent()
		self.assertEqual(self.run_job(address), [])
		self.assertIn("7 days", self.run_job(address, 13)[0])


class TestTripFollowUp(IntegrationTestCase):
	def test_training_is_taken_back_with_the_attendance(self):
		_user, missionary = make_missionary("untick")
		training = requirement("Untick Training", category="Training")
		t = trip("Untick Trip", missionary, requirements=[{"requirement": training}])
		anna, ben = member(t.name, "Anna"), member(t.name, "Ben")
		ben = frappe.get_doc(PARTICIPANT, ben.name)
		ben.requirements[0].status = "Approved"
		ben.save()

		def status(person) -> str:
			return frappe.db.get_value("Mit Trips Participant Requirement", {"parent": person.name}, "status")

		meeting = make(
			{
				"doctype": MEETING,
				"trip": t.name,
				"title": "Untick",
				"starts_on": f"{today()} 19:00:00",
				"requirement": training,
			}
		)

		def tick(attended: int, **values):
			for row in meeting.attendance:
				row.attended = attended if row.participant == anna.name else 0
			meeting.update(values)
			meeting.save()

		tick(1)
		self.assertEqual(status(anna), "Approved")
		tick(0)
		self.assertEqual((status(anna), status(ben)), ("Missing", "Approved"))
		tick(1)
		tick(1, status="Cancelled")
		self.assertEqual(status(anna), "Missing")
		tick(1, status="Planned")
		meeting.delete()
		self.assertEqual((status(anna), status(ben)), ("Missing", "Approved"))

	def test_an_update_no_email_left_for_is_tried_again(self):
		_user, missionary = make_missionary("unsent")
		t = trip("Unsent Trip", missionary)
		member(t.name, "Anna", prayer_partners=[{"partner_name": "Lois", "email": "trips-lois@example.com"}])
		update = make({"doctype": "Mit Trips Update", "title": "News", "trip": t.name, "status": "Draft"})
		update.status = "Sent"
		with patch("frappe.sendmail", side_effect=frappe.OutgoingEmailError):
			update.save()
		self.assertFalse(frappe.db.get_value(update.doctype, update.name, "partners_emailed_on"))
		with Outbox() as outbox:
			update.save()
		self.assertEqual(len(outbox.to("trips-lois@example.com")), 1)
		self.assertTrue(frappe.db.get_value(update.doctype, update.name, "partners_emailed_on"))

	def test_the_partners_of_a_member_who_dropped_out_get_no_updates(self):
		_user, missionary = make_missionary("dropped")
		t = trip("Dropped Trip", missionary)
		for name, status in (("Anna", "Applied"), ("Ben", "Dropped")):
			email = f"trips-{name.lower()}-partner@example.com"
			member(t.name, name, status=status, prayer_partners=[{"partner_name": name, "email": email}])
		found = [p.email for p in get_partners_to_email(t.name)]
		self.assertEqual(found, ["trips-anna-partner@example.com"])
