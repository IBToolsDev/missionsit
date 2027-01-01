# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Giving Statement: a supporter's gifts for a period, to send them as a statement or receipt.

Until it is sent, its gifts are filled in from the supporter's gifts to the missionary in the period. When
it is marked Sent, the gifts on it are marked as having had their receipt sent, and from then on it keeps
the gifts it was sent with. It counts one currency: gifts in another one go on a statement of their own.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today

from missionsit.module_home import in_currency, left_out_text

DONATION = "Mit Stewardship Donation"


class MitStewardshipGivingStatement(Document):
	"""A supporter's gifts for a period."""

	def onload(self):
		if self.status != "Sent":
			self.set_onload("left_out", left_out_text(self.get_gifts()[2]))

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
		"""List the supporter's gifts of the period, oldest first."""
		self.set("gifts", [])
		found, self.currency, _left_out = self.get_gifts()
		for gift in found:
			self.append(
				"gifts",
				{
					"donation": gift.name,
					"donation_date": gift.donation_date,
					"fund": gift.fund,
					"amount": gift.amount,
				},
			)

	def get_gifts(self) -> tuple[list, str | None, int]:
		"""The supporter's gifts to the missionary in the period that are in the statement's currency, or in the
		one most are in when none is; that currency; and how many are left out."""
		found = frappe.get_all(
			DONATION,
			filters={
				"supporter": self.supporter,
				"missionary": self.missionary,
				"donation_date": ["between", [self.from_date, self.to_date]],
			},
			fields=["name", "donation_date", "fund", "amount", "currency"],
			order_by="donation_date asc",
		)
		is_used = not found or any((gift.currency or self.currency) == self.currency for gift in found)
		return in_currency(found, self.currency if is_used else None)

	def on_update(self):
		before = self.get_doc_before_save()
		if self.status == "Sent" and (not before or before.status != "Sent"):
			for row in self.gifts:
				frappe.db.set_value(DONATION, row.donation, "receipt_sent", 1)
