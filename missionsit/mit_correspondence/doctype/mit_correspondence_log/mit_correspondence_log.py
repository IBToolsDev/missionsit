# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Correspondence Log: one letter, email, call, visit or card sent to or received from a supporter or a
church.

Entries come from the desk, from a Gift Thank You marked Thanked and from a Postal Mailing marked sent. An
entry belongs to its missionary: a Missionary's own, or else the supporter's (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import check_contact_in_reach, missionary_for


class MitCorrespondenceLog(Document):
	"""One piece of correspondence."""

	def before_validate(self):
		if not self.missionary:
			self.missionary = missionary_for(frappe.session.user) or (
				self.supporter and frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")
			)

	def validate(self):
		own = missionary_for(frappe.session.user)
		if own is not None and not self.flags.ignore_permissions and self.missionary != own:
			frappe.throw(_("Log only your own correspondence."), frappe.PermissionError)
		before = self.get_doc_before_save()
		if self.supporter and (not before or before.supporter != self.supporter):
			check_contact_in_reach(self.missionary, self.supporter)
