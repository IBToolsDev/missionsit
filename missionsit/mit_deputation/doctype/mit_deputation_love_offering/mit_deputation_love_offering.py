# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Love Offering: what a church gives at a visit, apart from monthly support.

Linking the offering to its visit, and to the pledge the church made afterwards, shows which
visits turned into monthly support: the churches worth going back to.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_deputation import permissions


class MitDeputationLoveOffering(Document):
	"""A love offering or honorarium from one church."""

	def validate(self):
		if self.church_visit:
			visit = frappe.db.get_value(
				"Mit Deputation Church Visit",
				self.church_visit,
				["church", "church_name", "missionary"],
				as_dict=True,
			)
			if visit:
				if not self.church:
					# Frappe has fetched the names already, so the church's comes from the visit too.
					self.church, self.church_name = visit.church, visit.church_name
				self.missionary = self.missionary or visit.missionary
		permissions.set_own_missionary(self)
		if self.amount is not None and self.amount < 0:
			frappe.throw(_("An offering cannot be less than zero."))


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions("Mit Deputation Love Offering", user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
