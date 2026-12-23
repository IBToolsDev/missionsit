# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Response: an answer to a missionary's need from a church, agency or supporter.

Its missionary comes from the need, so the missionary reads the answers to their own needs; the church or
agency that answered reads its own. Only the need's missionary accepts or declines one. An accepted response
marks the need Met, and the need opens again when no accepted response is left.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import is_in_reach
from missionsit.mit_marketplace.permissions import is_admin_of, is_record_missionary

NEED = "Mit Marketplace Need"


class MitMarketplaceResponse(Document):
	"""An answer to a missionary's need."""

	def before_validate(self):
		if self.need:
			self.missionary = frappe.db.get_value(NEED, self.need, "missionary")

	def validate(self):
		# Everybody reads the needs, but a missionary answers for their own, and an admin for their missionaries.
		if not self.flags.ignore_permissions and not is_in_reach(self.missionary):
			frappe.throw(
				_("{0} {1} belongs to another missionary.").format(_(NEED), self.need), frappe.PermissionError
			)
		self.check_who_decides()

	def check_who_decides(self) -> None:
		"""Let only the need's missionary accept or decline. An answer holds for the need it was given for."""
		before = self.get_doc_before_save()
		decided = self.status in ("Accepted", "Declined") and (
			not before or (before.status, before.need) != (self.status, self.need)
		)
		if decided and not (self.flags.ignore_permissions or is_record_missionary(self) or is_admin_of(self)):
			frappe.throw(
				_("Only the missionary who posted the need accepts or declines it."), frappe.PermissionError
			)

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
