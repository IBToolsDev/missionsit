# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Letter: a newsletter or update letter sent to supporters."""

import frappe
from frappe.model.document import Document

from missionsit.shared_names import check_name_once


class MitCorrespondencePrayerLetter(Document):
	"""A newsletter or update letter sent to supporters."""

	def validate(self):
		check_name_once(self)
		if self.publish_on_web and not self.web_id:
			self.web_id = new_web_id()


def new_web_id() -> str:
	"""A letter's own public ID: random and unique (see renderer.new_web_id)."""
	from missionsit.mit_configs.editor import renderer

	return renderer.new_web_id()


def get_permission_query_conditions(user: str) -> str:
	"""Limit Missionary role users to prayer letters for their own missionary."""
	if "System Manager" in frappe.get_roles(user):
		return ""
	if "Missionary" not in frappe.get_roles(user):
		return ""
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	if not missionary:
		return "1=0"
	return f"`tabMit Correspondence Prayer Letter`.`missionary` = {frappe.db.escape(missionary)}"


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	"""Allow Missionary role only for records linked to their missionary."""
	if "System Manager" in frappe.get_roles(user):
		return True
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	return doc.missionary == missionary
