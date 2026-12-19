# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Vehicle Loan: a car lent, rented or bought for the time home.

The mileage at pick up and return shows how far it was driven.
"""

import frappe
from frappe import _

from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughVehicleLoan(FurloughRecord):
	"""A car lent, rented or bought for the time home."""

	date_range = ("pickup_date", "return_date")

	def validate(self):
		super().validate()
		if self.mileage_out and self.mileage_in and self.mileage_in < self.mileage_out:
			frappe.throw(_("The mileage at return cannot be less than at pick up."))
