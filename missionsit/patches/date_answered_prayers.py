# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Date the answered prayer requests that have no day answered, so the homes and the Prayer Wall list them.

The day is that of the first praise report that names the request, or else the day the request last changed."""

import frappe
from frappe.utils import getdate

REQUEST = "Mit Prayer Request"


def execute():
	for row in frappe.get_all(
		REQUEST,
		filters={"status": "Answered", "date_answered": ["is", "not set"]},
		fields=["name", "modified"],
	):
		praised = frappe.get_all(
			"Mit Prayer Praise Report",
			filters={"prayer_request": row.name, "praise_date": ["is", "set"]},
			pluck="praise_date",
			order_by="praise_date asc",
			limit=1,
		)
		day = praised[0] if praised else getdate(row.modified)
		frappe.db.set_value(REQUEST, row.name, "date_answered", day, update_modified=False)
