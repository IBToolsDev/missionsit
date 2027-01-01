# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Missionary: one missionary's own record, which every other missionsit record names as its missionary.

A Missionary user reads and changes only the record whose User is theirs, and may create it when they
have none yet. Staff read the missionaries of the organizations they serve, and System Managers read every
missionary (missionsit.reach).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import missionary_for
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import check_church_in_reach


class MitDirectoryMissionaries(Document):
	"""One missionary's own record."""

	def validate(self):
		self._keep_own_user()
		if self.has_value_changed("sending_church"):
			check_church_in_reach(self, "sending_church")

	def _keep_own_user(self):
		"""A Missionary cannot hand their record to another user."""
		if missionary_for(frappe.session.user) is None:
			return
		if self.user != frappe.session.user:
			frappe.throw(_("Your Missionary record must keep your own user."), frappe.PermissionError)
