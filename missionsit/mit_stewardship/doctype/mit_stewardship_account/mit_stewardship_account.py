# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Account: where a missionary's money is kept, such as a bank, cash, an agency account, a card or mobile
money.

Gifts name the account they went into, and expenses the account they came out of. Its balance is its
opening balance and the ledger lines for it since (missionsit.mit_stewardship.ledger).
"""

from frappe.model.document import Document

from missionsit.mit_stewardship.ledger import refresh_balances


class MitStewardshipAccount(Document):
	"""Where a missionary's money is kept."""

	def on_update(self):
		before = self.get_doc_before_save()
		if not before or before.opening_balance != self.opening_balance:
			refresh_balances({self.name})
