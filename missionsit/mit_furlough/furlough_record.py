# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What every record of the time home shares: it belongs to one furlough, and to that furlough's missionary.

Housing, travel, checkups, debriefs and the other furlough lists each name a Furlough. Their missionary
always comes from it, so a missionary reads only the records of their own furloughs
(missionsit.missionary_scope), and cannot add a record to another missionary's furlough.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from missionsit.missionary_scope import missionary_for

FURLOUGH = "Mit Furlough"


class FurloughRecord(Document):
	"""A record of one furlough, under that furlough's missionary."""

	# (start field, end field) that must not run backwards; set by each list.
	date_range: tuple[str, str] | None = None

	def before_validate(self):
		if self.furlough:
			self.missionary = frappe.db.get_value(FURLOUGH, self.furlough, "missionary")

	def validate(self):
		self.check_furlough_in_reach()
		self.check_date_range()

	def check_furlough_in_reach(self) -> None:
		"""Refuse a Missionary a furlough that is not their own."""
		own = missionary_for(frappe.session.user)
		if own is not None and self.missionary != own:
			frappe.throw(_("Choose one of your own furloughs."), frappe.PermissionError)

	def check_date_range(self) -> None:
		"""Refuse an end before its start."""
		if not self.date_range:
			return
		start, end = self.date_range
		if self.get(start) and self.get(end) and getdate(self.get(end)) < getdate(self.get(start)):
			frappe.throw(
				_("{0} cannot be before {1}.").format(
					_(self.meta.get_label(end)), _(self.meta.get_label(start))
				)
			)
