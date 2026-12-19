# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Shipment: what is bought at home and taken or shipped back to the field.

An arrived shipment keeps the day it arrived.
"""

import frappe

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughShipment(FurloughRecord):
	"""What goes back to the field."""

	date_range = ("ship_date", "arrival_date")

	def validate(self):
		super().validate()
		if self.status == "Arrived" and not self.arrival_date:
			self.arrival_date = frappe.utils.today()
