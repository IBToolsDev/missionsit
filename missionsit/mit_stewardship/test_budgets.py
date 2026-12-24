# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for budgets, financial periods and default funds: the Budget on the home counts each line in its own
period, fund and currency, a posted ledger line knows its period, and a new gift starts with the default
fund."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import getdate

from missionsit import module_home as mh
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import get_starting_fund
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.mit_stewardship.test_stewardship_records import make_supporter
from missionsit.patches import give_ledger_lines_their_period
from missionsit.test_module_homes import use_currency

P = "Mit Stewardship "
BUDGET, EXPENSE, FUND, PERIOD, LEDGER = (
	P + name for name in ("Budget", "Expense", "Fund", "Financial Period", "General Ledger")
)
DONATION, PLEDGE, RECURRING = P + "Donation", P + "Pledge", P + "Recurring Donation"


class TestBudgets(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		frappe.db.set_value(PERIOD, {"is_closed": 0}, "is_closed", 1)
		self.user, self.missionary = make_missionary("budgets")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def add(self, doctype: str, **values):
		return make({"doctype": doctype, "missionary": self.missionary, **values})

	def period(self, name: str, start: str, end: str) -> str:
		return make({"doctype": PERIOD, "period_name": name, "start_date": start, "end_date": end}).name

	def fund(self, name: str, **values) -> str:
		return self.add(FUND, fund_name=name, **values).name

	def expense(self, amount: float, date: str, **values):
		return self.add(EXPENSE, amount=amount, expense_date=date, **{"category": "Office", **values})

	def budget_section(self) -> dict:
		frappe.set_user(self.user)
		section = next(s for s in stewardship.get_home()["sections"] if s["key"] == "budget")
		frappe.set_user("Administrator")
		return section

	def test_the_budget_counts_each_line_in_its_period_and_fund(self):
		self.enterContext(patch.object(mh, "today", return_value=getdate("2031-05-20")))
		year = self.period("Budget year", "2031-01-01", "2031-12-31")
		month = self.period("Budget month", "2031-05-01", "2031-05-31")
		general, field = self.fund("Budget general"), self.fund("Budget field")
		values = {"category": "Office", "currency": "USD", "period": year}
		all_funds = self.add(BUDGET, amount=300, **values).name
		self.assertEqual(self.budget_section()["title"], "Budget: Budget year")
		of_general = self.add(BUDGET, amount=100, fund=general, **values).name
		of_field = self.add(BUDGET, amount=200, fund=field, **values).name
		of_month = self.add(BUDGET, amount=50, **{**values, "period": month}).name
		self.expense(90, "2031-05-10", fund=field)
		self.expense(30, "2031-02-10")
		self.expense(5000, "2031-05-10", currency="KES")
		self.expense(7, "2030-12-31")

		section = self.budget_section()
		self.assertEqual(section["title"], "Budget")
		self.assertEqual(
			{row["name"]: row["value"] for row in section["rows"]},
			{all_funds: 120, of_general: 0, of_field: 90, of_month: 90},
		)
		meta = {row["name"]: row["meta"] for row in section["rows"]}
		self.assertIn("Budget field", meta[of_field])
		self.assertIn("Budget month", meta[of_month])
		self.assertIn(mh.left_out_text(1), meta[all_funds])
		self.assertNotIn(mh.left_out_text(1), meta[of_field])

	def test_an_expense_takes_every_category_that_a_budget_has(self):
		budget, expense = (
			frappe.get_meta(doctype).get_field("category").options.split("\n")
			for doctype in (BUDGET, EXPENSE)
		)
		self.assertEqual(budget, expense)

	def test_a_posted_line_is_in_the_shortest_period_of_its_date(self):
		def period_of(doc) -> str | None:
			return frappe.db.get_value(LEDGER, {"source_name": doc.name}, "period")

		year = self.period("Ledger year", "2031-01-01", "2031-12-31")
		expense = self.expense(10, "2031-05-10")
		by_hand = self.add(LEDGER, entry_type="Income", amount=1, entry_date="2031-05-10", source_name="")
		self.assertEqual(period_of(expense), year)
		month = frappe.get_doc(PERIOD, self.period("Ledger month", "2031-05-01", "2031-05-31"))
		self.assertEqual((period_of(expense), by_hand.reload().period), (month.name, None))
		month.start_date = "2031-05-15"
		month.save()
		self.assertEqual(period_of(expense), year)
		expense.expense_date = "2031-05-16"
		expense.save()
		self.assertEqual(period_of(expense), month.name)
		month.delete()
		self.assertEqual(period_of(expense), year)

		frappe.db.set_value(LEDGER, {"source_name": expense.name}, "period", None)
		give_ledger_lines_their_period.execute()
		self.assertEqual((period_of(expense), by_hand.reload().period), (year, None))

	def test_a_period_ends_after_it_starts(self):
		self.assertRaises(frappe.ValidationError, self.period, "Backwards", "2031-05-31", "2031-05-01")

	def test_a_shared_default_fund_leaves_a_missionarys_own(self):
		_, other = make_missionary("budgets-other")
		mine = self.fund("Mine", is_default=1)
		theirs = self.fund("Theirs", is_default=1, missionary=other)
		first = self.fund("Shared one", is_default=1, missionary=None)
		self.fund("Shared two", is_default=1, missionary=None)
		self.assertEqual(
			[frappe.db.get_value(FUND, name, "is_default") for name in (mine, theirs, first)], [1, 1, 0]
		)
		self.fund("Mine too", is_default=1)
		self.assertEqual([frappe.db.get_value(FUND, name, "is_default") for name in (mine, theirs)], [0, 1])

	def test_a_new_gift_starts_with_the_default_fund(self):
		shared = self.fund("Start shared", is_default=1, missionary=None)
		supporter = make_supporter(self.missionary, "Fund Giver")
		dates = {DONATION: "donation_date", PLEDGE: "start_date", RECURRING: "start_date"}

		def new(doctype: str, **values):
			day = {dates[doctype]: getdate("2031-05-10")}
			values = {"supporter": supporter, "amount": 10, "frequency": "Monthly", **day, **values}
			return make({"doctype": doctype, "missionary": self.missionary, **values})

		for doctype in dates:
			self.assertEqual(new(doctype).fund, shared, doctype)
		own = self.fund("Start own", is_default=1, status="Inactive")
		self.assertEqual(new(DONATION).fund, shared)
		frappe.db.set_value(FUND, own, "status", "Active")
		other = self.fund("Start other")
		for doctype in dates:
			self.assertEqual((new(doctype).fund, new(doctype, fund=other).fund), (own, other), doctype)
		pledge = new(PLEDGE, fund=other)
		gift = new(DONATION, pledge=pledge.name)
		self.assertEqual(gift.fund, other)
		gift.fund = None
		gift.save()
		self.assertIsNone(gift.fund)
		_, stranger = make_missionary("budgets-stranger")
		self.assertEqual(new(DONATION, pledge=pledge.name, missionary=stranger).fund, shared)

		frappe.set_user(self.user)
		self.assertEqual(get_starting_fund(self.missionary), own)
		self.assertEqual(get_starting_fund(self.missionary, pledge=pledge.name), other)
		frappe.set_user("Administrator")
		self.fund("Start stranger", is_default=1, missionary=stranger)
		frappe.set_user(self.user)
		self.assertEqual(get_starting_fund(stranger), shared)
