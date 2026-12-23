# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Take away the Pledges Committed card.

It added monthly, quarterly, yearly and one-time pledges as if they were the same. The support figure and the
Pledges trend of the Overview count each pledge by the month.
"""

import frappe

CARD = "Pledges Committed"


def execute():
	# A workspace or dashboard that still names a deleted card does not open.
	frappe.db.delete("Workspace Number Card", {"number_card_name": CARD})
	frappe.db.delete("Number Card Link", {"card": CARD})
	frappe.delete_doc("Number Card", CARD, force=True, ignore_missing=True, ignore_permissions=True)
