# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the patches that bring an older site up to date: what a corrected gift left behind is put
right, and the review notes of a Marketplace listing leave its notes."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.test_stewardship_records import make_account, make_supporter
from missionsit.patches import (
	name_staff_and_trip_leaders,
	separate_listing_review_notes,
	work_out_totals_again,
)
from missionsit.test_module_homes import use_currency

DONATION = "Mit Stewardship Donation"
THANKS = "Mit Correspondence Gift Thank You"
LISTING = "Mit Marketplace Listing"


class TestUpgradePatches(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		_, self.missionary = make_missionary("upgrade")

	def tearDown(self):
		frappe.db.rollback()

	def make_trip(self) -> str:
		return make({"doctype": "Mit Trips", "trip_name": "Upgrade Trip", "missionary": self.missionary}).name

	def make_gift(self, **values):
		return make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(self.missionary, "Upgrade Giver"),
				"missionary": self.missionary,
				"amount": 100,
				"currency": "USD",
				"donation_date": today(),
				**values,
			}
		)

	def test_review_notes_of_a_listing_from_the_web_leave_its_notes(self):
		listings = {
			from_web: make(
				{
					"doctype": LISTING,
					"listing_title": f"Upgrade Listing {from_web}",
					"listing_type": "Housing",
					"notes": "Email given: someone@",
					"from_web": from_web,
				}
			).name
			for from_web in (1, 0)
		}
		sent = frappe.get_doc(LISTING, listings[1])
		sent.update({"notes": "Email given: someone@example", "city": "Leeds"}).save(ignore_version=False)
		permission = {"parent": LISTING, "parenttype": "DocType", "parentfield": "permissions"}
		make({"doctype": "Custom DocPerm", **permission, "role": "Organization Admin", "permlevel": 0})
		self.addCleanup(frappe.clear_cache, doctype=LISTING)
		for _run in range(2):
			separate_listing_review_notes.execute()
		self.assertEqual(
			frappe.db.get_value(LISTING, listings[1], ["notes", "review_notes"]),
			(None, "Email given: someone@example"),
		)
		history = frappe.db.get_value("Version", {"ref_doctype": LISTING, "docname": listings[1]}, "data")
		self.assertIn("Leeds", history)
		self.assertNotIn("Email given", history)
		self.assertEqual(frappe.db.get_value(LISTING, listings[0], "notes"), "Email given: someone@")
		self.assertEqual(
			set(frappe.get_all("Custom DocPerm", {"parent": LISTING, "permlevel": 1}, pluck="role")),
			{"System Manager", "Organization Admin", "Marketplace Manager"},
		)

	def test_a_trip_leader_leads_the_trips_they_added(self):
		user = make(
			{
				"doctype": "User",
				"email": "upgrade-leader@example.com",
				"first_name": "Upgrade",
				"send_welcome_email": 0,
				"roles": [{"role": "Trip Leader"}],
			}
		).name
		theirs, other = self.make_trip(), make({"doctype": "Mit Trips", "trip_name": "Upgrade Other"}).name
		frappe.db.set_value("Mit Trips", theirs, "owner", user)
		for _run in range(2):
			name_staff_and_trip_leaders.execute()
		rows = frappe.get_all("Mit Trips Leader", {"parent": ["in", [theirs, other]]}, ["parent", "user"])
		self.assertEqual([(row.parent, row.user) for row in rows], [(theirs, user)])

	def test_old_totals_are_worked_out_again(self):
		account = make_account(self.missionary, "Upgrade Bank", 500)
		campaign = make({"doctype": "Mit Web App Campaign", "campaign_name": "Upgrade Campaign"}).name
		goer = make({"doctype": "Mit Trips Participant", "trip": self.make_trip(), "full_name": "Goer"}).name
		gift = self.make_gift(campaign=campaign, trip_participant=goer, deposited_to=account)
		totals = (
			("Mit Stewardship Account", account, "current_balance"),
			("Mit Web App Campaign", campaign, "amount_raised"),
			("Mit Trips Participant", goer, "amount_raised"),
			(THANKS, frappe.db.get_value(THANKS, {"donation": gift.name}), "amount"),
		)
		right = [frappe.db.get_value(*total) for total in totals]
		self.assertEqual(right, [600, 100, 100, 100])
		modified = frappe.db.get_value(*totals[1][:2], "modified")
		for total in totals:
			frappe.db.set_value(*total, 7, update_modified=False)
		work_out_totals_again.execute()
		self.assertEqual([frappe.db.get_value(*total) for total in totals], right)
		self.assertEqual(frappe.db.get_value(*totals[1][:2], "modified"), modified)

	def test_a_waiting_thank_you_takes_the_currency_and_missionary_of_its_gift(self):
		gift = self.make_gift()
		thanks = frappe.db.get_value(THANKS, {"donation": gift.name})
		frappe.db.set_value(THANKS, thanks, {"currency": "EUR", "missionary": None})
		work_out_totals_again.execute()
		self.assertEqual(
			frappe.db.get_value(THANKS, thanks, ["currency", "missionary"]), ("USD", self.missionary)
		)
