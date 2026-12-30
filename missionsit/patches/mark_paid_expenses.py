# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mark each expense on a paid claim Reimbursed: saving or deleting a refused claim for the same expense had
set it back to Recorded."""

import frappe

from missionsit.mit_stewardship.doctype.mit_stewardship_reimbursement.mit_stewardship_reimbursement import (
	CLAIM_ROW,
	mark_expenses,
)


def execute():
	paid = frappe.get_all("Mit Stewardship Reimbursement", filters={"status": "Paid"}, pluck="name")
	mark_expenses(frappe.get_all(CLAIM_ROW, filters={"parent": ["in", paid]}, fields=["expense"]))
