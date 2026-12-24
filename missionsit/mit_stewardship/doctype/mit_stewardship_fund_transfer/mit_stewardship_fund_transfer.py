# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fund Transfer: money moved from one fund or account to another.

It posts two Transfer lines to the General Ledger: the amount out of the first fund and account, and into
the second (missionsit.mit_stewardship.ledger).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_stewardship import ledger


class MitStewardshipFundTransfer(Document):
	"""Money moved from one fund or account to another."""

	def validate(self):
		ledger.check_accounts(self)
		if self.amount <= 0:
			frappe.throw(_("The amount must be more than zero."))
		moves_fund = self.from_fund and self.to_fund and self.from_fund != self.to_fund
		moves_account = self.from_account and self.to_account and self.from_account != self.to_account
		if not (moves_fund or moves_account):
			frappe.throw(
				_("Choose two different funds, or two different accounts, to move the money between.")
			)
		if bool(self.from_account) != bool(self.to_account):
			frappe.throw(_("Name both accounts, or leave both empty."))

	def on_update(self):
		ledger.post(self, [self.line("from", -self.amount), self.line("to", self.amount)])

	def on_trash(self):
		ledger.unpost(self)

	def line(self, side: str, amount: float) -> dict:
		"""The ledger line for the *side* of the transfer, from or to."""
		return {
			"entry_type": "Transfer",
			"entry_date": self.transfer_date,
			"fund": self.get(f"{side}_fund"),
			"stewardship_account": self.get(f"{side}_account"),
			"account": "Transfer",
			"amount": amount,
			"currency": self.currency,
			"description": self.reason,
		}
