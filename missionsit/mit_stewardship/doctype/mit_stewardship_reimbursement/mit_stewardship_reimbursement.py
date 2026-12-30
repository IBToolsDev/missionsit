# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Reimbursement: a claim to the agency or a church to pay back a missionary's expenses.

Its total is the sum of the expenses claimed, all in one currency. An expense is claimed on one
reimbursement at a time, unless that one was refused, and is Reimbursed while a paid claim counts it. The
amount paid posts an income line to the General Ledger (missionsit.mit_stewardship.ledger).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, today

from missionsit.mit_stewardship import ledger

EXPENSE = "Mit Stewardship Expense"
CLAIM_ROW = "Mit Stewardship Reimbursement Expense"
PAYERS = {"Agency": "organization", "Church": "church", "Other": "payer_name"}


class MitStewardshipReimbursement(Document):
	"""A claim to have a missionary's expenses paid back."""

	def validate(self):
		ledger.check_accounts(self)
		for paid_by, fieldname in PAYERS.items():
			if paid_by != self.paid_by:
				self.set(fieldname, None)
		self.check_expenses()
		self.set_currency()
		self.total = sum(flt(row.amount) for row in self.expenses)
		if self.status in ("Sent", "Paid") and not self.sent_on:
			self.sent_on = today()
		if self.status == "Paid":
			self.paid_on = self.paid_on or today()
			self.amount_paid = self.amount_paid or self.total

	def check_expenses(self) -> None:
		"""Refuse an expense of another missionary, the same one twice, and one already claimed on another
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

	def set_currency(self) -> None:
		"""Take the currency of the expenses until the claim is paid. Refuse a new row in another one."""
		before = self.get_doc_before_save()
		site = frappe.db.get_default("currency")
		found = dict(
			frappe.get_all(
				EXPENSE,
				filters={"name": ["in", [row.expense for row in self.expenses]]},
				fields=["name", "currency"],
				as_list=True,
			)
		)
		used = {currency or site for currency in found.values()}
		if len(used) == 1 and not (before and before.status == "Paid"):
			self.currency = used.pop()
			return
		saved = {row.expense for row in before.expenses} if before else set()
		claimed_in = self.currency or site
		for row in self.expenses:
			own = found.get(row.expense) or site
			if own != claimed_in and row.expense not in saved:
				frappe.throw(
					_("Row {0}: the expense is in {1} and the claim is in {2}. Claim it on its own.").format(
						row.idx, own, claimed_in
					)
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
	"""Mark the expense of each of the claim *rows* Reimbursed when a paid claim counts it, or else Recorded."""
	expenses = {row.expense for row in rows if row.expense}
	claims = frappe.get_all(
		CLAIM_ROW, filters={"expense": ["in", list(expenses)]}, fields=["expense", "parent"]
	)
	paid = set(
		frappe.get_all(
			"Mit Stewardship Reimbursement",
			filters={"name": ["in", [row.parent for row in claims]], "status": "Paid"},
			pluck="name",
		)
	)
	reimbursed = {row.expense for row in claims if row.parent in paid}
	for expense in expenses:
		status = "Reimbursed" if expense in reimbursed else "Recorded"
		frappe.db.set_value(EXPENSE, expense, "status", status)
