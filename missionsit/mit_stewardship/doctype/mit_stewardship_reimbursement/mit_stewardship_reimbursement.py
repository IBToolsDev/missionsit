# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Reimbursement: a claim to the agency or a church to pay back a missionary's expenses.

Its total is the sum of the expenses in its currency. An expense is claimed on one reimbursement at a time,
unless that one was refused, and is Reimbursed while a paid claim counts it. The amount paid posts an income
line to the General Ledger (missionsit.mit_stewardship.ledger).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, today

from missionsit.mit_stewardship import ledger
from missionsit.module_home import in_one_currency

EXPENSE = "Mit Stewardship Expense"
CLAIM_ROW = "Mit Stewardship Reimbursement Expense"
PAYERS = {"Agency": "organization", "Church": "church", "Other": "payer_name"}


class MitStewardshipReimbursement(Document):
	"""A claim to have a missionary's expenses paid back."""

	def validate(self):
		for paid_by, fieldname in PAYERS.items():
			if paid_by != self.paid_by:
				self.set(fieldname, None)
		self.check_expenses()
		self.set_total()
		ledger.check_accounts(self)
		if self.status in ("Sent", "Paid") and not self.sent_on:
			self.sent_on = today()
		before = self.get_doc_before_save()
		if self.status == "Paid":
			self.paid_on = self.paid_on or today()
			self.amount_paid = self.amount_paid or self.total
		elif before and before.status == "Paid":
			self.paid_on = None
			# An amount that was typed in stays; the total is filled in again when the claim is paid.
			if self.amount_paid == before.total:
				self.amount_paid = 0

	def set_total(self) -> None:
		"""What the expenses in the claim's currency add up to, and how many are in another one. A claim takes
		the currency of its expenses, but one that was paid keeps the currency that it was paid in."""
		rows, currency, left_out = in_one_currency(self.expenses, self.currency)
		was_paid = frappe.db.get_value(self.doctype, self.name, "status") == "Paid"
		if was_paid and self.currency and currency != self.currency:
			rows, currency, left_out = [], self.currency, len(self.expenses)
		self.currency, self.expenses_left_out = currency, left_out
		self.total = sum(flt(row.amount) for row in rows)

	def check_expenses(self) -> None:
		"""Refuse an expense of another missionary, the same one twice, or one already claimed on another
		reimbursement, unless one of the two was refused."""
		seen = set()
		for row in self.expenses:
			if row.expense in seen:
				frappe.throw(_("Row {0}: the expense is already on this claim.").format(row.idx))
			seen.add(row.expense)
			if frappe.db.get_value(EXPENSE, row.expense, "missionary") != self.missionary:
				frappe.throw(_("Row {0}: the expense belongs to another missionary.").format(row.idx))
			if self.status == "Refused":
				continue
			claimed = frappe.get_all(
				CLAIM_ROW,
				filters={"expense": row.expense, "parent": ["!=", self.name or ""]},
				pluck="parent",
			)
			if claimed and frappe.db.exists(
				self.doctype, {"name": ["in", claimed], "status": ["!=", "Refused"]}
			):
				frappe.throw(
					_("Row {0}: the expense is already claimed on another reimbursement.").format(row.idx)
				)

	def on_update(self):
		before = self.get_doc_before_save()
		mark_expenses(self.expenses + (before.expenses if before else []))
		ledger.post(self, [self.paid_line()] if self.status == "Paid" else [])

	def on_trash(self):
		ledger.unpost(self)

	def after_delete(self):
		mark_expenses(self.expenses)

	def paid_line(self) -> dict:
		return {
			"entry_type": "Income",
			"entry_date": self.paid_on,
			"stewardship_account": self.deposited_to,
			"account": "Reimbursement",
			"amount": self.amount_paid,
			"currency": self.currency,
			"description": self.claim_title,
		}


def mark_expenses(rows) -> None:
	"""Mark the expense of each of the claim *rows* Reimbursed when a paid claim counts it, or else Recorded.
	A claim without a total was paid in another currency than its expenses, and paid them all."""
	expenses = {row.expense for row in rows}
	claims = frappe.get_all(
		CLAIM_ROW, filters={"expense": ["in", expenses]}, fields=["expense", "parent", "currency"]
	)
	paid = {
		claim.name: claim
		for claim in frappe.get_all(
			ledger.CLAIM,
			filters={"name": ["in", {row.parent for row in claims}], "status": "Paid"},
			fields=["name", "currency", "total"],
		)
	}
	reimbursed = {
		row.expense
		for row in claims
		if (claim := paid.get(row.parent))
		and (not claim.total or (row.currency or claim.currency) == claim.currency)
	}
	for expense in expenses:
		status = "Reimbursed" if expense in reimbursed else "Recorded"
		frappe.db.set_value(EXPENSE, expense, "status", status)
