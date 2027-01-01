# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order


class MitStewardshipFinancialPeriod(Document):
	def validate(self):
		check_date_order(self, "start_date", "end_date")
