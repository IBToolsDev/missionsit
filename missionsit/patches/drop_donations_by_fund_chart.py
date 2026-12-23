# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Take away the Donations by Fund chart.

It added gifts in different currencies as if they were the same. The Funds of the Stewardship home and the
trends of the Overview add up one currency.
"""

import frappe

CHART = "Donations by Fund"


def execute():
	# A workspace or dashboard that still names a deleted chart does not open.
	frappe.db.delete("Workspace Chart", {"chart_name": CHART})
	frappe.db.delete("Dashboard Chart Link", {"chart": CHART})
	frappe.delete_doc("Dashboard Chart", CHART, force=True, ignore_missing=True, ignore_permissions=True)
