# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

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
