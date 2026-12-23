# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the patches that bring an older site up to date: what a corrected gift left behind is put
right."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.test_stewardship_records import make_account, make_supporter
from missionsit.patches import work_out_totals_again
from missionsit.test_module_homes import use_currency

DONATION = "Mit Stewardship Donation"
THANKS = "Mit Correspondence Gift Thank You"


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
