# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Response: an answer to a missionary's need from a church, agency or supporter.

Its missionary comes from the need, so the missionary reads the answers to their own needs; the church or
agency that answered reads its own. Accepting a response marks the need Met.
"""

import frappe
from frappe.model.document import Document

NEED = "Mit Marketplace Need"


class MitMarketplaceResponse(Document):
	"""An answer to a missionary's need."""

	def before_validate(self):
		if self.need:
			self.missionary = frappe.db.get_value(NEED, self.need, "missionary")

	def on_update(self):
		if self.status == "Accepted" and frappe.db.get_value(NEED, self.need, "status") == "Open":
			frappe.db.set_value(NEED, self.need, "status", "Met")
