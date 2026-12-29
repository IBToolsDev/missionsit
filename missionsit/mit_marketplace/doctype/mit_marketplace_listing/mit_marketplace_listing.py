# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_review.mit_marketplace_review import get_rating


class MitMarketplaceListing(Document):
	def validate(self):
		self.update(get_rating(self.name))
