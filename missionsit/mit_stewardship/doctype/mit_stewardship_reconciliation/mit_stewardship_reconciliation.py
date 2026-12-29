# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Reconciliation: an account's balance checked against its bank statement, card or cash.

The balance here is the account's on the day of the statement. It follows the ledger: a gift or expense
added, changed or deleted later is counted in (missionsit.mit_stewardship.ledger). The status comes from
the difference, and a difference with an explanation, such as a check not cashed yet, is Explained.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import formatdate, getdate

from missionsit.mit_stewardship import ledger


class MitStewardshipReconciliation(Document):
	"""An account's balance checked against its statement."""

	def validate(self):
		ledger.check_accounts(self)
		opened_on = frappe.db.get_value(ledger.ACCOUNT, self.account, "opening_date")
		if opened_on and getdate(self.statement_date) < getdate(opened_on):
			frappe.throw(
				_("This account opens on {0}. Choose that day or a later one.").format(formatdate(opened_on))
			)
		self.balance_here = ledger.get_balance(ledger.get_account(self.account), self.statement_date)[0]
		self.update(ledger.compare(self.statement_balance, self.balance_here, self.explanation))
