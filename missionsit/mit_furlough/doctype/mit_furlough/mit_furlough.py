# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitFurlough(Document):
	def validate(self):
		if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("{0} cannot be before {1}.").format(_("End Date"), _("Start Date")))
		self.furlough_title = make_title(self.missionary_name, self.start_date)


def make_title(missionary_name: str | None, start_date) -> str:
	"""What a link to a furlough shows: whose it is, and the month it starts, because a missionary has several."""
	month = getdate(start_date).strftime("%m/%Y") if start_date else None
	return " ".join(filter(None, (missionary_name, month)))
