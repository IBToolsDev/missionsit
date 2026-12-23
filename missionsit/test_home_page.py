# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for where an account lands after it signs in or sets its password."""

from unittest.mock import patch

import frappe
from frappe.apps import get_default_path
from frappe.tests import IntegrationTestCase
from frappe.website.utils import get_home_page

from missionsit.home_page import get_website_user_home_page
from missionsit.mit_trips.doctype.mit_trips_map.mit_trips_map import get_trip_map

ACCOUNT_ROLES = ("Missions Church User", "Agency User")


def make_user(email: str, *roles: str) -> str:
	user = {
		"doctype": "User",
		"email": email,
		"first_name": "Landing",
		"send_welcome_email": 0,
		"roles": [{"role": role} for role in roles],
	}
	return frappe.get_doc(user).insert(ignore_permissions=True).name


class TestHomePage(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.cache.delete_value, "home_page")
		self.addCleanup(frappe.db.rollback)
		frappe.cache.delete_value("home_page")

	def test_a_church_and_an_agency_account_work_in_the_desk_from_the_marketplace(self):
		for number, role in enumerate(ACCOUNT_ROLES):
			user = make_user(f"landing-{number}@example.com", role)
			with self.subTest(role=role), self.set_user(user):
				self.assertEqual(frappe.db.get_value("User", user, "user_type"), "System User")
				self.assertEqual(get_home_page(), "desk/marketplace")

	def test_the_trips_home_of_a_church_account_asks_for_nothing_it_may_not_read(self):
		with self.set_user(make_user("landing-trips@example.com", ACCOUNT_ROLES[0])):
			frappe.clear_messages()
			self.assertEqual(get_trip_map()["trips"], [])
			self.assertEqual(frappe.get_message_log(), [])

	def test_a_website_member_lands_on_the_member_portal(self):
		with self.set_user(make_user("landing-member@example.com")):
			self.assertIsNone(get_default_path())
			self.assertEqual(get_home_page(), "missions/portal")

	def test_a_desk_account_whose_role_names_no_page_is_not_sent_to_the_portal(self):
		with self.set_user(make_user("landing-ai@example.com", "Missions AI User")):
			self.assertNotEqual(get_home_page(), "missions/portal")

	def test_a_guest_keeps_the_home_page_of_the_site(self):
		with self.set_user("Guest"):
			self.assertNotEqual(get_home_page(), "missions/portal")

	def test_the_home_page_that_another_app_gives_a_guest_stays(self):
		hooks = ["other_app.home_page", "missionsit.home_page.get_website_user_home_page"]
		with (
			patch.object(frappe, "get_hooks", return_value=hooks),
			patch.object(frappe, "get_attr", return_value=lambda user: "their-home"),
		):
			self.assertEqual(get_website_user_home_page("Guest"), "their-home")
