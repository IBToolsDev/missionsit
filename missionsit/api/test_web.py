# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what visitors send in through the web app: the country they give."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import web

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
LISTING = "Mit Marketplace Listing"


def use_country(test: IntegrationTestCase, country: str) -> None:
	"""Make *country* the site's own for one test, which must roll back."""
	test.addCleanup(frappe.clear_cache)
	test.addCleanup(frappe.db.rollback)
	frappe.db.set_default("country", country)
	frappe.clear_cache()


class TestWeb(IntegrationTestCase):
	def setUp(self):
		use_country(self, "United States")
		self.addCleanup(frappe.set_user, "Administrator")

	def submit_church(self, name: str, country: str | None):
		frappe.set_user("Guest")
		web.submit_churches([{"church_name": name, "country": country}])
		frappe.set_user("Administrator")
		return frappe.get_doc(SUBMISSION, {"church_name": name})

	def submit_listing(self, title: str, **values):
		frappe.set_user("Guest")
		with patch.object(web, "_portal_on", return_value=True):
			web.submit_listing(
				{"listing_title": title, "description": "A room", "phone": "555-0100", **values},
				submitter_name="Sam Sender",
				submitter_email="web-sender@example.com",
			)
		frappe.set_user("Administrator")
		return frappe.get_doc(LISTING, {"listing_title": title})

	def test_a_country_in_another_spelling_is_found(self):
		self.assertEqual(self.submit_listing("Web Leeds Room", country="England").country, "United Kingdom")
		submission = self.submit_church("Web Pyongyang Church", "North Korea")
		self.assertEqual(submission.country, "Korea, Democratic Peoples Republic of")
		submission.status = "Approved"
		submission.save()
		church = frappe.db.get_value(SUBMISSION, submission.name, "church")
		self.assertEqual(frappe.db.get_value(CHURCH, church, "visibility"), "Private")

	def test_no_country_or_an_unknown_one_stays_empty(self):
		for number, country in enumerate((None, "Atlantis")):
			listing = self.submit_listing(f"Web Room {number}", country=country, city="Leeds")
			submission = self.submit_church(f"Web Church {number}", country)
			note = f"Country given: {country}" if country else None
			self.assertFalse(listing.country)
			self.assertEqual(listing.notes, note)
			self.assertFalse(submission.country)
			self.assertEqual(submission.review_notes, note)

	def test_a_church_needs_a_country_to_be_approved(self):
		submission = self.submit_church("Web Nowhere Church", "Atlantis")
		submission.status = "Approved"
		self.assertRaises(frappe.ValidationError, submission.save)
		submission.reload()
		submission.update({"status": "Approved", "country": "Vietnam"})
		submission.save()
		church = frappe.db.get_value(SUBMISSION, submission.name, "church")
		self.assertEqual(
			frappe.db.get_value(CHURCH, church, ["country", "visibility"]), ("Vietnam", "Private")
		)
