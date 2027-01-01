# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Marketplace Settings: when a listing, request, need or voucher shows on the Marketplace home.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsMarketplaceSettings(Document):
	"""The Marketplace module's settings."""
