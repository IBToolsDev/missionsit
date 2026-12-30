# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import UNLIMITED_ROLES, is_new, missionary_for


class MitWebAppMissionaryProfilePage(Document):
	pass


def get_permission_query_conditions(user=None):
	"""Admins read every profile page, and a missionary reads their own. Visitors read the published ones in
	the web app, which does not use these rules."""
	user = user or frappe.session.user
	if set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
		return ""
	table = "`tabMit Web App Missionary Profile Page`"
	rules = [f"{table}.`owner` = {frappe.db.escape(user)}"]
	if missionary := missionary_for(user):
		rules.append(f"{table}.`missionary` = {frappe.db.escape(missionary)}")
	return f"({' or '.join(rules)})"


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list."""
	user = user or frappe.session.user
	if set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
		return True
	missionary = missionary_for(user)
	return is_new(doc, ptype) or doc.owner == user or bool(missionary and doc.missionary == missionary)
