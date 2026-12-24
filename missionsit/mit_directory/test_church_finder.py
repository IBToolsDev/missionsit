# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the church finder that EvangelizeIT reads through the `ibt_church_finder` hook: the
Active Public churches nearest a point, nearest first."""

import json

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_directory.api import NEARBY_LIMIT, get_nearby_churches

CHURCH = "Mit Directory Church"
# A point in the South Pacific, far from every other church on a site.
HERE = (-48.8767, -123.3933)
KEYS = {"name", "title", "city", "region", "country", "distance_km", "website", "phone"}


def pin(latitude: float) -> str:
	return json.dumps(
		{
			"type": "FeatureCollection",
			"features": [
				{
					"type": "Feature",
					"properties": {},
					"geometry": {"type": "Point", "coordinates": [HERE[1], latitude]},
				}
			],
		}
	)


def make_church(key: str, latitude: float | None, status: str = "Active", visibility: str = "Public") -> str:
	return (
		frappe.get_doc(
			{
				"doctype": CHURCH,
				"church_name": f"Finder Test {key}",
				"status": status,
				"visibility": visibility,
				"city": "Sea Town",
				"state_province": "Deep Region",
				"website": "https://example.com",
				"phone": "+1 555 0102",
				"location": pin(latitude) if latitude is not None else None,
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestChurchFinder(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# Inserted farthest first, so that the order of the results comes from the distance.
		cls.far = make_church("far", HERE[0] + 0.9)
		cls.middle = make_church("middle", HERE[0] + 0.3)
		cls.near = make_church("near", HERE[0] + 0.1)
		# More than the finder ever gives, all farther away.
		for number in range(NEARBY_LIMIT):
			make_church(f"crowd {number}", HERE[0] + 1 + number / 100)
		cls.left_out = [
			make_church("private", HERE[0], visibility="Private"),
			make_church("closed", HERE[0], status="Closed"),
			make_church("unknown", HERE[0], status="Unknown"),
			make_church("no pin", None),
		]

	def test_nearest_first_with_the_finder_fields(self):
		found = get_nearby_churches(*HERE)

		self.assertEqual([church["name"] for church in found[:3]], [self.near, self.middle, self.far])
		self.assertEqual(set(found[0]), KEYS)
		self.assertEqual(found[0]["title"], "Finder Test near")
		self.assertEqual((found[0]["city"], found[0]["region"]), ("Sea Town", "Deep Region"))
		self.assertEqual((found[0]["website"], found[0]["phone"]), ("https://example.com", "+1 555 0102"))
		self.assertAlmostEqual(found[0]["distance_km"], 11.1, delta=0.1)

	def test_limit(self):
		self.assertEqual(
			[church["name"] for church in get_nearby_churches(*HERE, limit=2)], [self.near, self.middle]
		)
		self.assertEqual(len(get_nearby_churches(*HERE, limit=1000)), NEARBY_LIMIT)
		self.assertEqual(get_nearby_churches(*HERE, limit=0), [])

	def test_private_inactive_and_unpinned_churches_are_left_out(self):
		names = {church["name"] for church in get_nearby_churches(*HERE, limit=NEARBY_LIMIT)}

		self.assertIn(self.near, names)
		self.assertFalse(names.intersection(self.left_out))

	def test_a_point_off_the_map_is_refused(self):
		for point in ((91, 0), (0, 181), (float("nan"), 0)):
			with self.subTest(point=point), self.assertRaises(frappe.ValidationError):
				get_nearby_churches(*point)

	def test_the_hook_names_the_finder(self):
		self.assertEqual(
			frappe.get_hooks("ibt_church_finder", app_name="missionsit"),
			["missionsit.mit_directory.api.get_nearby_churches"],
		)
