# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Voucher: a gift card or voucher given to a missionary, such as for groceries, meals or fuel.

A provider adds it and reads their own; the missionary it is given to reads it and marks it Redeemed. A
voucher given to a missionary is Given, from the day it was given.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import fmt_money

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order
from missionsit.mit_marketplace.permissions import has_changes_beyond, is_admin_of, is_record_missionary


class MitMarketplaceVoucher(Document):
	"""A gift card or voucher given to a missionary."""

	def validate(self):
		self.voucher_title = f"{self.kind}, {fmt_money(self.value, currency=self.currency)}"
		if self.missionary and self.status == "Available":
			self.status = "Given"
		if self.missionary and not self.given_on:
			self.given_on = frappe.utils.today()
		check_date_order(self, "given_on", "expires_on")
		self.check_recipient_changes()

	def check_recipient_changes(self) -> None:
		"""The missionary it was given to marks it Redeemed; what it is worth stays the provider's."""
		if self.flags.ignore_permissions or not self.get_doc_before_save() or is_admin_of(self):
			return
		if self.owner == frappe.session.user or not is_record_missionary(self):
			return
		if has_changes_beyond(self, "status", "notes", "voucher_title"):
			frappe.throw(_("You can change only the status and the notes."), frappe.PermissionError)
