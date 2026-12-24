# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Stewardship lists: gifts, expenses, transfers and paid claims post their own ledger lines
and keep each account's balance, a claim marks its expenses, a statement lists a supporter's gifts and
marks their receipts, an agency statement is checked against the gifts, and a missionary reaches only
their own accounts and books."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary

P = "Mit Stewardship "
ACCOUNT, LEDGER, DONATION, EXPENSE = P + "Account", P + "General Ledger", P + "Donation", P + "Expense"
PLEDGE = P + "Pledge"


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
		fields=["name", "entry_type", "amount", "stewardship_account"],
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

	def test_the_ledger_line_moves_with_its_gift_or_expense(self):
		user, missionary = make_missionary("steward-moved")
		other_user, other = make_missionary("steward-right")
		gift = make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Moved Giver"),
				"missionary": missionary,
				"amount": 51,
				"donation_date": today(),
			}
		)
		expense = make({"doctype": EXPENSE, "missionary": missionary, "expense_date": today(), "amount": 12})
		for doc in (gift, expense):
			doc.missionary = other
			doc.save()
		names = [line.name for doc in (gift, expense) for line in lines(doc)]
		self.assertEqual(len(names), 2)
		for reader, count in ((user, 0), (other_user, 2)):
			frappe.set_user(reader)
			self.assertEqual(len(frappe.get_list(LEDGER, filters={"name": ["in", names]})), count)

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

	def test_a_transfer_names_both_accounts_or_none(self):
		_, missionary = make_missionary("steward-one-side")
		account = make_account(missionary, "One side", 500)
		funds = {
			f"{side}_fund": make(
				{"doctype": P + "Fund", "fund_name": f"One side {side}", "missionary": missionary}
			).name
			for side in ("from", "to")
		}
		values = {"doctype": P + "Fund Transfer", "missionary": missionary, "reason": "Funds", "amount": 200}
		for side in ("from_account", "to_account"):
			with self.assertRaisesRegex(frappe.ValidationError, "Name both accounts"):
				make({**values, **funds, side: account})
		make({**values, **funds})
		self.assertEqual(balance(account), 500)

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

	def test_an_expense_follows_every_claim_that_names_it(self):
		_, missionary = make_missionary("steward-claims")
		food, fuel = (
			make(
				{"doctype": EXPENSE, "missionary": missionary, "expense_date": today(), "amount": amount}
			).name
			for amount in (120, 80)
		)

		def claim(title: str, *expenses, **values):
			rows = [{"expense": name} for name in expenses]
			values = {"missionary": missionary, "claim_title": title, "expenses": rows, **values}
			return make({"doctype": P + "Reimbursement", **values})

		def statuses() -> list:
			return [frappe.db.get_value(EXPENSE, name, "status") for name in (food, fuel)]

		with self.assertRaisesRegex(frappe.ValidationError, "Row 2: the expense is already on this claim"):
			claim("Twice", food, food)
		refused = claim("Refused", food, status="Refused")
		paid = claim("Paid", food, fuel, status="Paid")
		self.assertEqual(statuses(), ["Reimbursed", "Reimbursed"])
		refused.notes = "They paid it on the next claim."
		refused.save()
		refused.delete()
		self.assertEqual(statuses(), ["Reimbursed", "Reimbursed"])
		paid.set("expenses", [row for row in paid.expenses if row.expense == food])
		paid.save()
		self.assertEqual(statuses(), ["Reimbursed", "Recorded"])
		paid.delete()
		self.assertEqual(statuses(), ["Recorded", "Recorded"])

	def test_a_claim_paid_again_takes_its_new_total(self):
		_, missionary = make_missionary("steward-again")
		account = make_account(missionary, "Paid again")
		expenses = [
			{
				"expense": make(
					{"doctype": EXPENSE, "missionary": missionary, "expense_date": today(), "amount": amount}
				).name
			}
			for amount in (120, 80)
		]
		claim = make(
			{
				"doctype": P + "Reimbursement",
				"missionary": missionary,
				"claim_title": "Paid again",
				"status": "Paid",
				"deposited_to": account,
				"expenses": expenses[:1],
			}
		)
		self.assertEqual((claim.amount_paid, balance(account)), (120, 120))
		claim.status = "Draft"
		claim.append("expenses", expenses[1])
		claim.save()
		self.assertEqual((claim.amount_paid, claim.paid_on), (0, None))
		claim.status = "Paid"
		claim.save()
		self.assertEqual((claim.amount_paid, balance(account)), (200, 200))
		claim.update({"amount_paid": 150})
		claim.save()
		claim.status = "Sent"
		claim.save()
		self.assertEqual(claim.amount_paid, 150)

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

	def test_agency_statement_follows_later_gifts(self):
		_, missionary = make_missionary("steward-later")
		_, other = make_missionary("steward-later-other")
		statement, others = (
			make(
				{
					"doctype": P + "Agency Statement",
					"missionary": name,
					"organization": make_organization(),
					"from_date": "2026-01-01",
					"to_date": "2026-01-31",
					"support_received": 300,
					"status": "Checked",
				}
			)
			for name in (missionary, other)
		)
		self.assertEqual((statement.recorded_gifts, statement.difference), (0, 300))

		def check(*recorded):
			for doc, amount in zip((statement, others), recorded, strict=True):
				doc.reload()
				self.assertEqual(
					(doc.recorded_gifts, doc.difference, doc.status), (amount, 300 - amount, "Checked")
				)

		gift = make(
			{
				"doctype": DONATION,
				"supporter": make_supporter(missionary, "Later Giver"),
				"missionary": missionary,
				"amount": 300,
				"donation_date": "2026-01-10",
			}
		)
		check(300, 0)
		gift.missionary = other
		gift.save()
		check(0, 300)
		gift.donation_date = "2026-02-01"
		gift.save()
		check(0, 0)
		gift.update({"donation_date": "2026-01-31", "missionary": missionary})
		gift.save()
		check(300, 0)
		gift.delete()
		check(0, 0)

	def test_a_giving_statement_prints_as_a_letter(self):
		_, missionary = make_missionary("steward-print")
		supporter = make_supporter(missionary, "Lois & Eunice")
		fund = make({"doctype": P + "Fund", "fund_name": "Print fund", "missionary": missionary}).name
		make(
			{
				"doctype": DONATION,
				"supporter": supporter,
				"missionary": missionary,
				"fund": fund,
				"amount": 25,
				"donation_date": today(),
			}
		)
		statement = make(
			{
				"doctype": P + "Giving Statement",
				"missionary": missionary,
				"supporter": supporter,
				"from_date": add_days(today(), -30),
				"to_date": today(),
				"message": "You were a help to us.",
			}
		)
		page = frappe.get_print(statement.doctype, statement.name)
		parts = ("Lois &amp; Eunice", "You were a help to us.", "Print fund", "Log steward-print")
		places = [page.find(part) for part in parts]
		self.assertNotIn(-1, places)
		self.assertEqual(places, sorted(places))
		head = make(
			{"doctype": "Letter Head", "letter_head_name": "Steward head", "content": "Our agency"}
		).name
		self.assertIn("Our agency", frappe.get_print(statement.doctype, statement.name, letterhead=head))
		for hidden in ("Series", "GST-.YYYY.", "Draft"):
			self.assertNotIn(hidden, page)
			self.assertNotIn(hidden, frappe.get_print(statement.doctype, statement.name, "Standard"))

	def test_an_amount_is_more_than_zero(self):
		_, missionary = make_missionary("steward-zero")
		values = {"missionary": missionary, "supporter": make_supporter(missionary, "Zero Giver")}
		for doctype in (DONATION, PLEDGE, P + "Recurring Donation"):
			for amount in (0, -5):
				doc = {"doctype": doctype, **values, "start_date": today(), "amount": amount}
				with self.subTest(doctype=doctype, amount=amount):
					self.assertRaisesRegex(frappe.ValidationError, "greater than zero", make, doc)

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

	def test_a_duplicate_starts_without_the_old_status(self):
		_, missionary = make_missionary("steward-copy")
		supporter = make_supporter(missionary, "Copied Giver")
		period = {"from_date": today(), "to_date": today()}
		expense = make({"doctype": EXPENSE, "missionary": missionary, "expense_date": today(), "amount": 12})
		records = {
			"Donation": {
				"supporter": supporter,
				"amount": 5,
				"donation_date": today(),
				"receipt_sent": 1,
				"reference": "Check 12",
			},
			"Recurring Donation": {
				"supporter": supporter,
				"amount": 5,
				"start_date": today(),
				"gateway_subscription_id": "sub_1",
			},
			"Reimbursement": {
				"claim_title": "Copied claim",
				"status": "Paid",
				"expenses": [{"expense": expense.name}],
			},
			"Giving Statement": {"supporter": supporter, "status": "Sent", **period},
			"Agency Statement": {
				"organization": make_organization(),
				"support_received": 1,
				"status": "Checked",
				**period,
			},
		}
		copies = {
			name: frappe.copy_doc(
				make({"doctype": P + name, "missionary": missionary, **values}), ignore_no_copy=False
			)
			for name, values in records.items()
		}
		copies["Expense"] = frappe.copy_doc(expense.reload(), ignore_no_copy=False)
		cleared = {
			"Donation": ("receipt_sent", "reference"),
			"Recurring Donation": ("gateway_subscription_id",),
			"Reimbursement": ("status", "sent_on", "paid_on", "amount_paid"),
			"Giving Statement": ("status", "sent_on"),
			"Agency Statement": ("status",),
			"Expense": ("status",),
		}
		copied = [(name, field) for name in cleared for field in cleared[name] if copies[name].get(field)]
		self.assertFalse(copied)
		self.assertEqual(expense.status, "Reimbursed")
		self.assertEqual(copies["Expense"].insert().status, "Recorded")

	def test_missionary_works_with_the_pledges_that_an_admin_made_for_them(self):
		user, missionary = make_missionary("steward-pledged")
		_, other = make_missionary("steward-unpledged")
		mine, theirs = (
			make(
				{
					"doctype": PLEDGE,
					"supporter": make_supporter(owner, "Pledge Giver"),
					"missionary": owner,
					"amount": 100,
					"start_date": today(),
				}
			).name
			for owner in (missionary, other)
		)
		frappe.set_user(user)
		names = frappe.get_list(PLEDGE, filters={"name": ["in", [mine, theirs]]}, pluck="name")
		self.assertEqual(names, [mine])
		for ptype in ("read", "write", "delete"):
			self.assertTrue(frappe.has_permission(PLEDGE, ptype, mine), ptype)
			self.assertFalse(frappe.has_permission(PLEDGE, ptype, theirs), ptype)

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


class TestFirstGifts(IntegrationTestCase):
	"""A supporter has one first gift, and one open task to thank them for it."""

	def setUp(self):
		_, self.missionary = make_missionary("first-gifts")
		self.giver, self.other = (make_supporter(self.missionary, f"First Giver {n}") for n in "AB")

	def tearDown(self):
		frappe.db.rollback()

	def gift(self, supporter: str):
		return make(
			{
				"doctype": DONATION,
				"supporter": supporter,
				"missionary": self.missionary,
				"amount": 50,
				"donation_date": today(),
			}
		)

	def check(self, supporter: str, first=None, tasks: int = 0) -> None:
		"""The first gift of *supporter*, also on its thank-you, and their open tasks."""
		filters = {"supporter": supporter, "is_first_gift": 1}
		firsts = [first.name] if first else []
		self.assertEqual(frappe.get_all(DONATION, filters=filters, pluck="name"), firsts)
		thanks = frappe.get_all("Mit Correspondence Gift Thank You", filters=filters, pluck="donation")
		self.assertEqual(thanks, firsts)
		who = frappe.db.get_value("Mit Contacts Supporter", supporter, "full_name")
		open_tasks = {"supporter": supporter, "tag": "Thank", "status": "Open", "title": ["like", f"%{who}%"]}
		self.assertEqual(frappe.db.count("Mit Correspondence Ministry Task", open_tasks), tasks)

	def test_the_task_goes_when_the_only_gift_is_deleted(self):
		gift = self.gift(self.giver)
		self.check(self.giver, gift, tasks=1)
		gift.delete()
		self.check(self.giver)
		again = self.gift(self.giver)
		self.check(self.giver, again, tasks=1)

	def test_no_task_asks_to_thank_who_wants_no_contact(self):
		frappe.db.set_value("Mit Contacts Supporter", self.other, "status", "Do Not Contact")
		task = {"supporter": self.other, "status": "Open"}
		self.gift(self.other).delete()
		self.assertFalse(frappe.db.exists("Mit Correspondence Ministry Task", task))
		moved = self.gift(self.giver)
		moved.supporter = self.other
		moved.save()
		self.assertFalse(frappe.db.exists("Mit Correspondence Ministry Task", task))
		self.check(self.giver)

	def test_the_next_gift_is_the_first_when_the_first_is_deleted(self):
		first, second = self.gift(self.giver), self.gift(self.giver)
		self.gift(self.giver)
		first.delete()
		self.check(self.giver, second, tasks=1)

	def test_a_gift_form_opened_before_the_first_gift_went_keeps_the_mark(self):
		first, second = self.gift(self.giver), self.gift(self.giver)
		form = frappe.get_doc(DONATION, second.name)
		first.delete()
		form.save()
		self.check(self.giver, second, tasks=1)

	def test_first_gifts_are_judged_again_when_the_supporter_is_corrected(self):
		first, second = self.gift(self.giver), self.gift(self.giver)
		first.supporter = self.other
		first.save()
		self.check(self.giver, second, tasks=1)
		self.check(self.other, first, tasks=1)
		second.reload().supporter = self.other
		second.save()
		self.check(self.giver)
		self.check(self.other, first, tasks=1)
		second.supporter = self.giver
		second.save()
		self.check(self.giver, second, tasks=1)
		self.check(self.other, first, tasks=1)
