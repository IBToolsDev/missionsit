# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Praise Report: what God has answered, told as a story.

A praise report may answer one of the missionary's own prayer requests; saving it marks that request
Answered on the date of the praise. Praise that answers no request stands on its own. A report set to show
on the Prayer Wall appears there with the answered requests.
"""

import frappe
from frappe import _
from frappe.model.document import Document

REQUEST = "Mit Prayer Request"


class MitPrayerPraiseReport(Document):
	"""One answer to prayer."""

	def validate(self):
		if (
			self.prayer_request
			and frappe.db.get_value(REQUEST, self.prayer_request, "missionary") != self.missionary
		):
			frappe.throw(_("Choose a prayer request of the same missionary."))

	def on_update(self):
		if not self.prayer_request:
			return
		if frappe.db.get_value(REQUEST, self.prayer_request, "status") != "Answered":
			frappe.db.set_value(
				REQUEST, self.prayer_request, {"status": "Answered", "date_answered": self.praise_date}
			)
