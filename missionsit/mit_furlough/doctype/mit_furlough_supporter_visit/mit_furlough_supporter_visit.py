# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Supporter Visit: a meal, a coffee or a home visit with a supporter while home, apart from church services.

Church services are Church Visits in Deputation; this is for people one by one.
"""

import frappe
from frappe import _

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_furlough.furlough_record import FurloughRecord


class MitFurloughSupporterVisit(FurloughRecord):
	"""A visit with a supporter while home."""

	def validate(self):
		super().validate()
		if self.has_value_changed("supporter"):
			check_contact_in_reach(self.missionary, self.supporter)
		if self.supporter and not self.visit_with:
			self.visit_with = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "full_name")
		if not self.visit_with:
			frappe.throw(_("Choose a supporter, or write who the visit is with."), frappe.MandatoryError)
