# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for money in more than one currency: an account takes amounts in its own currency only, statements,
claims and totals count one currency and say how many amounts they leave out, and each amount shows in the
currency that it was entered in."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, fmt_money, today

from missionsit import module_home as mh
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.mit_stewardship.test_stewardship_records import make_organization, make_supporter
from missionsit.patches import count_one_currency_in_statements
from missionsit.test_module_homes import use_currency

P = "Mit Stewardship "
DONATION, EXPENSE, PLEDGE, ACCOUNT = P + "Donation", P + "Expense", P + "Pledge", P + "Account"
CLAIM, LEDGER = P + "Reimbursement", P + "General Ledger"


class TestCurrencies(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		self.user, self.missionary = make_missionary("currencies")
		self.supporter = make_supporter(self.missionary, "Currency Giver")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def add(self, doctype: str, **values):
		return make({"doctype": doctype, "missionary": self.missionary, **values})

	def account(self, currency: str) -> str:
		return self.add(ACCOUNT, account_name=f"Account in {currency}", currency=currency).name

	def gift(self, amount: float, currency: str, **values):
		return self.add(
			DONATION,
			supporter=self.supporter,
			amount=amount,
			currency=currency,
			**{"donation_date": today(), **values},
		)

	def expense(self, amount: float, currency: str, **values):
		return self.add(EXPENSE, amount=amount, currency=currency, expense_date=today(), **values)

	def test_an_account_takes_only_its_own_currency(self):
		dollars, shillings = self.account("USD"), self.account("KES")
		expense = self.expense(20, "KES").name
		refused = {
			"received": [
				(DONATION, {"supporter": self.supporter, "deposited_to": dollars}),
				(LEDGER, {"entry_type": "Income", "stewardship_account": dollars}),
			],
			"paid": [
				(EXPENSE, {"paid_from": dollars}),
				(LEDGER, {"entry_type": "Expense", "stewardship_account": dollars}),
			],
			"two currencies": [
				(P + "Fund Transfer", {"reason": "x", "from_account": shillings, "to_account": dollars})
			],
			"Leave Paid Into empty": [
				(CLAIM, {"claim_title": "x", "expenses": [{"expense": expense}], "deposited_to": dollars})
			],
		}
		for text, records in refused.items():
			for doctype, values in records:
				with self.subTest(doctype=doctype, text=text):
					with self.assertRaisesRegex(frappe.ValidationError, text):
						self.add(doctype, amount=5000, currency="KES", **values)
		gift = self.gift(5000, "KES", deposited_to=shillings)
		self.assertEqual(frappe.db.get_value(ACCOUNT, shillings, "current_balance"), 5000)
		gift.currency = None
		self.assertRaises(frappe.ValidationError, gift.save)

	def test_a_gift_that_was_in_another_currency_before_the_rule_still_saves(self):
		gift = self.gift(5000, "KES")
		gift.db_set("deposited_to", self.account("USD"))
		gift.reload()
		gift.update({"amount": 5500, "notes": "Corrected"})
		gift.save()
		gift.currency = "EUR"
		self.assertRaises(frappe.ValidationError, gift.save)

	def test_statements_and_claims_count_their_own_currency(self):
		self.gift(100, "USD")
		self.gift(5000, "KES")
		period = {"from_date": add_days(today(), -1), "to_date": today()}
		giving = self.add(P + "Giving Statement", supporter=self.supporter, currency="USD", **period)
		self.assertEqual([row.amount for row in giving.gifts], [100])
		self.assertEqual((giving.total, giving.gifts_left_out), (100, 1))
		giving.currency = "KES"
		giving.save()
		self.assertEqual([row.amount for row in giving.gifts], [5000])

		agency = self.add(
			P + "Agency Statement",
			organization=make_organization(),
			support_received=100,
			currency="USD",
			**period,
		)
		self.assertEqual((agency.recorded_gifts, agency.difference, agency.gifts_left_out), (100, 0, 1))

		expenses = [{"expense": self.expense(*amount).name} for amount in ((120, "USD"), (8000, "KES"))]
		claim = self.add(CLAIM, claim_title="Two currencies", currency="USD", expenses=expenses)
		self.assertEqual((claim.total, claim.expenses_left_out), (120, 1))

		text = frappe.utils.strip_html(frappe.get_print(CLAIM, claim.name))
		for amount, currency in ((120, "USD"), (8000, "KES")):
			self.assertIn(fmt_money(amount, currency=currency), text)
		self.assertIn("Expenses in Other Currencies", text)
		claim.status = "Paid"
		claim.save()
		statuses = [frappe.db.get_value(EXPENSE, row.expense, "status") for row in claim.expenses]
		self.assertEqual((claim.amount_paid, statuses), (120, ["Reimbursed", "Recorded"]))

		# As they were saved before: every amount added up.
		for doc, totals in (
			(giving, {"total": 5100, "gifts_left_out": 0}),
			(agency, {"recorded_gifts": 5100, "difference": -5000, "gifts_left_out": 0}),
			(claim, {"total": 8120, "expenses_left_out": 0}),
		):
			doc.db_set(totals)
		frappe.db.set_value(P + "Reimbursement Expense", {"parent": claim.name}, "currency", None)
		count_one_currency_in_statements.execute()
		self.assertEqual((giving.reload().total, giving.gifts_left_out), (5000, 1))
		self.assertEqual((agency.reload().recorded_gifts, agency.difference), (100, 0))
		self.assertEqual((claim.reload().total, claim.expenses_left_out), (120, 1))

	def test_a_claim_takes_the_currency_of_its_expenses_until_it_is_paid(self):
		dollars = self.account("USD")
		values = {"claim_title": "Shillings", "currency": "USD", "status": "Paid"}
		expenses = [{"expense": self.expense(12000, "KES").name}]
		with self.assertRaisesRegex(frappe.ValidationError, "Leave Paid Into empty"):
			self.add(CLAIM, **values, expenses=expenses, deposited_to=dollars)
		claim = self.add(CLAIM, **values, expenses=expenses)
		self.assertEqual((claim.currency, claim.amount_paid), ("KES", 12000))

		# As it was saved before: paid back in dollars, into an account in dollars.
		claim.update({"currency": "USD", "amount_paid": 120, "deposited_to": dollars})
		claim.save()
		claim.db_set({"total": 12000, "expenses_left_out": 0})
		count_one_currency_in_statements.execute()
		claim.reload().notes = "They paid in dollars."
		claim.save()
		self.assertEqual((claim.currency, claim.total, claim.expenses_left_out), ("USD", 0, 1))
		self.assertEqual(frappe.db.get_value(ACCOUNT, dollars, "current_balance"), 120)
		self.assertEqual(frappe.db.get_value(EXPENSE, expenses[0]["expense"], "status"), "Reimbursed")

	def test_a_statement_starts_in_the_currency_of_the_gifts(self):
		for amount in (3000, 2000):
			self.gift(amount, "KES")
		statement = self.add(
			P + "Giving Statement",
			supporter=self.supporter,
			currency="USD",
			from_date=add_days(today(), -1),
			to_date=today(),
		)
		self.assertEqual(
			(statement.currency, statement.total, statement.gifts_left_out, len(statement.gifts)),
			("KES", 5000, 0, 2),
		)

	def test_homes_never_add_two_currencies(self):
		frappe.db.set_value(
			"Mit Directory Missionaries", self.missionary, {"full_support_target": 1000, "currency": "USD"}
		)
		for amount, currency in ((100, "USD"), (50, "USD"), (5000, "KES")):
			self.gift(amount, currency)
			self.add(
				PLEDGE,
				supporter=self.supporter,
				amount=amount,
				currency=currency,
				frequency="Monthly",
				status="Giving",
				start_date=today(),
			)
			self.expense(amount, currency)
			frappe.db.set_value(ACCOUNT, self.account(currency), "current_balance", amount)
		frappe.set_user(self.user)
		home = stewardship.get_home()
		both = mh.amounts_text([(150, "USD"), (5000, "KES")])
		stats = {s["label"]: s["value"] for s in home["stats"]}
		self.assertEqual(
			stats,
			dict.fromkeys(
				(
					"Given this month",
					"Last 12 months",
					"Committed a month",
					"Money on hand",
					"Spent this month",
				),
				both,
			),
		)
		whole = mh.amounts_text([(150, "USD"), (5000, "KES")], precision=0)
		self.assertIn(whole, home["headline"])
		sections = {s["key"]: s for s in home["sections"]}
		self.assertEqual(sum(sections["trend"]["values"]), 150)
		self.assertEqual([bar["value"] for bar in sections["funds"]["rows"]], [150])
		for key in ("trend", "funds"):
			self.assertEqual((sections[key]["currency"], sections[key]["note"]), ("USD", mh.left_out_text(1)))
		accounts = sections["accounts"]
		self.assertEqual(
			[(r["value"], r["currency"]) for r in accounts["rows"]],
			[(5000, "KES"), (100, "USD"), (50, "USD")],
		)
		self.assertIsNone(accounts["total_label"])

		support = overview.get_support()
		self.assertEqual(
			(support["committed"], support["currency"], support["note"]), (150, "USD", mh.left_out_text(1))
		)
		self.assertEqual(overview.card_payload("Donations")["value"], whole)
		for subject, view in (("donations", "month"), ("donations", "fund"), ("pledges", "monthly")):
			trend = overview.get_trend(subject, view)
			self.assertEqual((trend["total"], trend["note"]), (150, mh.left_out_text(1)), (subject, view))

	def test_an_amount_shows_in_its_own_currency(self):
		self.assertEqual(self.gift(5000, "KES").get_formatted("amount"), fmt_money(5000, currency="KES"))
		without = frappe.get_all(
			"DocField",
			{"parent": ["like", P + "%"], "fieldtype": "Currency", "options": ["is", "not set"]},
			["parent", "fieldname"],
		)
		self.assertFalse(without)
