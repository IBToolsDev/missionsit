# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Supporter: a person or family who partners with a missionary in prayer and giving."""

import frappe
from frappe import _
from frappe.model.document import Document


class MitContactsSupporter(Document):
	"""A person or family who partners with a missionary in prayer and giving."""

	def validate(self):
		if self.email:
			frappe.utils.validate_email_address(self.email, throw=True)
		if self.spouse_email:
			frappe.utils.validate_email_address(self.spouse_email, throw=True)
		if self.consent_email and not self.consent_email_date:
			self.consent_email_date = frappe.utils.today()
		self._check_referred_by()

	def _check_referred_by(self):
		"""Refuse the supporter as their own referrer, and a referrer of another missionary.

		A Missionary reads only their own supporters (missionsit.missionary_scope), so Referred By must
		not name a supporter of another missionary."""
		if not self.referred_by:
			return
		if self.referred_by == self.name:
			frappe.throw(_("A supporter cannot refer themselves."))
		if frappe.db.get_value(self.doctype, self.referred_by, "missionary") != self.missionary:
			frappe.throw(
				_("{0} {1} belongs to another missionary.").format(_(self.doctype), self.referred_by),
				frappe.PermissionError,
			)
