# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what visitors send in through the web app: the country they give, the notes for the reviewer,
and who sees how to reach the person behind a Marketplace listing."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import portal, web
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.test_tentmaker_scope import make_user
from missionsit.www.apply import submit_application

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
LISTING = "Mit Marketplace Listing"
PRAYER = "Mit Prayer Request"
APPLICATION = "Mit Trips Application"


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
			for doc in (listing, submission):
				self.assertFalse(doc.country)
				self.assertEqual(doc.review_notes, note)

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

	def test_every_form_drops_what_a_blocked_sender_sends(self):
		blocked = make({"doctype": "Mit Web App Blocked Sender", "sender": "@web-blocked.example"})
		sender = "bad@web-blocked.example"
		trip = make(
			{
				"doctype": "Mit Trips",
				"trip_name": "Web Blocked Trip",
				"destination": "Crete",
				"status": "Open",
				"start_date": frappe.utils.add_days(frappe.utils.today(), 30),
				"end_date": frappe.utils.add_days(frappe.utils.today(), 40),
			}
		)
		counts = [frappe.db.count(doctype) for doctype in (PRAYER, LISTING, SUBMISSION, APPLICATION)]
		frappe.set_user("Guest")
		listing = {"listing_title": "Web Blocked", "description": "A room", "phone": "555-0100"}
		with patch.object(web, "_portal_on", return_value=True):
			answers = [
				web.submit_prayer_request("Web Blocked", submitter_email=sender),
				web.submit_listing(listing, submitter_email=sender),
				web.submit_listing({**listing, "email": sender}),
				web.submit_churches([{"church_name": "Web Blocked"}], submitter_email=sender),
				submit_application(trip.name, "Web Blocked", sender),
			]
		self.assertEqual(answers, [{"received": 0}] * 5)
		frappe.set_user("Administrator")
		now = [frappe.db.count(doctype) for doctype in (PRAYER, LISTING, SUBMISSION, APPLICATION)]
		self.assertEqual(now, counts)
		self.assertEqual(frappe.db.get_value(blocked.doctype, blocked.name, "refused"), 5)

	def test_the_sender_and_the_review_notes_are_for_admins(self):
		listing = self.submit_listing("Web Private Sender", email="not an address")
		self.assertIn("not an address", listing.review_notes)
		self.assertFalse(listing.notes)
		listing.update({"status": "Active", "address_line": "1 Elm Street"}).save()
		listing.update({"review_notes": "Called the sender", "city": "Leeds"}).save(ignore_version=False)
		history = frappe.db.get_value(
			"Version", {"docname": listing.name, "data": ["like", "%Leeds%"]}, "data"
		)
		self.assertNotIn("Called the sender", history)
		missionary, _ = make_missionary("web-reader")
		readers = {
			missionary: False,
			make_user("web-church@example.com", "Missions Church User"): False,
			make_user("web-agency@example.com", "Agency User"): False,
			make_user("web-admin@example.com", "Organization Admin"): True,
		}
		private = ("submitter_name", "submitter_email", "review_notes")
		for user, is_admin in readers.items():
			frappe.set_user(user)
			record = portal.get_record(LISTING, listing.name)
			shown = {field["fieldname"] for section in record["sections"] for field in section["fields"]}
			self.assertIn("phone", shown, user)
			self.assertEqual(shown.issuperset(private), is_admin, user)
			self.assertEqual(not shown.isdisjoint(private), is_admin, user)
			row = frappe.get_list(LISTING, filters={"name": listing.name}, fields=["name", *private])[0]
			self.assertEqual(any(row.get(field) for field in private), is_admin, user)

	def test_members_see_how_to_reach_a_listing_and_visitors_do_not(self):
		listing = make(
			{
				"doctype": LISTING,
				"listing_title": "Web Reach",
				"listing_type": "Housing",
				"status": "Active",
				"phone": "555-0100",
			}
		).name
		missionary, _ = make_missionary("web-reach")
		readers = {
			missionary: True,
			make_user("web-reach-church@example.com", "Missions Church User"): True,
			make_user("web-reach-agency@example.com", "Agency User"): True,
			"Guest": False,
		}
		for user, can_see in readers.items():
			frappe.set_user(user)
			market = web.get_marketplace()
			contact = next(row["contact"] for row in market["listings"] if row["name"] == listing)
			self.assertEqual((market["can_see_contacts"], bool(contact)), (can_see, can_see), user)
