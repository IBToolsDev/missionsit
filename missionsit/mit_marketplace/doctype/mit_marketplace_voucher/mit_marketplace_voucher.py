# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Voucher: a gift card or voucher given to a missionary, such as for groceries, meals or fuel.

A provider adds it and reads their own; the missionary it is given to reads it and marks it Redeemed. A
voucher given to a missionary is Given, from the day it was given.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import fmt_money

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order


class MitMarketplaceVoucher(Document):
	"""A gift card or voucher given to a missionary."""

	def validate(self):
		self.voucher_title = f"{self.kind}, {fmt_money(self.value, currency=self.currency)}"
		if self.missionary and self.status == "Available":
			self.status = "Given"
		if self.missionary and not self.given_on:
			self.given_on = frappe.utils.today()
		check_date_order(self, "given_on", "expires_on")
