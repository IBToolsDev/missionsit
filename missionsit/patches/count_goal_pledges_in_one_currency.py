# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out support goals again.

A goal added pledges in every currency together, and stayed Reached after the pledges behind it had ended. It
now counts the live pledges and recurring gifts in its own currency, and is Active until they cover it.
"""

import frappe

GOAL = "Mit Deputation Support Goal"


def execute():
	for name in frappe.get_all(GOAL, filters={"status": ["!=", "Archived"]}, pluck="name"):
		goal = frappe.get_doc(GOAL, name)
		goal.work_out_progress()
		goal.db_update()
