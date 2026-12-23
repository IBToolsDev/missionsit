# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for trip applications: who may apply, what is stored, and what an accepted one becomes."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.api.web import get_trips
from missionsit.mit_trips.test_trips import make_missionary, trip
from missionsit.www.apply import get_context, submit_application

APPLICATION = "Mit Trips Application"
SETTINGS = "Mit Configs Web App Settings"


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
