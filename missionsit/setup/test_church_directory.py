# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for loading the church list: a re-run fills in what is missing, and update_churches corrects
the churches that came from the list, but never ones that people have checked."""

import contextlib
import csv
import io
import json
import os
import shutil
import tempfile
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import web
from missionsit.mit_directory.api import get_public_map_pins
from missionsit.patches import fix_church_map_pin_flags
from missionsit.setup import church_directory as directory

CHURCH = "Mit Directory Church"
COLUMNS = ("church_name", "address_line", "city", "state_province", "postal_code", "country", "location")


def pin(lng: float, lat: float) -> str:
	return directory._point_from(lat, lng)


class TestChurchDirectory(IntegrationTestCase):
	def setUp(self):
		# The import commits as it goes; keep the test's churches out of the database.
		commit = patch.object(frappe.db, "commit")
		commit.start()
		self.addCleanup(commit.stop)
		self.addCleanup(frappe.db.rollback)
		folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, folder, True)
		self.path = os.path.join(folder, "test-churches.csv")

	def write(self, *rows):
		with open(self.path, "w", newline="", encoding="utf-8") as f:
			writer = csv.DictWriter(f, fieldnames=COLUMNS)
			writer.writeheader()
			writer.writerows(rows)

	def church(self, name: str, **values) -> str:
		doc = frappe.get_doc(
			{
				"doctype": CHURCH,
				"church_name": name,
				"city": "Testville",
				"state_province": "TX",
				"postal_code": "75001",
				"country": "United States",
				"address_line": "1 Old Road",
				"location": pin(-96.8, 32.9),
				"status": "Active",
				"data_source": os.path.basename(self.path),
				**values,
			}
		).insert(ignore_permissions=True)
		return doc.name

	def row(self, name: str, **values) -> dict:
		return {
			"church_name": name,
			"city": "Testville",
			"state_province": "TX",
			"postal_code": "75001",
			"country": "United States",
			"address_line": "1 Old Road",
			"location": pin(-96.8, 32.9),
			**values,
		}

	def test_preview_changes_nothing_and_save_corrects(self):
		name = self.church("Test Corrected Baptist")
		self.write(
			self.row("Test Corrected Baptist", address_line="9 New Street", location=pin(-96.805, 32.9))
		)
		counts = directory.update_churches(self.path)
		self.assertEqual((counts["address_line"], counts["location"]), (1, 1))
		self.assertEqual(frappe.db.get_value(CHURCH, name, "address_line"), "1 Old Road")

		directory.update_churches(self.path, save=1)
		doc = frappe.get_doc(CHURCH, name)
		self.assertEqual(doc.address_line, "9 New Street")
		self.assertAlmostEqual(json.loads(doc.location)["features"][0]["geometry"]["coordinates"][0], -96.805)

	def test_a_church_moved_into_a_restricted_country_turns_private(self):
		name = self.church("Test Ankara Baptist", visibility="Public")
		self.write(self.row("Test Ankara Baptist", country="Turkey", location="-96.8 32.9"))
		directory.update_churches(self.path, save=1)
		self.assertEqual(frappe.db.get_value(CHURCH, name, ["country", "visibility"]), ("Türkiye", "Private"))

	def test_small_differences_and_blanks_change_nothing(self):
		self.church("Test Steady Baptist")
		self.write(
			self.row(
				"Test Steady Baptist",
				address_line="1, OLD  road",
				location=pin(-96.80005, 32.90005),
				country="",
			)
		)
		counts = directory.update_churches(self.path)
		self.assertEqual(counts["same_address"], 1)
		self.assertFalse(any(counts[field] for field in directory.CORRECTED_FIELDS))

	def test_churches_people_checked_or_from_another_source_are_left_alone(self):
		verified = self.church("Test Verified Baptist", last_verified=frappe.utils.now_datetime())
		updated = self.church("Test Updated Baptist", info_changes=[{"updated_info": "New pastor"}])
		other = self.church("Test Other Baptist", data_source="other-list.csv")
		self.write(
			*(
				self.row(n, address_line="9 New Street")
				for n in ("Test Verified Baptist", "Test Updated Baptist", "Test Other Baptist")
			)
		)
		counts = directory.update_churches(self.path, save=1)
		self.assertEqual((counts["protected"], counts["other_source"], counts["address_line"]), (2, 1, 0))
		for name in (verified, updated, other):
			self.assertEqual(frappe.db.get_value(CHURCH, name, "address_line"), "1 Old Road")

	def test_rows_that_disagree_leave_the_church_alone(self):
		name = self.church("Test Twice Baptist")
		self.write(
			self.row("Test Twice Baptist", address_line="9 New Street"),
			self.row("Test Twice Baptist", address_line="12 Other Avenue"),
		)
		counts = directory.update_churches(self.path, save=1)
		self.assertEqual(counts["conflict"], 1)
		self.assertEqual(frappe.db.get_value(CHURCH, name, "address_line"), "1 Old Road")

	def test_import_sets_the_pin_flag_and_reads_short_country_names(self):
		name = self.church("Test Unpinned Baptist", location=None)
		self.write(
			self.row("Test Unpinned Baptist"),
			self.row(
				"Test Moscow Baptist",
				city="Moscow",
				state_province="Moscow",
				country="Russia",
				postal_code="",
			),
		)
		directory.import_churches(self.path)
		self.assertEqual(frappe.db.get_value(CHURCH, name, "has_location"), 1)
		new = frappe.db.get_value(CHURCH, {"church_name": "Test Moscow Baptist"}, ["country", "visibility"])
		self.assertEqual(new, ("Russian Federation", "Private"))

	def test_a_restricted_country_in_any_spelling_stays_off_the_public_map(self):
		spellings = ("Viet Nam", "North Korea", "Burma", "Laos", "Syrian Arab Republic", "PRC", "Nort Korea")
		self.write(
			*(
				self.row(f"Test {country} Baptist", country=country, location=pin(100 + n, 20))
				for n, country in enumerate(spellings)
			),
			self.row("Test United States Baptist"),
		)
		counts = directory.import_churches(self.path)
		self.assertEqual((counts["created"], counts["held"]), (7, 1))
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		on_map = {church["name"] for church in get_public_map_pins()["churches"]}
		self.assertEqual(
			on_map & {f"Test {country} Baptist" for country in (*spellings, "United States")},
			{"Test United States Baptist"},
		)

	def test_rows_with_an_unknown_country_are_held_and_counted_by_name(self):
		self.church("Test Known Baptist")
		self.write(
			self.row("Test Nowhere Baptist", country="Atlantis", location=""),
			self.row("Test Lost Baptist", country="Atlantis"),
			self.row("Test Blank Baptist", country=""),
			self.row("Test Known Baptist", country="Atlantis"),
		)
		with contextlib.redirect_stdout(io.StringIO()) as printed:
			counts = directory.import_churches(self.path)
		self.assertEqual((counts["created"], counts["held"], counts["skipped"]), (1, 2, 1))
		self.assertIn("2: Country not known: Atlantis", printed.getvalue())
		self.assertFalse(frappe.db.exists(CHURCH, {"church_name": "Test Nowhere Baptist"}))
		with open(self.path.replace(".csv", "-held.csv"), newline="") as f:
			self.assertEqual([row["line"] for row in csv.DictReader(f)], ["2", "3"])

		counts = directory.update_churches(self.path, save=1)
		self.assertEqual((counts["held"], counts["unmatched"]), (1, 2))

	def test_prophets_chambers_hold_an_unknown_country_too(self):
		known = self.church("Test Host Baptist")
		with open(self.path, "w", newline="", encoding="utf-8") as f:
			writer = csv.writer(f)
			writer.writerow(("directory_name", "address", "city", "state", "zip", "country", "lat", "lng"))
			writer.writerow(("Test Hanoi Baptist", "1 Road", "Hanoi", "", "", "Viet Nam", "21", "105.8"))
			writer.writerow(("Test Nowhere Baptist", "1 Road", "Poseidonis", "", "", "Atlantis", "21", "-30"))
			writer.writerow(("Test Host Baptist", "", "Testville", "TX", "", "Atlantis", "", ""))
		counts = directory.import_prophets_chambers(self.path)
		self.assertEqual((counts["created"], counts["marked"], counts["held"]), (1, 2, 1))
		self.assertEqual(
			frappe.db.get_value(CHURCH, {"church_name": "Test Hanoi Baptist"}, ["country", "visibility"]),
			("Vietnam", "Private"),
		)
		self.assertTrue(frappe.get_doc(CHURCH, known).accommodations)

	def test_a_public_church_gets_no_pin_when_the_list_puts_it_in_a_restricted_country(self):
		rows = (("Test Hanoi Baptist", "Viet Nam"), ("Test Lost Baptist", "Atlantis"))
		names = [self.church(name, location=None) for name, country in rows]
		private = self.church("Test Havana Baptist", location=None, country="Cuba")
		self.write(
			*(self.row(name, country=country) for name, country in rows),
			self.row("Test Havana Baptist", country="CUB"),
		)
		counts = directory.import_churches(self.path)
		self.assertEqual((counts["held"], counts["pinned"]), (2, 1))

		with open(self.path, "w", newline="", encoding="utf-8") as f:
			writer = csv.writer(f)
			writer.writerow(("directory_name", "city", "state", "country", "lat", "lng"))
			writer.writerows((name, "Testville", "TX", country, 32.9, -96.8) for name, country in rows)
		counts = directory.import_prophets_chambers(self.path)
		self.assertEqual((counts["held"], counts["pinned"]), (2, 0))

		for name in names:
			self.assertFalse(frappe.db.get_value(CHURCH, name, "has_location"))
		self.assertTrue(frappe.db.get_value(CHURCH, private, "has_location"))

	def test_patch_sets_the_pin_flag_from_the_location(self):
		pinned = self.church("Test Flag Baptist")
		frappe.db.set_value(CHURCH, pinned, "has_location", 0)
		fix_church_map_pin_flags.execute()
		self.assertEqual(frappe.db.get_value(CHURCH, pinned, "has_location"), 1)

	def test_a_same_named_church_over_a_kilometre_away_is_a_new_church(self):
		self.church("Test Common Baptist", address_line=None)
		self.church("Test Common Baptist", city="Elsewhere")  # the name is not unique
		self.write(self.row("Test Common Baptist", address_line="", location=pin(-96.8, 33.1)))  # about 22 km
		counts = directory.import_churches(self.path)
		self.assertEqual((counts["created"], counts["held"]), (1, 0))
		self.assertEqual(
			frappe.db.count(CHURCH, {"church_name": "Test Common Baptist", "city": "Testville"}), 2
		)

	def test_far_rows_with_a_wrong_looking_pin_or_an_address_are_held(self):
		far = {
			"Test Far Baptist": dict(location=pin(-96.8, 34.0), address_line=""),  # about 120 km
			"Test Unique Baptist": dict(location=pin(-96.8, 33.3), address_line=""),  # about 45 km
			"Test Listed Baptist": dict(location=pin(-96.8, 32.95), address_line="5 Elm St"),  # about 6 km
		}
		for name in far:
			self.church(name)
			if name != "Test Unique Baptist":
				self.church(name, city="Elsewhere")  # so only this name is unique
		self.write(*(self.row(name, **values) for name, values in far.items()))
		counts = directory.import_churches(self.path)
		self.assertEqual((counts["created"], counts["held"]), (0, 3))
		with open(self.path.replace(".csv", "-held.csv"), newline="") as f:
			reasons = {row["church_name"]: row["reason"] for row in csv.DictReader(f)}
		self.assertIn("100 km", reasons["Test Far Baptist"])
		self.assertIn("Unique name", reasons["Test Unique Baptist"])
		self.assertIn("street address", reasons["Test Listed Baptist"])

	def test_update_never_moves_a_church_to_a_far_pin(self):
		name = self.church("Test Anchored Baptist")
		self.church("Test Anchored Baptist", city="Elsewhere")
		self.write(self.row("Test Anchored Baptist", location=pin(-96.8, 33.1), address_line="9 New Street"))
		counts = directory.update_churches(self.path, save=1)
		self.assertEqual((counts["location"], counts["address_line"], counts["held"]), (0, 0, 1))
		self.assertEqual(frappe.db.get_value(CHURCH, name, "address_line"), "1 Old Road")

	def test_import_takes_each_rows_status(self):
		path = self.path
		with open(path, "w", newline="", encoding="utf-8") as f:
			writer = csv.DictWriter(f, fieldnames=(*COLUMNS, "status"))
			writer.writeheader()
			writer.writerow(self.row("Test Closed Baptist", status="Closed"))
			writer.writerow(self.row("Test Open Baptist", city="Opentown", status="Active"))
			writer.writerow(self.row("Test Odd Baptist", city="Oddtown", status="Moved"))
		self.assertEqual(directory.import_churches(path)["created"], 3)
		status = dict(
			frappe.get_all(
				CHURCH,
				filters={"church_name": ["like", "Test % Baptist"]},
				fields=["church_name", "status"],
				as_list=True,
			)
		)
		self.assertEqual(
			status,
			{"Test Closed Baptist": "Closed", "Test Open Baptist": "Active", "Test Odd Baptist": "Active"},
		)

	def test_location_may_be_lng_lat_text(self):
		for raw in ("-96.8 33.1", "POINT(-96.8 33.1)", "point (-96.8, 33.1)"):
			self.assertEqual(json.loads(directory._point(raw)), json.loads(pin(-96.8, 33.1)), raw)
		self.assertIsNone(directory._point("33.1 -196.8"))

	def test_a_second_run_adds_nothing_when_a_row_fits_several_churches(self):
		self.write(
			self.row("Test Twin Baptist", postal_code="", address_line=""),
			self.row("Test Twin Baptist", postal_code="", address_line="", location=pin(-96.8, 33.1)),
			self.row("Test Twin Baptist", postal_code="", address_line="", location=""),
		)
		for _run in range(3):
			counts = directory.import_churches(self.path)
			self.assertEqual(frappe.db.count(CHURCH, {"church_name": "Test Twin Baptist"}), 2)
			self.assertEqual(counts["held"], 1)

	def test_prophets_chambers_tell_churches_of_one_name_apart_by_pin(self):
		for city, location in (("Testville", pin(-96.8, 32.9)), ("Testville", pin(-96.8, 33.1))):
			self.church("Test Chamber Baptist", city=city, location=location)
		with open(self.path, "w", newline="", encoding="utf-8") as f:
			writer = csv.writer(f)
			writer.writerow(("directory_name", "city", "state", "zip", "lat", "lng"))
			writer.writerow(("Test Chamber Baptist", "Testville", "TX", "", "33.1", "-96.8"))
			writer.writerow(("Test Chamber Baptist", "Testville", "TX", "", "", ""))
			writer.writerow(("Test Chamber Baptist", "", "", "", "", ""))
			writer.writerow(("Test Chamber Baptist", "Testville", "TX", "79999", "32.5", "-96.8"))
		for _run in range(3):
			counts = directory.import_prophets_chambers(self.path)
			# The postal code that no church has is another church; two rows cannot be told apart.
			self.assertEqual(frappe.db.count(CHURCH, {"church_name": "Test Chamber Baptist"}), 3)
			self.assertEqual(counts["held"], 2)

	def test_a_prophets_chamber_without_a_city_is_not_given_to_a_church_elsewhere(self):
		self.church("Test Roomy Baptist", city="Testville", postal_code="75001")
		self.church("Test Roomy Baptist", city="Elsewhere", postal_code=None)
		with open(self.path, "w", newline="", encoding="utf-8") as f:
			csv.writer(f).writerows((("directory_name", "zip"), ("Test Roomy Baptist", "79999")))
		counts = directory.import_prophets_chambers(self.path)
		self.assertEqual((counts["marked"], counts["held"]), (0, 1))

	def test_a_contact_that_cannot_be_saved_goes_to_the_notes(self):
		rows = (
			{"church_name": "Test Extension Baptist", "phone": "555-1234 ext. 5", "website": "www.a.org"},
			{"church_name": "Test Email Baptist", "email": "not an email", "phone": "555-1234"},
		)
		with open(self.path, "w", newline="", encoding="utf-8") as f:
			writer = csv.DictWriter(f, fieldnames=("church_name", "phone", "email", "website"))
			writer.writeheader()
			writer.writerows(rows)
		counts = directory.import_churches(self.path)
		self.assertEqual((counts["created"], counts["errors"]), (2, 0))
		first = frappe.db.get_value(
			CHURCH, {"church_name": rows[0]["church_name"]}, ["phone", "website", "notes"], as_dict=True
		)
		self.assertEqual((first.phone or None, first.website), (None, "https://www.a.org"))
		self.assertIn("555-1234 ext. 5", first.notes)

		self.assertEqual(web.submit_churches(list(rows)), {"received": 2})
		submission = frappe.get_doc(
			"Mit Directory Church Submission", {"church_name": rows[0]["church_name"]}
		)
		self.assertEqual((submission.phone or None, submission.website), (None, "https://www.a.org"))
		self.assertIn("Phone given: 555-1234 ext. 5", submission.review_notes)

	def test_only_a_web_address_is_a_website(self):
		for given, saved in (
			("example.org", "https://example.org"),
			("http://example.org/a?b=1", "http://example.org/a?b=1"),
			("n/a", None),
			("javascript://example.org/%0a", None),
		):
			values = {"website": given}
			bad = directory.take_bad_contacts(values)
			self.assertEqual((values["website"], bad), (saved, [] if saved else [("website", given)]))

	def test_update_reads_a_pin_given_as_text(self):
		name = self.church("Test Text Pin Baptist")
		self.write(self.row("Test Text Pin Baptist", location="-96.8 32.9", address_line="9 New Street"))
		counts = directory.update_churches(self.path, save=1)
		self.assertEqual((counts["address_line"], counts["held"]), (1, 0))
		self.assertEqual(frappe.db.get_value(CHURCH, name, "address_line"), "9 New Street")
