# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out the support goals that say Reached again.

A goal stayed Reached at 100% after the pledges behind it had ended. It now goes back to Active when they no
longer cover it.
"""

import frappe

GOAL = "Mit Deputation Support Goal"


def execute():
	for name in frappe.get_all(GOAL, filters={"status": "Reached"}, pluck="name"):
		goal = frappe.get_doc(GOAL, name)
		goal.work_out_progress()
		goal.db_update()
