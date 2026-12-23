# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Loan: something lent to a missionary for a time and then given back, such as a car or a projector.

A provider or an admin adds it and reads their own; the missionary it is lent to reads it and marks it
Returned. A loan that is Out has the day it went out, and one that is Returned has the day it came back. A
loan for a request takes the request's listing, and is for the missionary who asked.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order


class MitMarketplaceLoan(Document):
	"""Something lent to a missionary for a time and then given back."""

	def validate(self):
		if self.returned_on:
			self.status = "Returned"
		# A loan returned without the day it went out keeps none; today could be after its Due Back.
		if self.status == "Out" and not self.out_on:
			self.out_on = today()
		if self.status == "Returned" and not self.returned_on:
			self.returned_on = today()
		check_date_order(self, "out_on", "due_on")
		check_date_order(self, "out_on", "returned_on")
		self.check_request()

	def check_request(self) -> None:
		if not self.request:
			return
		missionary, listing = frappe.db.get_value(
			"Mit Marketplace Request", self.request, ["missionary", "listing"]
		)
		if missionary != self.missionary:
			frappe.throw(_("The request is from another missionary. Choose their request, or none."))
		self.listing = self.listing or listing
