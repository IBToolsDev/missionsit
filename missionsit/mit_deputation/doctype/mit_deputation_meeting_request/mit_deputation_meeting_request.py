# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Meeting Request: reaching out to a church before a visit is booked.

Most deputation work happens before a visit exists: the call to the pastor, the email to the
missions chairman, the wait for an answer, the follow-up when none comes. A request keeps that
in one place, and when the church says yes, Book the visit turns it into a Church Visit.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, today

from missionsit.mit_deputation import permissions

VISIT = "Mit Deputation Church Visit"
OPEN_STATUSES = ("Contacted", "Awaiting Reply")


class MitDeputationMeetingRequest(Document):
	"""A request to visit a church, from first contact until it is booked or declined."""

	def validate(self):
		permissions.set_own_missionary(self)
		if (
			self.first_contacted
			and self.last_contacted
			and getdate(self.last_contacted) < getdate(self.first_contacted)
		):
			self.last_contacted = self.first_contacted
		if self.church_visit and is_cancelled(self.church_visit):
			self.reopen()
		if self.church_visit and self.status not in ("Declined", "No Response"):
			self.status = "Booked"
		if self.status not in OPEN_STATUSES:
			# Nothing left to chase.
			self.next_follow_up = None

	def reopen(self) -> None:
		"""The booked visit was cancelled, so the church is to be asked again."""
		self.church_visit = None
		if self.status == "Booked":
			self.status = "Awaiting Reply"
			self.next_follow_up = self.next_follow_up or add_days(today(), 7)


def is_cancelled(visit: str) -> bool:
	return frappe.db.get_value(VISIT, visit, "status") == "Cancelled"


@frappe.whitelist(methods=["POST"])
def book_visit(name: str) -> str:
	"""Turn an accepted request into a planned Church Visit, and link the two. Changes data."""
	request = frappe.get_doc("Mit Deputation Meeting Request", name)
	request.check_permission("write")
	if request.church_visit and not is_cancelled(request.church_visit):
		return request.church_visit
	if request.status == "Declined":
		frappe.throw(_("This church declined. Change the status first if they have said yes since."))
	visit = frappe.get_doc(
		{
			"doctype": VISIT,
			"church": request.church,
			"missionary": request.missionary,
			"visit_date": request.requested_date or today(),
			"visit_type": request.visit_type,
			"schedule": request.schedule,
			"status": "Planned",
		}
	).insert()
	request.church_visit = visit.name
	request.status = "Booked"
	request.save()
	return visit.name


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions("Mit Deputation Meeting Request", user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
