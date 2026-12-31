# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for a trip's local contacts: who may read them, the Emergency Card, the Trips home, and the menu's
three groups."""

import json
import os

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_trips.page.trips import trips as trips_home
from missionsit.mit_trips.test_trips import make, make_missionary, trip

CONTACT = "Mit Trips Local Contact"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_trips", "mit_trips.json")


def contact(trip_name: str, name: str, **values):
	return make({"doctype": CONTACT, "trip": trip_name, "full_name": name, **values})


class TestTripLocalContacts(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_contacts_are_kept_to_their_trips_missionary(self):
		user_a, a = make_missionary("local-a")
		user_b, _ = make_missionary("local-b")
		t = trip("Local Trip A", a)
		name = contact(t.name, "Local Host", phone="+30 1").name
		frappe.set_user(user_a)
		self.assertIn(name, frappe.get_list(CONTACT, pluck="name"))
		frappe.set_user(user_b)
		self.assertNotIn(name, frappe.get_list(CONTACT, pluck="name"))
		self.assertFalse(frappe.has_permission(CONTACT, "read", name))

	def test_emergency_card_needs_a_phone_and_prints_only_those_marked(self):
		_, missionary = make_missionary("local-card")
		t = trip("Local Card Trip", missionary)
		with self.assertRaises(frappe.ValidationError):
			contact(t.name, "No Phone", on_emergency_card=1)
		contact(
			t.name, "Card Translator", contact_role="Translator", phone="+30 690 555", on_emergency_card=1
		)
		contact(t.name, "Off Card Driver", contact_role="Driver", phone="+30 690 777")
		self.assertEqual([c.full_name for c in t.get_local_contacts()], ["Card Translator"])
		card = frappe.get_print("Mit Trips", t.name, "Emergency Card")
		self.assertIn("Card Translator", card)
		self.assertIn("+30 690 555", card)
		self.assertNotIn("Off Card Driver", card)

	def test_home_flags_a_trip_leaving_soon_with_no_local_contact(self):
		_, missionary = make_missionary("local-home")
		soon = trip(
			"Local Soon Trip", missionary, start_date=add_days(today(), 10), end_date=add_days(today(), 20)
		)
		ready = trip(
			"Local Ready Trip", missionary, start_date=add_days(today(), 12), end_date=add_days(today(), 20)
		)
		contact(ready.name, "Ready Host", phone="+30 2")
		row = next(
			r
			for r in trips_home.get_attention()
			if r and r["label"] == "Leaving within 30 days or under way with no local contact"
		)
		names = row["filters"]["name"][1]
		self.assertIn(soon.name, names)
		self.assertNotIn(ready.name, names)

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["Trips", "Getting Ready", "On the Field"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn("Local Contacts", [link["label"] for link in groups["Getting Ready"]])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
