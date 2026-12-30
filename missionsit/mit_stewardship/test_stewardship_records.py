# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Stewardship lists: gifts, expenses, transfers and paid claims post their own ledger lines
and keep each account's balance, a claim marks its expenses, a statement lists a supporter's gifts and
marks their receipts, an agency statement is checked against the gifts, a reconciliation follows the
ledger, the menu has three groups of five lists, and a missionary reaches only their own accounts and books."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.page.stewardship.stewardship import (
	_spent_on_lines,
	get_attention,
	get_home,
)
from missionsit.patches import mark_paid_expenses

P = "Mit Stewardship "
ACCOUNT, LEDGER, DONATION, EXPENSE = P + "Account", P + "General Ledger", P + "Donation", P + "Expense"
RECONCILIATION = P + "Reconciliation"


def make_account(missionary: str, name: str, opening: float = 0) -> str:
	return make(
		{"doctype": ACCOUNT, "account_name": name, "missionary": missionary, "opening_balance": opening}
	).name


def make_supporter(missionary: str, name: str) -> str:
	return make({"doctype": "Mit Contacts Supporter", "full_name": name, "missionary": missionary}).name


def balance(account: str) -> float:
	return frappe.db.get_value(ACCOUNT, account, "current_balance")


def lines(doc) -> list:
	return frappe.get_all(
		LEDGER,
		filters={"source_doctype": doc.doctype, "source_name": doc.name},
		fields=["entry_type", "amount", "stewardship_account"],
		order_by="amount asc",
	)


class TestStewardshipRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_gift_posts_its_line_and_moves_the_balance(self):
		_, missionary = make_missionary("steward-gift")
		account = make_account(missionary, "Gift bank", 100)
		gift = make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Steward Giver"),
				"missionary": missionary,
				"amount": 50,
				"donation_date": today(),
				"deposited_to": account,
			}
		)
		self.assertEqual([(line.entry_type, line.amount) for line in lines(gift)], [("Income", 50)])
		self.assertEqual(balance(account), 150)
		gift.amount = 80
		gift.save()
		self.assertEqual(balance(account), 180)
		entry = frappe.get_last_doc(LEDGER, filters={"source_name": gift.name})
		entry.amount = 1
		self.assertRaises(frappe.ValidationError, entry.save)
		gift.delete()
		self.assertEqual(balance(account), 100)

	def test_transfer_posts_two_lines(self):
		_, missionary = make_missionary("steward-transfer")
		agency, bank = make_account(missionary, "Agency", 500), make_account(missionary, "Bank")
		transfer = make(
			{
				"doctype": P + "Fund Transfer",
				"missionary": missionary,
				"reason": "Money for the month",
				"amount": 200,
				"from_account": agency,
				"to_account": bank,
			}
		)
		self.assertEqual([line.amount for line in lines(transfer)], [-200, 200])
		self.assertEqual((balance(agency), balance(bank)), (300, 200))
		same = frappe.get_doc(
			{
				"doctype": P + "Fund Transfer",
				"missionary": missionary,
				"reason": "Nowhere",
				"amount": 5,
				"from_account": bank,
				"to_account": bank,
			}
		)
		self.assertRaises(frappe.ValidationError, same.insert)

	def test_paid_claim_marks_its_expenses(self):
		_, missionary = make_missionary("steward-claim")
		account = make_account(missionary, "Claim bank")
		expense = make(
			{
				"doctype": EXPENSE,
				"missionary": missionary,
				"expense_date": today(),
				"category": "Travel",
				"amount": 120,
			}
		)
		claim = make(
			{
				"doctype": P + "Reimbursement",
				"missionary": missionary,
				"claim_title": "Travel costs",
				"expenses": [{"expense": expense.name}],
			}
		)
		self.assertEqual(claim.total, 120)
		claim.status, claim.deposited_to = "Paid", account
		claim.save()
		self.assertEqual(frappe.db.get_value(EXPENSE, expense.name, "status"), "Reimbursed")
		self.assertEqual(balance(account), 120)
		again = frappe.get_doc(
			{
				"doctype": P + "Reimbursement",
				"missionary": missionary,
				"claim_title": "Twice",
				"expenses": [{"expense": expense.name}],
			}
		)
		self.assertRaises(frappe.ValidationError, again.insert)
		claim.status = "Sent"
		claim.save()
		self.assertEqual(frappe.db.get_value(EXPENSE, expense.name, "status"), "Recorded")
		self.assertEqual(balance(account), 0)

	def make_claim(self, missionary: str, *expenses: str, **fields):
		rows = [{"expense": name} for name in expenses]
		claim = {"doctype": P + "Reimbursement", "missionary": missionary, "claim_title": "Costs"}
		return make({**claim, "expenses": rows, **fields})

	def make_expense(self, missionary: str, amount: float, **fields) -> str:
		values = {"expense_date": today(), "category": "Travel", "amount": amount, **fields}
		return make({"doctype": EXPENSE, "missionary": missionary, **values}).name

	def test_an_expense_stays_reimbursed_while_a_paid_claim_counts_it(self):
		_, missionary = make_missionary("steward-refused")
		first, second = self.make_expense(missionary, 30), self.make_expense(missionary, 20)
		refused = self.make_claim(missionary, first, status="Refused")
		paid = self.make_claim(missionary, first, second, status="Paid")
		refused.save()
		self.assertEqual(frappe.db.get_value(EXPENSE, first, "status"), "Reimbursed")
		refused.status = "Sent"
		self.assertRaises(frappe.ValidationError, refused.save)
		refused.delete()
		self.assertEqual(frappe.db.get_value(EXPENSE, first, "status"), "Reimbursed")
		paid.expenses = [row for row in paid.expenses if row.expense == first]
		paid.save()
		self.assertEqual(frappe.db.get_value(EXPENSE, second, "status"), "Recorded")
		frappe.db.set_value(EXPENSE, first, "status", "Recorded")
		mark_paid_expenses.execute()
		self.assertEqual(frappe.db.get_value(EXPENSE, first, "status"), "Reimbursed")
		paid.delete()
		self.assertEqual(frappe.db.get_value(EXPENSE, first, "status"), "Recorded")
		with self.assertRaises(frappe.ValidationError):
			self.make_claim(missionary, first, first)

	def test_a_claim_is_in_one_currency(self):
		_, missionary = make_missionary("steward-claim-currency")
		dollars = self.make_expense(missionary, 30, currency="USD")
		shillings = self.make_expense(missionary, 5000, currency="KES")
		claim = self.make_claim(missionary, shillings, currency="USD")
		self.assertEqual((claim.currency, claim.total), ("KES", 5000))
		with self.assertRaises(frappe.ValidationError):
			self.make_claim(missionary, dollars, shillings, currency="USD")

	def test_a_giving_statement_is_in_one_currency(self):
		_, missionary = make_missionary("steward-statement-currency")
		supporter = make_supporter(missionary, "Two Currencies")
		gift = {
			"doctype": DONATION,
			"supporter": supporter,
			"missionary": missionary,
			"donation_date": today(),
		}
		for amount, currency in ((25, "USD"), (10, "USD"), (900, "KES")):
			make({**gift, "amount": amount, "currency": currency})
		for asked, expected in (("USD", ("USD", 35)), ("KES", ("KES", 900)), ("EUR", ("USD", 35))):
			statement = make(
				{
					"doctype": P + "Giving Statement",
					"missionary": missionary,
					"supporter": supporter,
					"from_date": today(),
					"to_date": today(),
					"currency": asked,
				}
			)
			self.assertEqual((statement.currency, statement.total), expected)
		statement.run_method("onload")
		self.assertIn("1 amount ", statement.get_onload("left_out"))

	def test_a_shared_default_fund_leaves_the_missionarys_own(self):
		_, missionary = make_missionary("steward-default")
		fund = {"doctype": P + "Fund", "is_default": 1}
		own = make({**fund, "fund_name": "Steward Own", "missionary": missionary}).name
		shared = make({**fund, "fund_name": "Steward Shared"}).name
		newer = make({**fund, "fund_name": "Steward Newer Shared"}).name
		defaults = [frappe.db.get_value(P + "Fund", name, "is_default") for name in (own, shared, newer)]
		self.assertEqual(defaults, [1, 0, 1])

	def test_zero_is_refused_and_an_old_one_does_not_stop_the_daily_job(self):
		_, missionary = make_missionary("steward-zero")
		supporter = make_supporter(missionary, "Zero Giver")
		values = {"supporter": supporter, "missionary": missionary, "start_date": "2026-01-10"}
		for kind in ("Donation", "Pledge", "Recurring Donation"):
			with self.assertRaises(frappe.ValidationError, msg=kind):
				make({"doctype": P + kind, "donation_date": today(), "amount": 0, **values})
		recurring = make({"doctype": P + "Recurring Donation", "amount": 5, **values, "status": "Active"})
		recurring.db_set("amount", 0)
		frappe.get_doc(recurring.doctype, recurring.name).advance_next_payment()
		recurring.reload()
		self.assertEqual(str(recurring.next_payment_date), "2026-02-10")

	def test_a_copy_starts_without_the_old_status(self):
		_, missionary = make_missionary("steward-copy")
		expense = frappe.get_doc(EXPENSE, self.make_expense(missionary, 30, status="Reimbursed"))
		self.assertEqual(frappe.copy_doc(expense, ignore_no_copy=False).insert().status, "Recorded")
		gift = make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Copy Giver"),
				"missionary": missionary,
				"amount": 5,
				"donation_date": today(),
				"receipt_sent": 1,
				"reference": "Check 12",
			}
		)
		copy = frappe.copy_doc(gift, ignore_no_copy=False)
		self.assertFalse(copy.receipt_sent or copy.reference)

	def test_statement_lists_gifts_and_marks_receipts(self):
		_, missionary = make_missionary("steward-statement")
		supporter = make_supporter(missionary, "Statement Giver")
		gifts = [
			make(
				{
					"doctype": DONATION,
					"supporter": supporter,
					"missionary": missionary,
					"amount": amount,
					"donation_date": add_days(today(), days),
				}
			).name
			for amount, days in ((25, -10), (40, -5), (99, -400))
		]
		statement = make(
			{
				"doctype": P + "Giving Statement",
				"missionary": missionary,
				"supporter": supporter,
				"from_date": add_days(today(), -30),
				"to_date": today(),
			}
		)
		self.assertEqual((len(statement.gifts), statement.total), (2, 65))
		statement.status = "Sent"
		statement.save()
		receipts = [frappe.db.get_value(DONATION, name, "receipt_sent") for name in gifts]
		self.assertEqual(receipts, [1, 1, 0])

	def test_agency_statement_is_checked_against_the_gifts(self):
		_, missionary = make_missionary("steward-agency")
		make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Agency Giver"),
				"missionary": missionary,
				"amount": 300,
				"donation_date": today(),
			}
		)
		statement = make(
			{
				"doctype": P + "Agency Statement",
				"missionary": missionary,
				"organization": make_organization(),
				"from_date": add_days(today(), -1),
				"to_date": today(),
				"support_received": 500,
				"admin_fee": 50,
				"salary_paid": 250,
			}
		)
		self.assertEqual(
			(statement.net_to_ministry, statement.recorded_gifts, statement.difference), (200, 300, 200)
		)
		late = make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Late Giver"),
				"missionary": missionary,
				"amount": 200,
				"donation_date": today(),
			}
		)
		self.assertEqual(self.get_compared(statement), (500, 0))
		late.donation_date = add_days(today(), -30)
		late.save()
		self.assertEqual(self.get_compared(statement), (300, 200))
		late.donation_date = today()
		late.save()
		late.delete()
		self.assertEqual(self.get_compared(statement), (300, 200))

	def get_compared(self, statement) -> tuple:
		return frappe.db.get_value(statement.doctype, statement.name, ["recorded_gifts", "difference"])

	def make_check(self, missionary: str, account: str, balance: float, days: int = 0, **fields):
		return make(
			{
				"doctype": RECONCILIATION,
				"missionary": missionary,
				"account": account,
				"statement_date": add_days(today(), days),
				"statement_balance": balance,
				**fields,
			}
		)

	def check_values(self, check) -> tuple:
		return frappe.db.get_value(RECONCILIATION, check.name, ["balance_here", "difference", "status"])

	def test_reconciliation_follows_the_ledger(self):
		_, missionary = make_missionary("steward-check")
		account = make_account(missionary, "Checked bank", 100)
		check = self.make_check(missionary, account, 70, -5)
		self.assertEqual(self.check_values(check), (100, -30, "Does Not Match"))

		def spend(amount: float, days: int):
			return make(
				{
					"doctype": EXPENSE,
					"missionary": missionary,
					"expense_date": add_days(today(), days),
					"category": "Office",
					"amount": amount,
					"paid_from": account,
				}
			)

		spend(15, -1)
		self.assertEqual(self.check_values(check), (100, -30, "Does Not Match"))
		missed = spend(30, -5)
		self.assertEqual(self.check_values(check), (70, 0, "Matched"))
		missed.expense_date = today()
		missed.save()
		self.assertEqual(self.check_values(check), (100, -30, "Does Not Match"))
		missed.delete()
		opened = frappe.get_doc(ACCOUNT, account)
		opened.opening_balance = 70
		opened.save()
		self.assertEqual(self.check_values(check), (70, 0, "Matched"))

	def test_reconciliation_can_be_explained_and_not_before_the_account_opens(self):
		_, missionary = make_missionary("steward-explain")
		account = make_account(missionary, "Explained bank", 100)
		frappe.db.set_value(ACCOUNT, account, "opening_date", add_days(today(), -30))
		check = self.make_check(missionary, account, 120, explanation="A check not cashed yet")
		self.assertEqual(self.check_values(check), (100, 20, "Explained"))
		self.assertRaises(frappe.ValidationError, self.make_check, missionary, account, 100, -31)

	def test_missionary_checks_only_their_own_accounts(self):
		user, missionary = make_missionary("steward-check-own")
		_, other = make_missionary("steward-check-other")
		mine, theirs = make_account(missionary, "Own bank", 10), make_account(other, "Other bank", 10)
		hidden = self.make_check(other, theirs, 10).name
		frappe.set_user(user)
		values = {"doctype": RECONCILIATION, "statement_date": today(), "statement_balance": 10}
		own = frappe.get_doc({**values, "account": mine}).insert()
		self.assertEqual((own.missionary, own.status), (missionary, "Matched"))
		names = frappe.get_list(RECONCILIATION, filters={"name": ["in", [own.name, hidden]]}, pluck="name")
		self.assertEqual(names, [own.name])
		self.assertFalse(frappe.has_permission(RECONCILIATION, "read", hidden))
		self.assertRaises(frappe.PermissionError, frappe.get_doc({**values, "account": theirs}).insert)

	def test_home_counts_the_accounts_to_check(self):
		user, missionary = make_missionary("steward-check-home")
		self.make_check(missionary, make_account(missionary, "Off", 10), 5)
		self.make_check(missionary, make_account(missionary, "Long ago", 10), 10, -60)
		make_account(missionary, "Never")
		new = make_account(missionary, "New")
		frappe.db.set_value(ACCOUNT, new, "opening_date", today())
		agency = make_account(missionary, "Agency")
		frappe.db.set_value(ACCOUNT, agency, "account_type", "Agency")
		frappe.set_user(user)
		waiting = {row["doctype"]: row["count"] for row in get_attention() if row}
		self.assertEqual((waiting[RECONCILIATION], waiting[ACCOUNT]), (1, 2))
		checks = next(section for section in get_home()["sections"] if section["key"] == "checks")
		self.assertEqual(
			[(row["title"], row.get("amount")) for row in checks["rows"]], [("Off", -5), ("Long ago", None)]
		)

	def test_home_shows_the_period_with_a_budget_and_the_spending(self):
		user, missionary = make_missionary("steward-budget-home")
		for name, before, after in (("Steward test month", -1, 1), ("Steward test year", -400, 300)):
			make(
				{
					"doctype": P + "Financial Period",
					"period_name": name,
					"period_type": "Custom",
					"start_date": add_days(today(), before),
					"end_date": add_days(today(), after),
				}
			)
		make(
			{
				"doctype": P + "Budget",
				"missionary": missionary,
				"period": "Steward test year",
				"category": "Office",
				"amount": 100,
			}
		)
		for category, amount in (("Office", 25), ("Travel", 40)):
			expense = {"expense_date": today(), "category": category, "amount": amount}
			make({"doctype": EXPENSE, "missionary": missionary, **expense})
		frappe.set_user(user)
		sections = {section["key"]: section for section in get_home()["sections"]}
		self.assertEqual([(r["title"], r["value"]) for r in sections["budget"]["rows"]], [("Office", 25)])
		self.assertEqual(
			[(r["label"], r["value"]) for r in sections["spending"]["rows"]], [("Travel", 40), ("Office", 25)]
		)

	def test_a_budget_line_counts_its_own_fund_and_currency(self):
		lines = [
			frappe._dict(name=name, missionary="M", category="Travel", currency="USD", fund=fund)
			for name, fund in (("any", None), ("van", "Van"))
		]
		expenses = [
			frappe._dict(missionary="M", category="Travel", currency=currency, fund=fund, amount=amount)
			for currency, fund, amount in (
				("USD", "Van", 10),
				("USD", "Other", 3),
				("USD", None, 1),
				("KES", "Van", 900),
			)
		]
		self.assertEqual(_spent_on_lines(lines, expenses), {"any": 4, "van": 10})

	def test_a_recurring_gift_keeps_its_day_after_a_short_month(self):
		_, missionary = make_missionary("steward-month")
		values = {"missionary": missionary, "supporter": make_supporter(missionary, "Monthly Giver")}
		for start, following, dates in (
			("2026-01-31", "2026-01-31", ["2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31"]),
			("2028-01-30", "2028-01-30", ["2028-02-29", "2028-03-30", "2028-04-30", "2028-05-30"]),
			("2026-01-15", "2026-01-15", ["2026-02-15", "2026-03-15"]),
			# A next payment that was typed on another day keeps that day.
			("2026-01-31", "2026-03-10", ["2026-04-10", "2026-05-10"]),
		):
			gift = make(
				{
					"doctype": P + "Recurring Donation",
					**values,
					"amount": 10,
					"start_date": start,
					"next_payment_date": following,
				}
			)
			advanced = []
			for _month in dates:
				gift.advance_next_payment()
				advanced.append(str(gift.next_payment_date))
			self.assertEqual(advanced, dates)

	def test_menu_has_three_groups_of_five(self):
		groups = {}
		for item in frappe.get_doc("Sidebar", "Stewardship").items:
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
		self.assertEqual(list(groups), ["Giving", "Funds and Accounts", "Spending and Reports"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn(RECONCILIATION, groups["Funds and Accounts"])

	def test_missionary_reaches_only_their_own_accounts_and_books(self):
		user, missionary = make_missionary("steward-own")
		_, other = make_missionary("steward-other")
		mine, theirs = make_account(missionary, "My bank"), make_account(other, "Their bank")
		frappe.set_user(user)
		names = frappe.get_list(ACCOUNT, filters={"name": ["in", [mine, theirs]]}, pluck="name")
		self.assertEqual(names, [mine])
		self.assertFalse(frappe.has_permission(ACCOUNT, "read", theirs))
		transfer = frappe.get_doc(
			{
				"doctype": P + "Fund Transfer",
				"reason": "Into their bank",
				"amount": 10,
				"from_account": mine,
				"to_account": theirs,
			}
		)
		self.assertRaises(frappe.PermissionError, transfer.insert)


def make_organization() -> str:
	name = "Steward Test Agency"
	if not frappe.db.exists("Mit Directory Organizations", name):
		make({"doctype": "Mit Directory Organizations", "organization_name": name})
	return name
