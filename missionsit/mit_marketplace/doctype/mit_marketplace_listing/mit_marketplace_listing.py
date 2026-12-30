# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from missionsit.mit_marketplace.doctype.mit_marketplace_review.mit_marketplace_review import get_rating


class MitMarketplaceListing(Document):
	def validate(self):
		self.update(get_rating(self.name))

	def save_version(self):
		"""Keep the fields that only admins read out of the history, which goes to every reader."""
		if before := self.get_doc_before_save():
			for df in self.meta.get("fields", {"permlevel": 1}):
				before.set(df.fieldname, self.get(df.fieldname))
		super().save_version()
