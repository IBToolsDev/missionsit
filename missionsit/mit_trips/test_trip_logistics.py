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
from missionsit.mit_trips.page.trips.trips import get_home
from missionsit.mit_trips.test_trips import make, make_missionary, requirement, trip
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
