# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Good: donated goods for missionaries to claim, such as books, clothes or supplies.

Every member reads them; the person who posted one changes it. A missionary claims one with a Request.
"""

from frappe.model.document import Document


class MitMarketplaceGood(Document):
	"""Donated goods for missionaries to claim."""
