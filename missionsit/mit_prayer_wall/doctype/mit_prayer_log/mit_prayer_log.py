# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Log: one time someone prayed for a prayer request, and who, when known.

A log comes from the "I prayed" button on the Prayer Wall, from a prayer team member who answers an Urgent
Prayer Alert, or from the desk. Each log adds one to the request's prayer count, and deleting it takes one
away. Taps from before the log existed are in the count with no log. The log belongs to the missionary whose request it is (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import missionary_for

REQUEST = "Mit Prayer Request"


class MitPrayerLog(Document):
	"""One prayer for one request."""

	def before_validate(self):
		self.missionary = frappe.db.get_value(REQUEST, self.prayer_request, "missionary")
		if self.user and not self.prayed_by_name:
			self.prayed_by_name = frappe.db.get_value("User", self.user, "full_name")

	def validate(self):
		own = missionary_for(frappe.session.user)
		if own is not None and not self.flags.ignore_permissions and self.missionary != own:
			frappe.throw(_("Log prayer only for your own prayer requests."), frappe.PermissionError)

	def after_insert(self):
		_change_count(self.prayer_request, 1)

	def on_trash(self):
		_change_count(self.prayer_request, -1)


def _change_count(request: str, step: int) -> None:
	"""Add *step* to the prayer count of *request*, never below zero."""
	frappe.db.sql(
		f"update `tab{REQUEST}` set prayed_count = greatest(coalesce(prayed_count, 0) + %s, 0) where name = %s",
		(step, request),
	)
