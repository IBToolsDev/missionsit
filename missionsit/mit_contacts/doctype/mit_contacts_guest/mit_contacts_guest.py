# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Guest: a person who stays in a missionary's home."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitContactsGuest(Document):
	"""A person who stays in a missionary's home, such as visiting family, a friend or a pastor."""

	def validate(self):
		if (
			self.arrival_date
			and self.departure_date
			and getdate(self.departure_date) < getdate(self.arrival_date)
		):
			frappe.throw(_("The Departure Date must be after the Arrival Date."))
