# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""General Ledger: a line of income, expense or transfer in a missionary's books.

Gifts, expenses, fund transfers and paid reimbursements post their own lines
(missionsit.mit_stewardship.ledger), and a posted line is changed only through the record it comes from.
A line added here by hand has no record behind it. Each line keeps its account's balance up to date.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_stewardship import ledger


class MitStewardshipGeneralLedger(Document):
	"""A line in a missionary's books."""

	def validate(self):
		ledger.check_accounts(self)
		if self.source_name and not self.flags.from_source:
			frappe.throw(
				_("This line comes from {0} {1}. Change it there.").format(
					_(self.source_doctype), self.source_name
				)
			)

	def on_update(self):
		before = self.get_doc_before_save()
		ledger.refresh_balances({self.stewardship_account, before and before.stewardship_account})

	def on_trash(self):
		if self.source_name:
			frappe.throw(
				_("This line comes from {0} {1}. Delete or change it there.").format(
					_(self.source_doctype), self.source_name
				)
			)

	def after_delete(self):
		ledger.refresh_balances({self.stewardship_account})
