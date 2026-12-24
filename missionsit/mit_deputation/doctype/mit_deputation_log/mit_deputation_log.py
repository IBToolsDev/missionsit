# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Deputation Log: a missionary's own record of each conversation with a church, and of each trip's miles
and travel costs.

A log is one of two types, each with its own tab. A Contact log holds who you spoke to at a church, what
they said and what to do next; one tied to a Meeting Request moves that request's last-contacted date
along. A Travel log holds the miles driven or a travel cost, for taxes and the reports a sending board asks
for; a mileage entry works out its amount from the miles and the rate per mile. Only the missionary and
their admins see their logs.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from missionsit.mit_deputation import permissions

LOG = "Mit Deputation Log"
REQUEST = "Mit Deputation Meeting Request"
VISIT = "Mit Deputation Church Visit"
CONTACT_FIELDS = (
	"direction",
	"contact_method",
	"contact_name",
	"contact_role",
	"meeting_request",
	"next_step",
	"next_step_date",
)
TRAVEL_FIELDS = (
	"expense_type",
	"church_visit",
	"schedule",
	"route_plan",
	"from_place",
	"to_place",
	"miles",
	"mileage_rate",
	"amount",
	"reimbursed",
	"reimbursed_by",
	"receipt",
)


# What a contact log needs; mandatory_depends_on asks for it in the form, but the server does not check it.
# A travel log always has an expense type, because a Select falls back to its first option.
REQUIRED = {"Contact": ("church", "summary")}


class MitDeputationLog(Document):
	"""One conversation with a church, or one trip's miles or travel cost."""

	def validate(self):
		permissions.set_own_missionary(self)
		# Clear the other type's fields, so a log changed from one type to the other keeps no stale values.
		for field in TRAVEL_FIELDS if self.log_type == "Contact" else CONTACT_FIELDS:
			self.set(field, None)
		if self.log_type == "Contact":
			self.validate_contact()
		else:
			self.validate_travel()
		missing = [
			self.meta.get_label(field) for field in REQUIRED.get(self.log_type, ()) if not self.get(field)
		]
		if missing:
			frappe.throw(
				_("A {0} log needs {1}.").format(_(self.log_type), ", ".join(_(label) for label in missing)),
				frappe.MandatoryError,
			)

	def validate_contact(self) -> None:
		if self.meeting_request and not self.church:
			self.church = frappe.db.get_value(REQUEST, self.meeting_request, "church")

	def validate_travel(self) -> None:
		if self.church_visit and not self.schedule:
			self.schedule = frappe.db.get_value(VISIT, self.church_visit, "schedule")
		if self.expense_type == "Mileage" and flt(self.miles) and flt(self.mileage_rate):
			self.amount = round(flt(self.miles) * flt(self.mileage_rate), 2)
		if not self.reimbursed:
			self.reimbursed_by = None
		if self.expense_type != "Mileage":
			self.miles = self.mileage_rate = 0
		before = self.get_doc_before_save()
		# A summary that was made here follows the log; one that somebody wrote stays.
		if not self.summary or (before and self.summary == get_travel_summary(before)):
			self.summary = get_travel_summary(self)

	def on_update(self):
		if not (self.log_type == "Contact" and self.meeting_request and self.log_date):
			return
		last = frappe.db.get_value(REQUEST, self.meeting_request, "last_contacted")
		if not last or getdate(last) < getdate(self.log_date):
			frappe.db.set_value(REQUEST, self.meeting_request, "last_contacted", self.log_date)


def get_travel_summary(log) -> str:
	"""The summary of a travel log that has none of its own, such as "Mileage: Dayton to Akron"."""
	if log.from_place and log.to_place:
		places = _("{0} to {1}").format(log.from_place, log.to_place)
	else:
		places = log.from_place or log.to_place
	return ": ".join(filter(None, [_(log.expense_type or "Travel"), places]))


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions(LOG, user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
