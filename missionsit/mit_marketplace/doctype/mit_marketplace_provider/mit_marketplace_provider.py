# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Provider: a church, agency, business or person who offers resources to missionaries.

Listings, goods, events, volunteers and vouchers can name their provider, so its contact is kept once.
"""

from frappe.model.document import Document


class MitMarketplaceProvider(Document):
	"""A church, agency, business or person who offers resources."""
