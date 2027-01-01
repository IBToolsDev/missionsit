# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Wish List: a list of things a missionary needs, to share with supporters who want to give them.

A missionary reads only their own lists. It counts the items given of the items listed. It stays in the
desk for now; it is not on the public web profile.
"""

from frappe.model.document import Document


class MitMarketplaceWishList(Document):
	"""A list of things a missionary needs."""

	def validate(self):
		given = sum(1 for item in self.items if item.is_given)
		self.given_count = f"{given} / {len(self.items)}"
