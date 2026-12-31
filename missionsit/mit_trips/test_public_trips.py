# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for trips on the web app: only a trip that somebody made Public shows and takes applications, a trip
to a restricted country never does, and the forms send the token that a signed-in visitor needs."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, set_request, today
from frappe.website.serve import get_response

from missionsit.api import web
from missionsit.www.apply import submit_application

TRIP = "Mit Trips"
APPLICATION = "Mit Trips Application"
SETTINGS = "Mit Configs Web App Settings"


def make_trip(name: str, **values):
	return frappe.get_doc(
		{
			"doctype": TRIP,
			"trip_name": f"Public Test {name}",
			"status": "Open",
			"destination": "Lima",
			"destination_country": "Peru",
			"visibility": "Public",
			"start_date": add_days(today(), 30),
			"end_date": add_days(today(), 40),
			**values,
		}
	).insert(ignore_permissions=True)


class TestPublicTrips(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Administrator")
		self.switch(1)

	def switch(self, on: int) -> None:
		frappe.db.set_single_value(SETTINGS, "enable_trip_applications", on)

	def shown(self) -> list[str]:
		frappe.set_user("Guest")
		names = [t["name"] for t in web.get_trips() if t["trip_name"].startswith("Public Test")]
		frappe.set_user("Administrator")
		return names

	def apply(self, trip: str):
		frappe.set_user("Guest")
		try:
			return submit_application(trip, "Ann Applicant", "ann-applicant@example.com")
		finally:
			frappe.set_user("Administrator")

	def open(self, trip: str) -> str:
		"""The page of *trip*'s application form, as a visitor reads it."""
		frappe.set_user("Guest")
		set_request(method="GET", path=f"/apply/{trip}")
		self.addCleanup(setattr, frappe.local, "request", None)
		page = get_response().get_data(as_text=True)
		frappe.set_user("Administrator")
		return page

	def test_a_trip_is_private_until_made_public(self):
		private = make_trip("Quiet", visibility=None)
		self.assertEqual(private.visibility, "Private")
		public = make_trip("Known")
		self.assertEqual(self.shown(), [public.name])
		self.assertEqual(frappe.copy_doc(public, ignore_no_copy=False).visibility, None)

	def test_a_trip_to_a_restricted_country_is_never_public(self):
		for values in (
			{"destination_country": "China"},
			{"destination_country": None},
			{"destination": "Cairo, Egypt"},
			{"destination": "North Korea"},
			{"itinerary": [{"place": "Hanoi (Vietnam)"}]},
		):
			with self.subTest(values=values):
				self.assertRaises(frappe.ValidationError, make_trip, "Closed", **values)
		self.assertEqual(
			make_trip("Hidden", destination_country="China", visibility="Private").visibility, "Private"
		)
		# A state's code is not a country's.
		make_trip("Boston", destination_country="United States", destination="Boston, MA")

	def test_a_restricted_trip_stays_off_the_web_app_without_a_save(self):
		trip = make_trip("Changed")
		frappe.db.set_value(TRIP, trip.name, "destination_country", "Iran")
		self.assertEqual(self.shown(), [])
		self.assertRaises(frappe.ValidationError, self.apply, trip.name)

	def test_each_accepted_applicant_joins_the_team_with_their_details(self):
		trip = make_trip("Family").name
		person = {"doctype": APPLICATION, "trip": trip, "email": "family@example.com", "phone": "555-0100"}
		for name in ("Ann Family", "Ben Family", " ann  family"):
			application = frappe.get_doc({**person, "applicant_name": name, "date_of_birth": "1990-05-01"})
			application.emergency_contact = "Grandma, 555-0199"
			application.insert()
			application.status = "Accepted"
			application.save()
		fields = ["full_name", "status", "phone", "date_of_birth", "emergency_contact_name"]
		team = frappe.get_all(
			"Mit Trips Participant", {"trip": trip}, fields, order_by="full_name", as_list=1
		)
		details = ("Accepted", "555-0100", frappe.utils.getdate("1990-05-01"), "Grandma, 555-0199")
		self.assertEqual([tuple(row) for row in team], [("Ann Family", *details), ("Ben Family", *details)])

	def test_somebody_who_applies_again_keeps_their_record(self):
		trip = make_trip("Again").name
		person = {"doctype": "Mit Trips Participant", "trip": trip, "full_name": "Ann Again"}
		person.update({"email": "again@example.com", "phone": "555-0111", "status": "Dropped"})
		member = frappe.get_doc(person).insert()
		application = frappe.get_doc({"doctype": APPLICATION, "trip": trip, "applicant_name": "Ann Again"})
		application.update({"email": "again@example.com", "phone": "555-0122", "status": "Accepted"})
		application.date_of_birth = "1990-05-01"
		application.insert()
		member.reload()
		self.assertEqual((member.status, member.phone), ("Accepted", "555-0111"))
		self.assertTrue(member.date_of_birth)
		self.assertEqual(frappe.db.count("Mit Trips Participant", {"trip": trip}), 1)

	def test_only_an_open_public_trip_takes_applications(self):
		trip = make_trip("Open")
		self.assertTrue(frappe.db.exists(APPLICATION, self.apply(trip.name)["name"]))
		for values in (
			{"status": "Planning"},
			{"status": "Full"},
			{"visibility": "Private"},
			{"start_date": today()},
		):
			with self.subTest(values=values):
				before = {field: trip.get(field) for field in values}
				frappe.db.set_value(TRIP, trip.name, values)
				self.assertRaises(frappe.ValidationError, self.apply, trip.name)
				frappe.db.set_value(TRIP, trip.name, before)
		self.switch(0)
		self.assertRaises(frappe.ValidationError, self.apply, trip.name)

	def test_the_form_opens_for_a_public_trip_only(self):
		public, private = make_trip("Form"), make_trip("Secret", visibility="Private")
		page = self.open(public.name)
		self.assertIn("missionsit-apply-form", page)
		self.assertIn("frappe.csrf_token ||", page)
		self.assertNotIn("window.csrf_token", page)
		closed = self.open(private.name)
		self.assertIn("Applications are closed", closed)
		self.assertNotIn("missionsit-apply-form", closed)
		self.assertNotIn("Lima", closed)
