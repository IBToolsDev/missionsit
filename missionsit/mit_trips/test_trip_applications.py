# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for trip applications: who may apply, what is stored, and what an accepted one becomes."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, set_request, today
from frappe.website.serve import get_response

from missionsit.api.web import get_trips
from missionsit.mit_trips.test_trips import make_missionary, trip
from missionsit.www.apply import get_context, submit_application

APPLICATION = "Mit Trips Application"
SETTINGS = "Mit Configs Web App Settings"
PARTICIPANT = "Mit Trips Participant"


def apply(trip_name: str, name: str = "Aquila", email: str = "home@example.com", **values) -> str:
	return submit_application(trip=trip_name, applicant_name=name, email=email, **values)["name"]


def page(trip_name: str):
	frappe.local.form_dict = frappe._dict(trip=trip_name)
	return get_context(frappe._dict())


class TestTripApplications(IntegrationTestCase):
	def setUp(self):
		frappe.db.set_single_value(SETTINGS, "enable_trip_applications", 1)
		self.addCleanup(setattr, frappe.local, "form_dict", frappe.local.form_dict)
		_user, self.missionary = make_missionary(f"apply-{self._testMethodName[5:25]}")

	def test_only_an_open_trip_that_has_not_started_takes_applications(self):
		open_trip = trip("Apply Open", self.missionary)
		closed = [
			trip("Apply Planning", self.missionary, status="Planning"),
			trip("Apply Over", self.missionary, start_date=add_days(today(), -20), end_date=today()),
		]
		self.assertEqual(page(open_trip.name).trip.name, open_trip.name)
		self.assertTrue(apply(open_trip.name))
		for other in closed:
			self.assertIsNone(page(other.name).trip)
			with self.assertRaises(frappe.ValidationError):
				apply(other.name)
			self.assertFalse(frappe.db.exists(APPLICATION, {"trip": other.name}))

	def test_the_switch_closes_every_trip(self):
		open_trip = trip("Apply Switched Off", self.missionary)
		frappe.db.set_single_value(SETTINGS, "enable_trip_applications", 0)
		self.assertIsNone(page(open_trip.name).trip)
		with self.assertRaises(frappe.ValidationError):
			apply(open_trip.name)
		self.assertFalse(next(t for t in get_trips() if t["name"] == open_trip.name)["can_apply"])

	def test_an_application_is_only_stored_when_posted(self):
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[submit_application], ["POST"])

	def accept(self, application: str) -> None:
		doc = frappe.get_doc(APPLICATION, application)
		doc.status = "Accepted"
		doc.save(ignore_permissions=True)

	def test_each_of_a_family_with_one_email_joins_the_team(self):
		t = trip("Apply Family", self.missionary)
		first, second = apply(t.name, "Aquila"), apply(t.name, "Priscilla")
		self.accept(first)
		self.accept(second)
		team = frappe.get_all(PARTICIPANT, filters={"trip": t.name}, pluck="full_name")
		self.assertEqual(sorted(team), ["Aquila", "Priscilla"])

		dropped = frappe.db.get_value(PARTICIPANT, {"trip": t.name, "full_name": "Aquila"})
		frappe.db.set_value(PARTICIPANT, dropped, "status", "Dropped")
		frappe.clear_messages()
		self.accept(apply(t.name, "aquila"))
		self.assertEqual(frappe.db.get_value(PARTICIPANT, dropped, "status"), "Accepted")
		self.assertEqual(frappe.db.count(PARTICIPANT, {"trip": t.name}), 2)
		self.assertIn("Accepted now", str(frappe.get_message_log()))

	def test_the_birth_date_and_emergency_contact_reach_the_team_member(self):
		t = trip("Apply Details", self.missionary)
		self.accept(apply(t.name, date_of_birth="1990-01-02", emergency_contact="Mum 555 0199"))
		member = frappe.get_all(
			PARTICIPANT, filters={"trip": t.name}, fields=["date_of_birth", "emergency_contact_name"]
		)[0]
		self.assertEqual(
			(str(member.date_of_birth), member.emergency_contact_name), ("1990-01-02", "Mum 555 0199")
		)

	def test_the_link_of_a_trip_with_a_slash_in_its_name_opens_its_page(self):
		t = trip("Apply Kenya/Uganda", self.missionary)
		set_request(method="GET", path="/apply/Apply%20Kenya/Uganda")
		self.addCleanup(setattr, frappe.local, "request", None)
		response = get_response()
		self.assertEqual(response.status_code, 200)
		self.assertIn(t.name, response.get_data(as_text=True))

	def test_long_answers_keep_their_lines(self):
		t = trip("Apply Paragraphs", self.missionary)
		name = apply(t.name, motivation="First <b>one</b>.\r\n\r\nSecond.")
		self.assertEqual(
			frappe.db.get_value(APPLICATION, name, "motivation"),
			"<p>First &lt;b&gt;one&lt;/b&gt;.</p><p><br></p><p>Second.</p>",
		)
