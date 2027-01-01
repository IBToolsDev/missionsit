# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the stored money totals: after each step in the life of a gift or an expense, and after a form
that was opened earlier is saved, each total is what its records add up to."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.test_stewardship_records import make_account, make_supporter
from missionsit.test_module_homes import use_currency

DONATION = "Mit Stewardship Donation"
EXPENSE = "Mit Stewardship Expense"
ACCOUNT = "Mit Stewardship Account"
CAMPAIGN = "Mit Web App Campaign"
MATCH = "Mit Web App Campaign Match"
FUNDRAISER = "Mit Web App Fundraiser"
RECONCILIATION = "Mit Stewardship Reconciliation"
TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
OPENING = 500


class TestTotals(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		_, self.missionary = make_missionary("totals")
		self.supporter = make_supporter(self.missionary, "Totals Giver")
		self.accounts = [make_account(self.missionary, f"Totals {n}", OPENING) for n in "AB"]
		self.campaigns = [
			make(
				{
					"doctype": CAMPAIGN,
					"campaign_name": f"Totals Campaign {n}",
					"missionary": self.missionary,
					"campaign_type": "Matching",
				}
			).name
			for n in "AB"
		]
		self.matches = [
			make({"doctype": MATCH, "campaign": campaign, "matcher_name": "A friend", "cap": 80}).name
			for campaign in self.campaigns
		]
		self.trips = [
			make(
				{
					"doctype": TRIP,
					"trip_name": f"Totals Trip {n}",
					"missionary": self.missionary,
					"currency": "USD",
				}
			).name
			for n in "AB"
		]
		self.goers = [
			make({"doctype": PARTICIPANT, "trip": trip, "full_name": "Totals Goer"}).name
			for trip in self.trips
		]

	def tearDown(self):
		frappe.db.rollback()

	def gift(self, amount: float, side: int = 0, **values):
		return make(
			{
				"doctype": DONATION,
				"supporter": self.supporter,
				"missionary": self.missionary,
				"amount": amount,
				"currency": "USD",
				"donation_date": today(),
				**self.targets(side),
				**values,
			}
		)

	def targets(self, side: int) -> dict:
		return {
			"campaign": self.campaigns[side],
			"trip_participant": self.goers[side],
			"deposited_to": self.accounts[side],
		}

	def expense(self, amount: float, side: int = 0, **values):
		return make(
			{
				"doctype": EXPENSE,
				"missionary": self.missionary,
				"expense_date": today(),
				"category": "Travel",
				"amount": amount,
				"currency": "USD",
				"trip": self.trips[side],
				"paid_from": self.accounts[side],
				**values,
			}
		)

	def check(self, gifts: tuple, expenses: tuple = (0, 0)) -> None:
		"""Each total, on both sides, against what the gifts and expenses there add up to in USD."""
		for side, (given, spent) in enumerate(zip(gifts, expenses, strict=True)):
			with self.subTest(side="AB"[side]):
				self.assertEqual(
					(
						frappe.db.get_value(CAMPAIGN, self.campaigns[side], "amount_raised"),
						frappe.db.get_value(MATCH, self.matches[side], ["matched_so_far", "status"]),
						frappe.db.get_value(PARTICIPANT, self.goers[side], "amount_raised"),
						frappe.db.get_value(TRIP, self.trips[side], "spent"),
						frappe.db.get_value(ACCOUNT, self.accounts[side], "current_balance"),
					),
					(
						given,
						(min(given, 80), "Met" if given >= 80 else "Matching" if given else "Promised"),
						given,
						spent,
						OPENING + given - spent,
					),
				)

	def test_totals_follow_a_gift_that_is_changed_moved_and_deleted(self):
		gift, other = self.gift(100), self.gift(20)
		self.check((120, 0))
		gift.amount = 30
		gift.save()
		self.check((50, 0))
		gift.update(self.targets(1))
		gift.save()
		self.check((20, 30))
		gift.update(self.targets(0))
		gift.save()
		self.check((50, 0))
		gift.delete()
		self.check((20, 0))
		other.update({"campaign": None, "trip_participant": None, "deposited_to": None})
		other.save()
		self.check((0, 0))

	def test_totals_follow_an_expense_that_is_changed_moved_and_deleted(self):
		expense = self.expense(40)
		self.check((0, 0), (40, 0))
		expense.amount = 25
		expense.save()
		self.check((0, 0), (25, 0))
		expense.update({"trip": self.trips[1], "paid_from": self.accounts[1]})
		expense.save()
		self.check((0, 0), (0, 25))
		expense.delete()
		self.check((0, 0))

	def test_a_form_opened_earlier_does_not_write_its_old_totals_back(self):
		forms = [
			frappe.get_doc(doctype, names[0])
			for doctype, names in (
				(ACCOUNT, self.accounts),
				(CAMPAIGN, self.campaigns),
				(MATCH, self.matches),
				(TRIP, self.trips),
				(PARTICIPANT, self.goers),
			)
		]
		self.gift(100)
		self.expense(40)
		for form in forms:
			form.save()
			self.check((100, 0), (40, 0))

	def test_a_new_account_shows_its_opening_balance_and_keeps_it(self):
		account = make(
			{
				"doctype": ACCOUNT,
				"account_name": "Totals New",
				"missionary": self.missionary,
				"opening_balance": 500,
			}
		)
		self.assertEqual(account.current_balance, 500)
		account.notes = "Saved again"
		account.save()
		self.assertEqual(frappe.db.get_value(ACCOUNT, account.name, "current_balance"), 500)

	def test_a_duplicate_starts_with_no_money(self):
		self.gift(100)
		self.expense(40)
		campaign = frappe.copy_doc(frappe.get_doc(CAMPAIGN, self.campaigns[0]))
		campaign.campaign_name = "Totals Campaign Copy"
		participant = frappe.copy_doc(frappe.get_doc(PARTICIPANT, self.goers[0]))
		for copy in (campaign.insert(), participant.insert()):
			self.assertEqual(frappe.db.get_value(copy.doctype, copy.name, "amount_raised"), 0)

	def test_merged_campaigns_and_trips_add_up_together(self):
		for side, amount in enumerate((100, 50)):
			self.gift(amount, side)
			self.expense(amount / 10, side)
		frappe.rename_doc(CAMPAIGN, self.campaigns[1], self.campaigns[0], merge=True)
		frappe.rename_doc(TRIP, self.trips[1], self.trips[0], merge=True)
		self.assertEqual(frappe.db.get_value(CAMPAIGN, self.campaigns[0], "amount_raised"), 150)
		self.assertEqual(frappe.db.get_value(TRIP, self.trips[0], "spent"), 15)

	def test_new_records_start_in_the_sites_currency(self):
		"""In a form, a field's own default wins over the site's currency, and the gifts to a new account
		would then be in another currency."""
		fixed = frappe.get_all(
			"DocField",
			filters={
				"parent": ["like", "Mit %"],
				"fieldtype": "Link",
				"options": "Currency",
				"default": ["is", "set"],
			},
			pluck="parent",
		)
		self.assertFalse(fixed)

	def test_other_currencies_are_left_out_and_said_so(self):
		self.gift(100)
		self.gift(5000, currency="KES")
		self.expense(40)
		self.expense(3000, currency="KES")
		self.check((100, 0), (40, 0))
		left_out = {}
		for doctype, names in (
			(ACCOUNT, self.accounts),
			(CAMPAIGN, self.campaigns),
			(MATCH, self.matches),
			(TRIP, self.trips),
			(PARTICIPANT, self.goers),
		):
			doc = frappe.get_doc(doctype, names[0])
			doc.run_method("onload")
			left_out[doctype] = doc.get_onload("left_out")
		self.assertIn("2 amounts", left_out.pop(ACCOUNT))
		self.assertEqual(set(left_out.values()), {"1 amount in another currency is not counted."})

	def test_a_trip_in_another_currency_counts_its_own(self):
		self.gift(100)
		self.gift(5000, currency="KES")
		trip = frappe.get_doc(TRIP, self.trips[0])
		trip.currency = "KES"
		trip.save()
		self.assertEqual(frappe.db.get_value(PARTICIPANT, self.goers[0], "amount_raised"), 5000)

	def test_a_fundraiser_counts_its_own_currency(self):
		campaign = make(
			{
				"doctype": CAMPAIGN,
				"campaign_name": "Totals Runners",
				"missionary": self.missionary,
				"campaign_type": "Peer-to-Peer",
			}
		).name
		runner = make({"doctype": FUNDRAISER, "campaign": campaign, "fundraiser_name": "The runners"})
		self.assertEqual(runner.currency, "USD")
		open_form = frappe.get_doc(FUNDRAISER, runner.name)
		for values in ({"amount": 100}, {"amount": 5000, "currency": "KES"}):
			make(
				{
					"doctype": DONATION,
					"supporter": self.supporter,
					"missionary": self.missionary,
					"donation_date": today(),
					"fundraiser": runner.name,
					**values,
				}
			)
		raised = ["amount_raised", "gift_count"]
		self.assertEqual(frappe.db.get_value(FUNDRAISER, runner.name, raised), (100, 2))
		open_form.save()
		self.assertEqual(frappe.db.get_value(FUNDRAISER, runner.name, raised), (100, 2))
		open_form.run_method("onload")
		self.assertEqual(open_form.get_onload("left_out"), "1 amount in another currency is not counted.")

	def test_a_reconciliation_counts_the_currency_of_its_account(self):
		check = make(
			{
				"doctype": RECONCILIATION,
				"account": self.accounts[0],
				"missionary": self.missionary,
				"statement_date": today(),
				"statement_balance": OPENING + 100,
			}
		).name
		fields = ["balance_here", "status", "currency"]
		self.gift(100)
		self.gift(5000, currency="KES")
		self.assertEqual(
			frappe.db.get_value(RECONCILIATION, check, fields), (OPENING + 100, "Matched", "USD")
		)
		account = frappe.get_doc(ACCOUNT, self.accounts[0])
		account.currency = "KES"
		account.save()
		self.assertEqual(
			frappe.db.get_value(RECONCILIATION, check, fields), (OPENING + 5000, "Does Not Match", "KES")
		)
