# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that a record with a start and an end date cannot end before it starts."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary


class TestDateOrder(IntegrationTestCase):
	def test_the_end_is_not_before_the_start(self):
		_, missionary = make_missionary("date-order")
		project = make(
			{"doctype": "Mit Outreach Project", "project_name": "Date Order", "missionary": missionary}
		).name
		partner = {"project": project, "partner_type": "Missionary", "partner_missionary": missionary}
		for doctype, values in (
			("Mit Deputation Route Plan", {"route_name": "Date Order", "missionary": missionary}),
			("Mit Deputation Schedule", {"schedule_name": "Date Order", "missionary": missionary}),
			("Mit Outreach Partner", partner),
			("Mit Stewardship Financial Period", {"period_name": "Date Order"}),
		):
			with self.subTest(doctype=doctype):
				doc = {"doctype": doctype, **values, "start_date": today()}
				with self.assertRaisesRegex(frappe.ValidationError, "End Date cannot be before Start Date"):
					make({**doc, "end_date": add_days(today(), -1)})
				make({**doc, "end_date": today()})
