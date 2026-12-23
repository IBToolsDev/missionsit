# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for loading the springs, free RV camping and food pantry lists into the Directory's resources."""

import csv
import os
import shutil
import tempfile
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.setup import resource_lists

SPRINGS = (
	"name,spring_type,access,type_terms,locations,address,city,state,zip,country,lat,lng,"
	"cautionary,date_added,source_url"
).split(",")
CAMPING = (
	"source,name,host_org,street,city,state,zip,country,phone,email,website,hours,notes,source_url,lat,lng"
).split(",")
FOOD = (
	"id,name,organization,address,city,state,zip,latitude,longitude,phone,website,resource_type,"
	"data_source,last_verified_date,verification_status,hours_json,requirements_text,"
	"services_offered_json,languages_offered,accepts_walkins,requires_appointment,requires_id,"
	"requires_residency,source_url"
).split(",")


class TestResourceLists(IntegrationTestCase):
	def setUp(self):
		# The import commits as it goes; keep the test's places out of the database.
		commit = patch.object(frappe.db, "commit")
		commit.start()
		self.addCleanup(commit.stop)
		self.addCleanup(frappe.db.rollback)
		folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, folder, True)
		self.folder = folder

	def write(self, file_name: str, columns: list, *rows: dict) -> str:
		path = os.path.join(self.folder, file_name)
		with open(path, "w", newline="", encoding="utf-8") as f:
			writer = csv.DictWriter(f, fieldnames=columns)
			writer.writeheader()
			writer.writerows(rows)
		return path

	def test_springs_keep_every_column_and_load_once(self):
		path = self.write(
			"springs.csv",
			SPRINGS,
			{
				"name": "Test Rock Spring",
				"spring_type": "Free hot spring",
				"access": "Roadside pipe",
				"city": "Testville",
				"state": "NC",
				"country": "USA",
				"lat": "35.5",
				"lng": "-82.5",
				"cautionary": "Boil first",
				"date_added": "2024-05-01",
				"source_url": "findaspring.example/rock",
			},
			{"name": "Test Odd Spring", "spring_type": "Seep", "city": "Testville", "lat": "200", "lng": "5"},
			{"name": "", "city": "Testville"},
		)
		counts = resource_lists.import_springs(path)
		self.assertEqual((counts["added"], counts["no_location"], counts["skipped"]), (2, 1, 1))

		rock = frappe.get_doc(resource_lists.SPRING, {"place_name": "Test Rock Spring"})
		self.assertEqual(
			(
				rock.place_type,
				rock.country,
				rock.latitude,
				rock.caution,
				str(rock.listed_on),
				rock.source_url,
			),
			(
				"Free Hot Spring",
				"United States",
				35.5,
				"Boil first",
				"2024-05-01",
				"https://findaspring.example/rock",
			),
		)
		odd = frappe.get_doc(resource_lists.SPRING, {"place_name": "Test Odd Spring"})
		self.assertEqual((odd.place_type, odd.also_called, odd.latitude), ("Other", "Seep", 0))

		self.assertEqual(resource_lists.import_springs(path)["already"], 2)

	def test_camping_is_free_of_its_sources_kind_and_keeps_bad_contacts_in_notes(self):
		path = self.write(
			"camping-rv.csv",
			CAMPING,
			{
				"source": "rvdumps.com",
				"name": "Test Free Camp",
				"host_org": "Test County",
				"city": "Campville",
				"state": "AZ",
				"email": "not an email",
				"website": "campville.example",
				"hours": "All year",
				"lat": "33.6",
				"lng": "-114.2",
			},
		)
		self.assertEqual(resource_lists.import_camping_rv(path)["added"], 1)
		camp = frappe.get_doc(resource_lists.CAMPING, {"place_name": "Test Free Camp"})
		self.assertEqual(
			(camp.cost_per_night, camp.place_type, camp.dump_station, camp.host, camp.hours, camp.source),
			(0, "Dump Station", 1, "Test County", "All year", "rvdumps.com"),
		)
		self.assertEqual((camp.email, camp.website), (None, "https://campville.example"))
		self.assertIn("Email: not an email", camp.notes)

	def test_food_pantries_at_two_addresses_both_load_with_hours_in_words(self):
		pantry = {
			"name": "Test Hope Pantry",
			"organization": "Test Hope Ministries",
			"city": "Pantryville",
			"state": "TX",
			"latitude": "30.1",
			"longitude": "-95.4",
			"resource_type": "mobile_pantry",
			"data_source": "plentiful_org",
			"last_verified_date": "2026-11-02",
			"hours_json": '{"tue":"10am-2pm","mon-fri":"9am-noon"}',
			"accepts_walkins": "true",
			"source_url": "https://feed.example/1",
		}
		path = self.write(
			"food-pantries.csv",
			FOOD,
			{**pantry, "address": "1 First St"},
			{**pantry, "address": "2 Second St", "hours_json": "Mo-Fr 08:30-12:00", "resource_type": ""},
			{**pantry, "name": "Test Island Pantry", "state": "GU", "address": "3 Third St"},
		)
		self.assertEqual(resource_lists.import_food_pantries(path)["added"], 3)

		first = frappe.get_doc(resource_lists.FOOD, {"address": "1 First St"})
		self.assertEqual(
			(
				first.place_type,
				first.run_by,
				first.open_hours,
				first.accepts_walk_ins,
				first.requires_id,
				str(first.verified_on),
				first.source,
				first.country,
			),
			(
				"Mobile Pantry",
				"Test Hope Ministries",
				"Tue 10am-2pm\nMon-Fri 9am-noon",
				1,
				0,
				"2026-11-02",
				"plentiful_org",
				"United States",
			),
		)
		second = frappe.get_doc(resource_lists.FOOD, {"address": "2 Second St"})
		self.assertEqual((second.place_type, second.open_hours), ("Other", "Mo-Fr 08:30-12:00"))
		island = frappe.get_doc(resource_lists.FOOD, {"place_name": "Test Island Pantry"})
		self.assertEqual(island.country, "Guam")

		self.assertEqual(resource_lists.import_food_pantries(path)["already"], 3)

	def test_a_place_in_an_unknown_country_is_held(self):
		path = self.write(
			"springs.csv",
			SPRINGS,
			{"name": "Test Hanoi Spring", "city": "Hanoi", "country": "Viet Nam"},
			{"name": "Test Lost Spring", "city": "Poseidonis", "country": "Atlantis"},
		)
		counts = resource_lists.import_springs(path)
		self.assertEqual((counts["added"], counts["held"]), (1, 1))
		self.assertEqual(
			frappe.db.get_value(resource_lists.SPRING, {"place_name": "Test Hanoi Spring"}, "country"),
			"Vietnam",
		)
		with open(path.replace(".csv", "-held.csv"), newline="") as f:
			row = next(csv.DictReader(f))
		self.assertEqual(
			(row["place_name"], row["reason"]), ("Test Lost Spring", "Country not known: Atlantis")
		)

	def test_a_date_that_cannot_be_read_is_left_empty(self):
		dates = ("unknown", "02/30/2024", "n/a", "2024-05-01")
		rows = [{"name": f"Test Date Spring {n}", "date_added": date} for n, date in enumerate(dates)]
		counts = resource_lists.import_springs(self.write("springs.csv", SPRINGS, *rows))
		self.assertEqual((counts["added"], counts["errors"]), (4, 0))
		listed = frappe.get_all(
			resource_lists.SPRING,
			filters={"place_name": ["like", "Test Date Spring%"], "listed_on": ["is", "set"]},
			pluck="place_name",
		)
		self.assertEqual(listed, ["Test Date Spring 3"])
