# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import ADMIN_ROLES, has_own_permission, is_new, own_conditions
from missionsit.mit_web_app.doctype.mit_web_app_page.mit_web_app_page import clean_slug, suggest_slug

PAGE = "Mit Web App Missionary Profile Page"


class MitWebAppMissionaryProfilePage(Document):
	def validate(self):
		# Only when it changes: printed links may use an older address, whatever it looks like.
		if self.is_new() or self.has_value_changed("route"):
			self.set_route()

	def set_route(self) -> None:
		"""Give the profile a web address of its own: the one that was typed, else one from the page title."""
		routes = frappe.get_all(PAGE, filters={"name": ["!=", self.name or ""]}, pluck="route")
		taken = {get_slug(route) for route in routes if route}
		if self.route:
			self.route = clean_slug(self.route, self.meta.get_label("route"))
			if self.route in taken:
				frappe.throw(
					_("{0} is already the web address of another profile. Choose another one.").format(
						self.route
					)
				)
			return
		slug = suggest_slug(self.page_title)
		number = 1
		self.route = slug
		while slug and self.route in taken:
			number += 1
			self.route = f"{slug}-{number}"


def get_slug(route: str) -> str:
	"""The part of *route* that a profile's web address ends with."""
	return route.strip("/").split("/")[-1]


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
