# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Field Supply: one thing to buy, or one gift received, while home, to take back to the field.

It names the furlough it is for, so its missionary comes from that furlough (see FurloughRecord). A gift
starts as Given, takes the name of the supporter who gave it, and keeps whether they were thanked. The
shipment it goes back in must be one of the same furlough's.
"""

import frappe
from frappe import _

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_furlough.furlough_record import FurloughRecord

SHIPMENT = "Mit Furlough Shipment"
SUPPORTER = "Mit Contacts Supporter"


class MitFurloughFieldSupply(FurloughRecord):
	"""One thing to take back to the field."""

	def validate(self):
		super().validate()
		check_contact_in_reach(self.missionary, self.supporter)
		if self.shipment and frappe.db.get_value(SHIPMENT, self.shipment, "furlough") != self.furlough:
			frappe.throw(_("Choose a shipment of the same furlough."))
		if self.source == "Gift":
			self.cost = 0
			if self.status == "To Buy":
				self.status = "Given"
			if self.supporter and not self.given_by:
				self.given_by = frappe.db.get_value(SUPPORTER, self.supporter, "full_name")
		else:
			self.supporter = self.given_by = None
			self.thank_you_sent = 0
