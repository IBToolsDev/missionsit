# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Open again each Meeting Request whose booked visit was cancelled. Now a request opens when its visit is
cancelled, but not for a visit cancelled before."""

import frappe

REQUEST = "Mit Deputation Meeting Request"
VISIT = "Mit Deputation Church Visit"


def execute():
	cancelled = frappe.get_all(VISIT, filters={"status": "Cancelled"}, pluck="name")
	if not cancelled:
		return
	for name in frappe.get_all(REQUEST, filters={"church_visit": ["in", cancelled]}, pluck="name"):
		request = frappe.get_doc(REQUEST, name)
		# Nothing here should stop the upgrade over an old record that would not pass today's checks.
		request.flags.ignore_mandatory = True
		request.flags.ignore_links = True
		request.save(ignore_permissions=True)
