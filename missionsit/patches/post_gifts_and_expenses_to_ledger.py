# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Post the gifts and expenses recorded before they posted their own General Ledger lines.

Each gift now posts an income line and each expense an expense line when it is saved
(missionsit.mit_stewardship.ledger). This patch posts the lines for those already recorded. Lines added by
hand before stay as they are.
"""

import frappe

from missionsit.mit_stewardship import ledger

POSTERS = {
	"Mit Stewardship Donation": ledger.post_donation,
	"Mit Stewardship Expense": ledger.post_expense,
}


def execute():
	for doctype, post in POSTERS.items():
		for name in frappe.get_all(doctype, pluck="name"):
			post(frappe.get_doc(doctype, name))
