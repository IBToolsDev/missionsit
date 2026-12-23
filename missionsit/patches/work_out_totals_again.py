# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out again every total that a record keeps of its gifts, expenses, decisions and reviews.

A form that was open while gifts or expenses came in put an old total back when it was saved, and a trip had no
Spent So Far for expenses from before the field existed. The records now work out their totals when they are
saved. This corrects those saved before. A total leaves out amounts in other currencies
(missionsit.module_home.sum_in_currency).
"""

import frappe

from missionsit.mit_marketplace.doctype.mit_marketplace_review.mit_marketplace_review import (
	update_listing_rating,
)
from missionsit.mit_outreach.doctype.mit_outreach_decision.mit_outreach_decision import (
	update_decision_count,
)
from missionsit.mit_stewardship.ledger import refresh_balances

LISTING = "Mit Marketplace Listing"


def execute():
	refresh_balances(frappe.get_all("Mit Stewardship Account", pluck="name"))
	for doctype, method in (
		("Mit Web App Campaign", "recalculate_amount_raised"),
		("Mit Trips Participant", "recalculate_amount_raised"),
		("Mit Trips", "refresh_spent"),
	):
		for name in frappe.get_all(doctype, pluck="name"):
			getattr(frappe.get_doc(doctype, name), method)()
	for name in frappe.get_all("Mit Outreach Campaign", pluck="name"):
		update_decision_count(name)
	reviewed = frappe.get_all("Mit Marketplace Review", pluck="listing", distinct=True)
	for name in {*reviewed, *frappe.get_all(LISTING, filters={"review_count": [">", 0]}, pluck="name")}:
		update_listing_rating(name)
