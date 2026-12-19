# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Alert: a saved search for listings a missionary wants.

It keeps the type and place to watch for; See matching listings on its form opens the Active listings
that match. A missionary reads only their own alerts.
"""

from frappe.model.document import Document


class MitMarketplaceAlert(Document):
	"""A saved search for listings a missionary wants."""
