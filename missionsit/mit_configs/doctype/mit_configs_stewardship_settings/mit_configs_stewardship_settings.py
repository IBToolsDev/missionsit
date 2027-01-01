# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Stewardship Settings: what the Stewardship home warns about, whether recurring gifts move on by themselves,
and how gift pages say to give.

Each number starts at the number the app used before it had this page."""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_stewardship.online_giving import is_payments_on, is_supported


class MitConfigsStewardshipSettings(Document):
	"""The Stewardship module's settings."""

	def validate(self):
		if not self.take_gifts_online:
			return
		if not is_payments_on():
			frappe.throw(_("Taking gifts online needs the Payments app. Ask a System Manager to install it."))
		if self.payment_gateway and not is_supported(self.payment_gateway):
			frappe.throw(
				_("{0} cannot take gifts here. Choose Stripe or PayPal.").format(self.payment_gateway)
			)
