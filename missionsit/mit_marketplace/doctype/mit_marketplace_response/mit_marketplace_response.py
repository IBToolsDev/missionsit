# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Response: an answer to a missionary's need from a church, agency or supporter.

Its missionary comes from the need, so the missionary reads the answers to their own needs; the church or
agency that answered reads its own. Accepting a response marks the need Met, and
the need opens again when no accepted response is left.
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
		before = self.get_doc_before_save()
		if before and before.status == "Accepted" and (self.status != "Accepted" or before.need != self.need):
			reopen_need(before.need)
		if self.status == "Accepted" and frappe.db.get_value(NEED, self.need, "status") == "Open":
			frappe.db.set_value(NEED, self.need, "status", "Met")

	def after_delete(self):
		if self.status == "Accepted":
			reopen_need(self.need)


def reopen_need(need: str) -> None:
	"""Open a Met need again when no accepted response to it is left. A Closed need stays closed."""
	if frappe.db.exists("Mit Marketplace Response", {"need": need, "status": "Accepted"}):
		return
	if frappe.db.get_value(NEED, need, "status") == "Met":
		frappe.db.set_value(NEED, need, "status", "Open")
