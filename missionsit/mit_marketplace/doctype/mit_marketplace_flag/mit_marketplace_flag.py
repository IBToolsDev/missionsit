# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Flag: a report that a listing is closed, wrong or unsafe.

Anyone signed in can flag a listing; they read their own flags, and an admin checks each one.
"""

from frappe.model.document import Document


class MitMarketplaceFlag(Document):
	"""A report that a listing is closed, wrong or unsafe."""
