# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out support goals again, counting only the pledges in each goal's currency.

A goal added pledges in every currency together. One that such a pledge had filled becomes Active again.
"""

import frappe

from missionsit.mit_deputation.doctype.mit_deputation_support_goal.mit_deputation_support_goal import (
	pledge_progress,
)

GOAL = "Mit Deputation Support Goal"


def execute():
	for name in frappe.get_all(GOAL, filters={"status": ["in", ["Active", "Reached"]]}, pluck="name"):
		goal = frappe.get_doc(GOAL, name)
		goal.work_out_progress()
		if goal.status == "Reached" and goal.pledged_monthly < goal.monthly_goal:
			# One that somebody marked as reached themselves stays so.
			if pledge_progress(goal.missionary, goal.currency)["left_out"]:
				goal.status = "Active"
		goal.db_update()
