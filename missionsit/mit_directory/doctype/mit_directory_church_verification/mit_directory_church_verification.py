# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import reach_conditions
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	churches_for,
	has_full_directory_access,
	own_church_names,
)

VERIFICATION = "Mit Directory Church Verification"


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
	conditions = reach_conditions(f"`tab{VERIFICATION}`.`church`", churches_for(user))
	if conditions and "Missionary" in frappe.get_roles(user):
		return f"({conditions} or `tab{VERIFICATION}`.`owner` = {frappe.db.escape(user)})"
	return conditions


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. A new verification is checked in validate, which names the reason."""
	user = user or frappe.session.user
	churches = churches_for(user)
	if churches is None or doc.church in churches:
		return True
	return "Missionary" in frappe.get_roles(user) and (doc.is_new() or doc.owner == user)
