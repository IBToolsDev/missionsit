# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Review: a missionary's review of a listing they used.

Every member reads reviews, as missionaries share church details to help each other; only the missionary
who wrote one changes it. Each review updates its listing's average rating and count of reviews.
"""

import frappe
from frappe.model.document import Document

LISTING = "Mit Marketplace Listing"


class MitMarketplaceReview(Document):
	"""A missionary's review of a listing they used."""

	def on_update(self):
		update_listing_rating(self.listing)
		before = self.get_doc_before_save()
		if before and before.listing != self.listing:
			update_listing_rating(before.listing)

	def on_trash(self):
		update_listing_rating(self.listing, leave_out=self.name)


def update_listing_rating(listing: str | None, leave_out: str | None = None) -> None:
	"""Set *listing*'s average rating and count from its reviews, without the review *leave_out*."""
	if not listing:
		return
	filters = {"listing": listing}
	if leave_out:
		filters["name"] = ["!=", leave_out]
	ratings = frappe.get_all("Mit Marketplace Review", filters=filters, pluck="rating")
	frappe.db.set_value(
		LISTING,
		listing,
		{
			"average_rating": round(sum(ratings) / len(ratings), 2) if ratings else 0,
			"review_count": len(ratings),
		},
		update_modified=False,
	)
