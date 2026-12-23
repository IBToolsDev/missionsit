# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Giving Statement: a supporter's gifts for a period, to send them as a statement or receipt.

Until it is sent, its gifts are filled in from the supporter's gifts to the missionary in the period. When
it is marked Sent, the gifts on it are marked as having had their receipt sent, and from then on it keeps
the gifts it was sent with. Gifts in another currency than the statement's need a statement of their own.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today

from missionsit.module_home import in_one_currency

DONATION = "Mit Stewardship Donation"


class MitStewardshipGivingStatement(Document):
	"""A supporter's gifts for a period."""

	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("{0} cannot be before {1}.").format(_("To"), _("From")))
		before = self.get_doc_before_save()
		if not (before and before.status == "Sent"):
			self.fill_gifts()
		self.total = sum(flt(row.amount) for row in self.gifts)
		if self.status == "Sent":
			self.sent_on = self.sent_on or today()

	def fill_gifts(self) -> None:
		"""The supporter's gifts to the missionary in the period, in one currency, oldest first."""
		self.set("gifts", [])
		gifts = frappe.get_all(
			DONATION,
			filters={
				"supporter": self.supporter,
				"missionary": self.missionary,
				"donation_date": ["between", [self.from_date, self.to_date]],
			},
			fields=["name", "donation_date", "fund", "amount", "currency"],
			order_by="donation_date asc",
		)
		gifts, self.currency, self.gifts_left_out = in_one_currency(gifts, self.currency)
		for gift in gifts:
			self.append(
				"gifts",
				{
					"donation": gift.name,
					"donation_date": gift.donation_date,
					"fund": gift.fund,
					"amount": gift.amount,
				},
			)

	def on_update(self):
		before = self.get_doc_before_save()
		if self.status == "Sent" and (not before or before.status != "Sent"):
			for row in self.gifts:
				frappe.db.set_value(DONATION, row.donation, "receipt_sent", 1)
