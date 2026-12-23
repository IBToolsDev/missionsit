# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Meeting: a team meeting before, during or after a trip, with who came.

A new meeting lists the trip's team for attendance. A meeting can count toward a training requirement,
such as Team Training: when a team member has come to as many such meetings as the requirement asks
(Meetings to Attend, one when not set), their requirement is approved.
"""

import frappe
from frappe.model.document import Document
from frappe.query_builder.functions import Count
from frappe.utils import get_datetime

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip, check_trip_in_reach

PARTICIPANT = "Mit Trips Participant"
ON_TEAM = ("Accepted", "Confirmed", "Completed")


class MitTripsMeeting(Document):
	"""A team meeting before, during or after a trip."""

	def validate(self):
		check_trip_in_reach(self.trip)
		if self.ends_on and self.starts_on and get_datetime(self.ends_on) < get_datetime(self.starts_on):
			frappe.throw(frappe._("The meeting must end after it starts."))
		if self.is_new() and not self.get("attendance"):
			self.add_team()
		check_on_trip([row.participant for row in self.get("attendance") or []], self.trip)

	def on_update(self):
		if self.requirement and self.status != "Cancelled":
			approve_training(self.trip, self.requirement)

	def add_team(self) -> None:
		"""List the trip's team for attendance."""
		# Frappe fetches linked values before validate, so the name is copied here.
		for person in frappe.get_all(
			PARTICIPANT,
			filters={"trip": self.trip, "status": ["in", ON_TEAM]},
			fields=["name", "full_name"],
			order_by="full_name asc",
		):
			self.append(
				"attendance", {"participant": person.name, "full_name": person.full_name, "attended": 0}
			)


def get_meetings_attended(trip: str, requirement: str) -> dict[str, int]:
	"""How many of *trip*'s meetings that count toward *requirement* each participant came to."""
	meeting = frappe.qb.DocType("Mit Trips Meeting")
	row = frappe.qb.DocType("Mit Trips Meeting Attendance")
	found = (
		frappe.qb.from_(row)
		.join(meeting)
		.on(meeting.name == row.parent)
		.select(row.participant, Count("*"))
		.where(
			(meeting.trip == trip)
			& (meeting.requirement == requirement)
			& (meeting.status != "Cancelled")
			& (row.parenttype == "Mit Trips Meeting")
			& (row.attended == 1)
		)
		.groupby(row.participant)
		.run()
	)
	return dict(found)


def approve_training(trip: str, requirement: str) -> list[str]:
	"""Approve *requirement* for each participant on *trip* who came to enough meetings. Returns who."""
	needed = frappe.db.get_value("Mit Trips Requirement", requirement, "meetings_needed") or 1
	approved = []
	for participant, count in get_meetings_attended(trip, requirement).items():
		if count < needed:
			continue
		doc = frappe.get_doc(PARTICIPANT, participant)
		rows = [
			r
			for r in doc.get("requirements") or []
			if r.requirement == requirement and r.status in ("Missing", "Submitted")
		]
		for r in rows:
			r.status = "Approved"
		if rows:
			doc.save(ignore_permissions=True)
			approved.append(participant)
	return approved
