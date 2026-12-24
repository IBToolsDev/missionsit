# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Open again the meeting requests whose booked visit was cancelled, and write anew the travel summaries
that end in "to None".
"""

import frappe
from frappe.utils import add_days, today

from missionsit.mit_deputation.doctype.mit_deputation_log.mit_deputation_log import get_travel_summary

LOG = "Mit Deputation Log"
REQUEST = "Mit Deputation Meeting Request"
VISIT = "Mit Deputation Church Visit"


def execute():
	# An empty "in" also finds the requests that have no visit.
	if cancelled := frappe.get_all(VISIT, filters={"status": "Cancelled"}, pluck="name"):
		booked = {"church_visit": ["in", cancelled]}
		follow_up = {"status": "Awaiting Reply", "next_follow_up": add_days(today(), 7), "church_visit": None}
		frappe.db.set_value(REQUEST, {**booked, "status": "Booked"}, follow_up, update_modified=False)
		frappe.db.set_value(REQUEST, booked, "church_visit", None, update_modified=False)

	for log in frappe.get_all(
		LOG,
		filters={
			"log_type": "Travel",
			"summary": ["like", "% None"],
			"from_place": ["is", "set"],
			"to_place": ["is", "not set"],
		},
		fields=["name", "summary", "expense_type", "from_place", "to_place"],
	):
		if f": {log.from_place} " in log.summary:
			frappe.db.set_value(LOG, log.name, "summary", get_travel_summary(log), update_modified=False)
