# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Show on each church its newest verification by date. It showed the one typed last.

The status stays: it may have been set by hand since.
"""

import frappe
from frappe.utils import now_datetime

VERIFICATION = "Mit Directory Church Verification"
CHURCH = "Mit Directory Church"


def execute():
	newest = {}
	for row in frappe.get_all(
		VERIFICATION,
		filters={"verified_on": ["<=", now_datetime()]},
		fields=["church", "verified_on", "verified_by"],
		order_by="verified_on asc, creation asc",
	):
		newest[row.church] = row
	shown = dict(
		frappe.get_all(
			CHURCH, filters={"name": ["in", list(newest)]}, fields=["name", "last_verified"], as_list=True
		)
	)
	for church, row in newest.items():
		if church in shown and (not shown[church] or shown[church] < row.verified_on):
			values = {"last_verified": row.verified_on, "verified_by": row.verified_by}
			frappe.db.set_value(CHURCH, church, values, update_modified=False)
