# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Church Contact Log: a missionary's own notes of each conversation with a church.

The directory's public notes are shared with every missionary; these are not. They hold who
you spoke to, what they said and what to do next, and only you and your admins see them. A note
tied to a Meeting Request moves that request's last-contacted date along.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import getdate

from missionsit.mit_deputation import permissions

REQUEST = "Mit Deputation Meeting Request"


class MitDeputationChurchContactLog(Document):
	"""One conversation with someone at a church."""

	def validate(self):
		permissions.set_own_missionary(self)
		if self.meeting_request and not self.church:
			self.church = frappe.db.get_value(REQUEST, self.meeting_request, "church")

	def on_update(self):
		if not (self.meeting_request and self.contact_date):
			return
		last = frappe.db.get_value(REQUEST, self.meeting_request, "last_contacted")
		if not last or getdate(last) < getdate(self.contact_date):
			frappe.db.set_value(REQUEST, self.meeting_request, "last_contacted", self.contact_date)


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions("Mit Deputation Church Contact Log", user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
