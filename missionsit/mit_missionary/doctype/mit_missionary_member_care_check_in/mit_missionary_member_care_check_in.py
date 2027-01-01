# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Member care check-in records in the Missionary module. They are private: a Missionary reads only the
check-ins they wrote, the Member Care role reads those of the organizations it serves, and an Organization Admin
reads none."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitMissionaryMemberCareCheckin(Document):
	"""Member Care Check-in: how a missionary is doing in spirit, family, health and ministry load."""

	def validate(self):
		self.is_in_crisis = int(
			"In Crisis" in (self.spiritual, self.family, self.health) or self.ministry_load == "Overwhelming"
		)
		if self.next_check_in_date and getdate(self.next_check_in_date) < getdate(self.check_in_date):
			frappe.throw(_("The Next Check-in Date must be after the Check-in Date."))

	def on_update(self):
		mark_latest(self.missionary)
		before = self.get_doc_before_save()
		if before and before.missionary != self.missionary:
			mark_latest(before.missionary)

	def after_delete(self):
		mark_latest(self.missionary)


def mark_latest(missionary: str) -> None:
	"""Mark every check-in of *missionary* but the latest as having a later one. Only the latest can be
	overdue or in crisis."""
	names = frappe.get_all(
		"Mit Missionary Member Care Check-in",
		filters={"missionary": missionary},
		fields=["name", "has_later_check_in"],
		order_by="check_in_date desc, creation desc",
	)
	for position, row in enumerate(names):
		has_later = 1 if position else 0
		if row.has_later_check_in != has_later:
			frappe.db.set_value(
				"Mit Missionary Member Care Check-in",
				row.name,
				"has_later_check_in",
				has_later,
				update_modified=False,
			)
