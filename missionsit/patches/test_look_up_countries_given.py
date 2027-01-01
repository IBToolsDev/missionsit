# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the patch that looks up again the countries that visitors gave."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api.test_web import use_country
from missionsit.mit_deputation.test_deputation_log import make
from missionsit.patches import look_up_countries_given

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
LISTING = "Mit Marketplace Listing"


class TestLookUpCountriesGiven(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)

	def test_a_country_that_a_visitor_gave_is_looked_up_again(self):
		use_country(self, "United States")

		def add(given: str, country: str = "United States") -> tuple[str, str]:
			church = make({"doctype": CHURCH, "church_name": given, "country": country}).name
			submission = make(
				{
					"doctype": SUBMISSION,
					"church_name": given,
					"country": country,
					"church": church,
					"review_notes": f"Email given: x\n{given}",
				}
			).name
			return church, submission

		laos = add("Country given: Laos")
		england = add("País indicado: Inglaterra")
		unknown = add("Country given: Atlantis")
		set_by_hand = add("Country given: Laos", "Thailand")
		look_up_countries_given.execute()

		def countries(names: tuple[str, str]) -> tuple:
			church, submission = names
			return (
				*frappe.db.get_value(CHURCH, church, ["country", "visibility"]),
				frappe.db.get_value(SUBMISSION, submission, "country"),
			)

		self.assertEqual(
			countries(laos),
			("Lao Peoples Democratic Republic", "Private", "Lao Peoples Democratic Republic"),
		)
		self.assertEqual(countries(england), ("United Kingdom", "Public", "United Kingdom"))
		self.assertEqual(countries(unknown), ("United States", "Public", ""))
		self.assertEqual(countries(set_by_hand), ("Thailand", "Public", "Thailand"))

	def test_a_church_under_the_sites_own_country_record_turns_private(self):
		churches = []
		for name in ("North Korea", "Tierra Uno"):
			country = frappe.get_doc({"doctype": "Country", "country_name": name, "code": "kp"})
			country.insert(ignore_if_duplicate=True)
			churches.append(make({"doctype": CHURCH, "church_name": name, "country": "Japan"}).name)
			frappe.db.set_value(CHURCH, churches[-1], "country", name)
		look_up_countries_given.execute()
		for church in churches:
			self.assertEqual(frappe.db.get_value(CHURCH, church, "visibility"), "Private")

	def test_the_country_of_a_listing_is_looked_up_again(self):
		use_country(self, "United States")
		values = {"doctype": LISTING, "listing_type": "Housing", "country": "United States"}
		listings = [
			make({**values, "listing_title": f"Upgrade {name}", "notes": f"Country given: {name}"}).name
			for name in ("England", "Atlantis")
		]
		look_up_countries_given.execute()
		found = [frappe.db.get_value(LISTING, name, "country") for name in listings]
		self.assertEqual(found, ["United Kingdom", ""])
