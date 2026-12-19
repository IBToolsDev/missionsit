# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Classified: household goods missionaries give, sell or want from each other.

Only missionaries and admins read classifieds; only the missionary who posted one changes it. A price
is kept only for something for sale.
"""

from frappe.model.document import Document


class MitMarketplaceClassified(Document):
	"""Household goods missionaries give, sell or want from each other."""

	def validate(self):
		if self.kind != "For Sale":
			self.price = None
