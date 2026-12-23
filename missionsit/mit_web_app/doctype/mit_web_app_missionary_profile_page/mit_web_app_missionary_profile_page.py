# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from missionsit.missionary_scope import ADMIN_ROLES, has_own_permission, is_new, own_conditions

PAGE = "Mit Web App Missionary Profile Page"


class MitWebAppMissionaryProfilePage(Document):
	pass


def get_permission_query_conditions(user=None):
	"""Admins and missionaries read the pages of the missionaries in their reach. Everyone who signs in, but
	is no admin, also lists the published ones, as the web app shows them."""
	user = user or frappe.session.user
	in_reach = own_conditions(user, PAGE)
	if set(ADMIN_ROLES) & set(frappe.get_roles(user)):
		return in_reach
	published = f"`tab{PAGE}`.`is_published` = 1"
	return f"({published} or {in_reach})" if in_reach else published


def has_permission(doc, ptype=None, user=None):
	"""Only admins and the page's own missionary open it: its history shows what was not published."""
	roles = frappe.get_roles(user or frappe.session.user)
	if {"Missionary", *ADMIN_ROLES} & set(roles):
		return has_own_permission(doc, ptype, user)
	return is_new(doc, ptype)
