# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Response: an answer to a missionary's need from a church, agency or supporter.

Its missionary comes from the need, so the missionary reads the answers to their own needs; the church or
agency that answered reads its own. Only the need's missionary or an admin accepts or declines one. Accepting
a response marks the need Met, and the need opens again when no accepted response is left.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import UNLIMITED_ROLES

NEED = "Mit Marketplace Need"


class MitMarketplaceResponse(Document):
	"""An answer to a missionary's need."""

	def before_validate(self):
		if self.need:
			self.missionary = frappe.db.get_value(NEED, self.need, "missionary")

	def validate(self):
		self.check_who_decides()

	def check_who_decides(self) -> None:
		"""Let only the need's missionary or an admin accept or decline. A decision holds for the need it was
		made for."""
		user = frappe.session.user
		if self.flags.ignore_permissions or set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
			return
		before = self.get_doc_before_save()
		if self.status not in ("Accepted", "Declined") or (
			before and (before.status, before.need) == (self.status, self.need)
		):
			return
		if user != frappe.db.get_value("Mit Directory Missionaries", self.missionary, "user"):
			frappe.throw(
				_("Only the missionary who posted the need or an admin can accept or decline an offer."),
				frappe.PermissionError,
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
