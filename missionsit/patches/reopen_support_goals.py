# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out every support goal again: one stayed Reached after its pledges stopped, and one counted pledges in
other currencies as if they were in its own."""

import frappe

GOAL = "Mit Deputation Support Goal"


def execute():
	for name in frappe.get_all(GOAL, filters={"status": ["!=", "Archived"]}, pluck="name"):
		goal = frappe.get_doc(GOAL, name)
		goal.work_out_progress()
		goal.db_update()
