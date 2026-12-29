# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Work out again every total that a record keeps of its gifts, expenses, decisions and reviews.

A gift that was changed, moved or deleted, or a form that was open while others came in, could leave an old
total behind, and a trip had no Spent So Far for expenses from before the field existed. The records now keep
their totals right when they are saved. This corrects those saved before, and the thank-yous that still wait
for a gift that was corrected. A total leaves out amounts in other currencies
(missionsit.module_home.sum_in_currency).
"""

import frappe
from frappe.query_builder.functions import Coalesce

from missionsit.mit_marketplace.doctype.mit_marketplace_review.mit_marketplace_review import (
	update_listing_rating,
)
from missionsit.mit_outreach.doctype.mit_outreach_decision.mit_outreach_decision import (
	update_decision_count,
)
from missionsit.mit_stewardship.ledger import refresh_balances
from missionsit.mit_web_app.doctype.mit_web_app_fundraiser.mit_web_app_fundraiser import refresh_raised

THANKS = "Mit Correspondence Gift Thank You"
DONATION = "Mit Stewardship Donation"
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
	for name in frappe.get_all("Mit Web App Fundraiser", pluck="name"):
		refresh_raised(name)
	for name in frappe.get_all("Mit Outreach Campaign", pluck="name"):
		update_decision_count(name)
	reviewed = frappe.get_all("Mit Marketplace Review", pluck="listing", distinct=True)
	for name in {*reviewed, *frappe.get_all(LISTING, filters={"review_count": [">", 0]}, pluck="name")}:
		update_listing_rating(name)
	for name in get_outdated_thanks():
		doc = frappe.get_doc(THANKS, name)
		doc.before_validate()
		doc.db_update()


def get_outdated_thanks() -> list[str]:
	"""The thank-yous still to send whose supporter, missionary, amount or currency is not the gift's."""
	thanks, gift = frappe.qb.DocType(THANKS), frappe.qb.DocType(DONATION)
	return (
		frappe.qb.from_(thanks)
		.join(gift)
		.on(gift.name == thanks.donation)
		.select(thanks.name)
		.where(thanks.status == "To Thank")
		.where(
			(thanks.supporter != gift.supporter)
			| (thanks.amount != gift.amount)
			| (Coalesce(thanks.currency, "") != Coalesce(gift.currency, ""))
			| (Coalesce(thanks.missionary, "") != Coalesce(gift.missionary, ""))
		)
	).run(pluck=True)
