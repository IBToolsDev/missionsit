# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Directory's resources: each place keeps a location on the globe, the church map pins
the Active places of the list picked under Resources, and the menu links the three lists. Also the
church map's layers: each drop-down is a layer of its own, and None leaves it off."""

import json

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map import (
	get_church_map,
)
from missionsit.mit_directory.resources import RESOURCES

SPRING = "Mit Directory Spring Water"
SIDEBAR = "missionsit/mit_directory/sidebar/mit_directory/mit_directory.json"


def make_spring(name: str, **fields):
	return frappe.get_doc({"doctype": SPRING, "place_name": name, **fields}).insert()


class TestResources(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_location_needs_both_numbers_on_the_globe(self):
		for fields in ({"latitude": 35.1}, {"longitude": -80.2}, {"latitude": 95, "longitude": 10}):
			with self.assertRaises(frappe.ValidationError, msg=fields):
				make_spring("Off the Globe", **fields)
		self.assertTrue(make_spring("No Location Yet").name)

	def test_map_pins_active_places_of_the_picked_list(self):
		pinned = make_spring("Map Test Spring", latitude=35.5951, longitude=-82.5515)
		make_spring("Map Test Closed", latitude=35.6, longitude=-82.6, status="Closed")
		make_spring("Map Test Unplaced")

		names = {r["name"] for r in get_church_map(resources="Spring Water")["layers"]["resources"]}
		self.assertIn("Map Test Spring", names)
		self.assertNotIn("Map Test Closed", names)
		self.assertNotIn("Map Test Unplaced", names)
		pin = next(
			r
			for r in get_church_map(resources="Spring Water")["layers"]["resources"]
			if r["id"] == pinned.name
		)
		self.assertEqual((pin["doctype"], pin["lat"], pin["lng"]), (SPRING, 35.5951, -82.5515))

		self.assertEqual(get_church_map()["layers"]["resources"], [])
		self.assertEqual(get_church_map(resources="Not a list")["layers"]["resources"], [])

	def test_map_gives_no_resources_to_those_it_is_not_for(self):
		frappe.set_user("Guest")
		self.assertNotIn("layers", get_church_map(resources="Spring Water"))

	def test_each_drop_down_is_a_layer_that_none_leaves_off(self):
		church = frappe.get_doc(
			{
				"doctype": "Mit Directory Church",
				"church_name": "Layer Test Church",
				"status": "Active",
				"location": '{"type":"FeatureCollection","features":[{"type":"Feature","properties":{},'
				'"geometry":{"type":"Point","coordinates":[-82.5,35.5]}}]}',
				"accommodations": [{"accommodation_type": "RV Space", "available": 1}],
			}
		).insert()

		def ids(layers, key):
			return {pin["id"] for pin in layers[key]}

		layers = get_church_map(view="None", accommodation="RV Space")["layers"]
		self.assertEqual(layers["show"], [])
		self.assertEqual(layers["visits"], [])
		self.assertIn(church.name, ids(layers, "accommodation"))

		layers = get_church_map(view="Active", accommodation="RV Space", visits="Not Visited")["layers"]
		for key in ("show", "visits", "accommodation"):
			self.assertIn(church.name, ids(layers, key), key)
		self.assertNotIn(church.name, ids(get_church_map(visits="Visited")["layers"], "visits"))

		self.assertEqual(
			get_church_map(view="None")["layers"],
			{"show": [], "visits": [], "accommodation": [], "resources": []},
		)

	def test_menu_links_each_resource_list(self):
		with open(frappe.get_app_path("missionsit", "..", SIDEBAR)) as sidebar:
			links = {item.get("link_to") for item in json.load(sidebar)["items"]}
		self.assertLessEqual(set(RESOURCES.values()), links)

	def test_menu_groups_the_lists_under_people_ministries_and_on_the_road(self):
		with open(frappe.get_app_path("missionsit", "..", SIDEBAR)) as sidebar:
			items = json.load(sidebar)["items"]
		groups, current = {}, None
		for item in items:
			if item["type"] == "Section Break":
				current = groups.setdefault(item["label"], [])
			elif item["type"] == "Link" and current is not None:
				current.append(item["label"])
		self.assertEqual([i["type"] for i in items[:2]], ["Link", "Spacer"])
		self.assertEqual(
			groups,
			{
				"People": ["Missionaries", "Missionary Teams", "Tentmakers", "Organizations", "Embassies"],
				"Ministries": [
					"Churches",
					"Christian Camps",
					"Training Institutions",
					"Member Care",
					"Hospitals",
				],
				"On the Road": ["Camping RV", "Spring Water", "Food Pantries", "Laundromats", "Rest Areas"],
			},
		)
		# Each list in the On the Road group is a Resources choice on the church map.
		self.assertEqual(groups["On the Road"], list(RESOURCES))
