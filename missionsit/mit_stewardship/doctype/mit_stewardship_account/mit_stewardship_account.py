# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Account: where a missionary's money is kept, such as a bank, cash, an agency account, a card or mobile
money.

Gifts name the account they went into, and expenses the account they came out of. Its balance is its
opening balance and the ledger lines for it since (missionsit.mit_stewardship.ledger).
"""

from frappe.model.document import Document

from missionsit.mit_stewardship.ledger import get_balance, refresh_reconciliations
from missionsit.module_home import left_out_text


class MitStewardshipAccount(Document):
	"""Where a missionary's money is kept."""

	def onload(self):
		self.set_onload("left_out", left_out_text(get_balance(self)[1]))

	def validate(self):
		self.current_balance = get_balance(self)[0]

	def on_update(self):
		if self.has_value_changed("opening_balance") or self.has_value_changed("currency"):
			refresh_reconciliations(self)
