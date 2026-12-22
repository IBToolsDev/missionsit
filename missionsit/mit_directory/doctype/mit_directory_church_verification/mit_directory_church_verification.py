# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	has_full_directory_access,
	own_church_names,
	reads_only_public,
)


class MitDirectoryChurchVerification(Document):
	def validate(self):
		# Verifying a church is contributing to the shared profiles:
		# limited to admins, approved missionaries, and a
		# missionary's own churches.
		user = frappe.session.user
		if user == "Administrator" or has_full_directory_access(user):
			return
		if self.church in own_church_names(user):
			return
		frappe.throw(_("Only approved missionaries can verify church information."))

	def after_insert(self):
		# A verification is a dated record, not just a timestamp
		# overwritten on the church: the church keeps the latest
		# verification's stamp, and this record stays as the audit
		# trail of who confirmed what, and when.
		if not self.church:
			return
		values = {
			"last_verified": self.verified_on,
			"verified_by": self.verified_by,
		}
		if self.outcome == "Closed":
			values["status"] = "Closed"
		elif self.outcome in ("Confirmed Active", "Details Changed", "Moved"):
			values["status"] = "Active"
		frappe.db.set_value("Mit Directory Church", self.church, values)


def get_permission_query_conditions(user=None):
	"""A verification is as closed as the full profile of its church, and names the person who recorded it.
	A missionary without access to the directory reads those of their own churches and their own ones."""
	user = user or frappe.session.user
	if has_full_directory_access(user):
		return ""
	if "Missionary" in frappe.get_roles(user):
		own = ", ".join(frappe.db.escape(name) for name in own_church_names(user)) or "''"
		return (
			f"(`tabMit Directory Church Verification`.`church` in ({own}) "
			f"or `tabMit Directory Church Verification`.`owner` = {frappe.db.escape(user)})"
		)
	# User Permissions scope church and agency accounts, as they do for the church.
	return "1=0" if reads_only_public(user) else ""


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. A new verification is checked in validate, which names the reason."""
	user = user or frappe.session.user
	if has_full_directory_access(user):
		return True
	if "Missionary" in frappe.get_roles(user):
		return doc.is_new() or doc.owner == user or doc.church in own_church_names(user)
	return not reads_only_public(user)
