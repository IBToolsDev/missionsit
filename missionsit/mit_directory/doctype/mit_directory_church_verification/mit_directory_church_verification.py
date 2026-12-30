# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	get_permission_query_conditions as church_conditions,
)
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	has_full_directory_access,
	is_member_of,
	own_church_names,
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
	"""A verification is as closed as its church, and open to the person who recorded it."""
	user = user or frappe.session.user
	churches = church_conditions(user)
	if not churches:
		return ""
	table = "`tabMit Directory Church Verification`"
	return (
		f"({table}.`owner` = {frappe.db.escape(user)} or {table}.`church` in "
		f"(select `name` from `tabMit Directory Church` where {churches}))"
	)


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. A new verification is checked in validate, which names the reason."""
	user = user or frappe.session.user
	if doc.is_new() or doc.owner == user or has_full_directory_access(user):
		return True
	return is_member_of(user, doc.church)
