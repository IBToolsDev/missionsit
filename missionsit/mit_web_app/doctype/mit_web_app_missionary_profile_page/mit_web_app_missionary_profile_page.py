# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import UNLIMITED_ROLES, is_new, missionary_for


class MitWebAppMissionaryProfilePage(Document):
	pass


def get_permission_query_conditions(user=None):
	"""Admins read every profile page, and a missionary reads their own. Everyone else who signs in lists the
	published ones, as the web app shows them."""
	user = user or frappe.session.user
	if set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
		return ""
	table = "`tabMit Web App Missionary Profile Page`"
	rules = [f"{table}.`is_published` = 1", f"{table}.`owner` = {frappe.db.escape(user)}"]
	if missionary := missionary_for(user):
		rules.append(f"{table}.`missionary` = {frappe.db.escape(missionary)}")
	return f"({' or '.join(rules)})"


def has_permission(doc, ptype=None, user=None):
	"""Only admins and the page's own missionary open it: its history shows what was not published."""
	user = user or frappe.session.user
	if set(UNLIMITED_ROLES) & set(frappe.get_roles(user)):
		return True
	missionary = missionary_for(user)
	return is_new(doc, ptype) or doc.owner == user or bool(missionary and doc.missionary == missionary)
