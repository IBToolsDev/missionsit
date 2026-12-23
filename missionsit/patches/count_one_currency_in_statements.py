# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out the totals of claims, agency statements and draft giving statements in one currency.

They added amounts in different currencies as if they were one. Each now counts the records in its own
currency and says how many it leaves out. A giving statement that was sent keeps what it was sent with, and a
paid claim keeps the amount that was paid.
"""

import frappe

STATEMENT = "Mit Stewardship Giving Statement"
AGENCY_STATEMENT = "Mit Stewardship Agency Statement"
CLAIM = "Mit Stewardship Reimbursement"


def execute():
	for name in frappe.get_all(CLAIM, pluck="name"):
		doc = frappe.get_doc(CLAIM, name)
		for row in doc.expenses:
			row.currency = frappe.db.get_value("Mit Stewardship Expense", row.expense, "currency")
		doc.set_total()
		save(doc)
	for name in frappe.get_all(AGENCY_STATEMENT, pluck="name"):
		doc = frappe.get_doc(AGENCY_STATEMENT, name)
		doc.compare_with_gifts()
		save(doc)
	for name in frappe.get_all(STATEMENT, filters={"status": ["!=", "Sent"]}, pluck="name"):
		doc = frappe.get_doc(STATEMENT, name)
		doc.validate()
		save(doc)


def save(doc) -> None:
	"""Store *doc* and its rows without its hooks and with its old modified time."""
	doc.db_update()
	doc.update_children()
