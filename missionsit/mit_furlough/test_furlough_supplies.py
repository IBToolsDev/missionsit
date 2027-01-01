# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for field supplies and the Furlough home: gifts and purchases, the shipment a supply goes in, the
readiness checklist, what is still to buy, and the menu's three groups."""

import json
import os

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make
from missionsit.mit_furlough.page.furlough import furlough as home
from missionsit.mit_furlough.test_furlough_records import make_furlough

SUPPLY = "Mit Furlough Field Supply"
MENU = os.path.join(os.path.dirname(__file__), "sidebar", "mit_furlough", "mit_furlough.json")


def section(key: str) -> dict | None:
	return next((s for s in home.get_home()["sections"] if s and s["key"] == key), None)


class TestFurloughSupplies(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_gift_is_given_named_and_free_and_purchase_drops_gift_fields(self):
		_, missionary, furlough = make_furlough("supply-gift")
		supporter = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Supply Giver", "missionary": missionary}
		).name
		gift = make(
			{
				"doctype": SUPPLY,
				"furlough": furlough,
				"item_name": "Filter",
				"source": "Gift",
				"supporter": supporter,
				"cost": 50,
			}
		)
		self.assertEqual(
			(gift.status, gift.given_by, gift.cost, gift.missionary), ("Given", "Supply Giver", 0, missionary)
		)
		bought = make(
			{
				"doctype": SUPPLY,
				"furlough": furlough,
				"item_name": "Shoes",
				"given_by": "Someone",
				"thank_you_sent": 1,
			}
		)
		self.assertEqual((bought.status, bought.given_by, bought.thank_you_sent), ("To Buy", None, 0))

	def test_supporter_and_shipment_must_belong_to_the_furlough(self):
		_, _, furlough = make_furlough("supply-reach")
		_, other_missionary, other = make_furlough("supply-reach-other")
		stranger = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Supply Stranger",
				"missionary": other_missionary,
			}
		).name
		with self.assertRaises(frappe.ValidationError):
			make(
				{
					"doctype": SUPPLY,
					"furlough": furlough,
					"item_name": "X",
					"source": "Gift",
					"supporter": stranger,
				}
			)
		shipment = make(
			{"doctype": "Mit Furlough Shipment", "furlough": other, "shipment_name": "Other bags"}
		).name
		with self.assertRaises(frappe.ValidationError):
			make({"doctype": SUPPLY, "furlough": furlough, "item_name": "Y", "shipment": shipment})

	def test_supplies_are_kept_to_their_missionary(self):
		user, _, furlough = make_furlough("supply-mine")
		other_user, _, _ = make_furlough("supply-theirs")
		name = make({"doctype": SUPPLY, "furlough": furlough, "item_name": "Mine"}).name
		frappe.set_user(user)
		self.assertIn(name, frappe.get_list(SUPPLY, pluck="name"))
		frappe.set_user(other_user)
		self.assertNotIn(name, frappe.get_list(SUPPLY, pluck="name"))
		self.assertFalse(frappe.has_permission(SUPPLY, "read", name))

	def test_home_shows_readiness_and_what_is_left_to_buy(self):
		user, _, furlough = make_furlough("supply-home")
		make(
			{
				"doctype": "Mit Furlough Housing",
				"furlough": furlough,
				"place_name": "Supply house",
				"status": "Confirmed",
			}
		)
		make(
			{
				"doctype": "Mit Furlough Travel",
				"furlough": furlough,
				"status": "Planning",
				"travel_date": today(),
			}
		)
		soon = make(
			{
				"doctype": SUPPLY,
				"furlough": furlough,
				"item_name": "Soon",
				"need_by": add_days(today(), 3),
				"cost": 10,
			}
		)
		make(
			{
				"doctype": SUPPLY,
				"furlough": furlough,
				"item_name": "Later",
				"need_by": add_days(today(), 60),
				"cost": 5,
			}
		)
		make({"doctype": SUPPLY, "furlough": furlough, "item_name": "Undated"})
		make({"doctype": SUPPLY, "furlough": furlough, "item_name": "Packed", "status": "Packed"})
		frappe.set_user(user)
		ready = {r["label"]: r["done"] for r in section("ready")["rows"]}
		self.assertTrue(ready["Somewhere to stay"])
		self.assertFalse(ready["Travel booked"])
		self.assertEqual(len(ready), len(home.READY_PARTS))
		supplies = section("supplies")
		self.assertEqual([r["title"] for r in supplies["rows"]], ["Soon", "Later", "Undated"])
		self.assertEqual(supplies["count"], 3)
		row = next(
			r for r in home.get_attention() if r and r["doctype"] == SUPPLY and "two weeks" in r["label"]
		)
		self.assertEqual(frappe.get_list(SUPPLY, filters=row["filters"], pluck="name"), [soon.name])

	def test_menu_groups_the_lists_in_three(self):
		with open(MENU) as f:
			items = json.load(f)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item)
		self.assertEqual(list(groups), ["Plan", "Living at Home", "Care and Connection"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn("Field Supplies", [link["label"] for link in groups["Living at Home"]])
		icons = [link["icon"] for links in groups.values() for link in links]
		self.assertEqual(len(icons), len(set(icons)))
