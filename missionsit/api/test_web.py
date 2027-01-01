# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what visitors send in through the web app: the country they give, who reads who sent a
Marketplace listing, who approves a church, and what a blocked sender posts."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import portal, portal_forms, web
from missionsit.mit_deputation.test_deputation_log import make_missionary
from missionsit.test_tentmaker_scope import make_user
from missionsit.www import apply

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
			self.assertEqual((listing.review_notes, listing.notes), (note, None))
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
			make_user("web-church@example.com", "Church User"): False,
			make_user("web-agency@example.com", "Agency User"): False,
			make_user("web-admin@example.com", "Organization Admin"): True,
		}
		private = ("submitter_name", "submitter_email", "review_notes")
		for user, is_admin in readers.items():
			frappe.set_user(user)
			form = portal_forms.get_form(LISTING, listing.name)
			shown = {field["fieldname"] for field in form["fields"]}
			self.assertEqual(shown.isdisjoint(private), form["doc"].keys().isdisjoint(private), user)
			self.assertIn("phone", shown, user)
			self.assertEqual(shown.issuperset(private), is_admin, user)
			self.assertEqual(not shown.isdisjoint(private), is_admin, user)
			row = frappe.get_list(LISTING, filters={"name": listing.name}, fields=["name", *private])[0]
			self.assertEqual(any(row.get(field) for field in private), is_admin, user)

	def test_only_an_admin_approves_a_church(self):
		values = {"doctype": SUBMISSION, "status": "Approved", "country": "United States"}
		self.assertFalse(frappe.has_permission(SUBMISSION, "create", user="Guest"))
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "web-missionary@example.com",
				"first_name": "Web",
				"send_welcome_email": 0,
				"roles": [{"role": "Missionary"}],
			}
		).insert(ignore_permissions=True)
		frappe.set_user(user.name)
		sent = frappe.get_doc({**values, "church_name": "Web Sent Church"}).insert()
		self.assertEqual((sent.status, sent.church), ("Pending Review", None))
		sent.status = "Approved"
		self.assertRaises(frappe.PermissionError, sent.save, ignore_permissions=True)
		self.assertFalse(frappe.db.exists("Mit Directory Church", {"church_name": "Web Sent Church"}))
		frappe.set_user("Administrator")
		added = frappe.get_doc({**values, "church_name": "Web Admin Church"}).insert()
		added.reload()
		self.assertTrue(added.church)

	def test_a_missionary_who_gives_no_name_stays_unnamed_on_the_wall(self):
		user, missionary = make_missionary("web-unnamed")
		frappe.set_user(user)
		with patch.object(web, "_portal_on", return_value=True):
			web.submit_prayer_request("Web Unnamed Prayer")
		own = frappe.get_doc({"doctype": "Mit Prayer Request", "request_title": "Web Desk Prayer"}).insert()
		frappe.set_user("Administrator")
		self.assertEqual(own.missionary, missionary)
		sent = frappe.get_doc("Mit Prayer Request", {"request_title": "Web Unnamed Prayer"})
		self.assertEqual((sent.missionary or None, sent.show_name), (None, 0))

	def test_the_forms_drop_what_a_blocked_sender_sends(self):
		sender = frappe.get_doc(
			{"doctype": "Mit Web App Blocked Sender", "sender": "@blocked.example.com"}
		).insert()
		address = "spam@blocked.example.com"
		trip = frappe.get_doc({"doctype": "Mit Trips", "trip_name": "Web Blocked Trip"}).insert()
		frappe.set_user("Guest")
		with patch.object(web, "_portal_on", return_value=True):
			web.submit_prayer_request("Web Blocked Prayer", submitter_email=address)
			web.submit_listing(
				{"listing_title": "Web Blocked Room", "description": "A room", "email": address}
			)
		web.submit_churches([{"church_name": "Web Blocked Church"}], submitter_email=address)
		with patch.object(apply, "takes_applications", return_value=True):
			apply.submit_application(trip.name, "Web Blocked Applicant", address)
		frappe.set_user("Administrator")
		for doctype, field, value in (
			("Mit Prayer Request", "request_title", "Web Blocked Prayer"),
			("Mit Marketplace Listing", "listing_title", "Web Blocked Room"),
			(SUBMISSION, "church_name", "Web Blocked Church"),
			("Mit Trips Application", "trip", trip.name),
		):
			self.assertFalse(frappe.db.exists(doctype, {field: value}), doctype)
		sender.reload()
		self.assertEqual(sender.refused, 4)
