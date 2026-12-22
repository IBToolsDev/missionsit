# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A trip's emergency plan: what its team does in an emergency, and who to call.

The plan is a part of the trip (Mit Trips): the nearest hospital, the embassy, local emergency numbers, the
travel insurer, a meeting point, a way out and a phone tree. Its print format, Emergency Card, puts it on one
page with each team member's phone and emergency contact, their medical notes for those who may read them
(the Leaders Only fields of Mit Trips Participant), and the local contacts marked On the Emergency Card
(Mit Trips Local Contact). A trip leaving soon with a plan not marked Ready shows on the Trips home.
"""

import frappe
from frappe import _

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip

PARTICIPANT = "Mit Trips Participant"
LOCAL_CONTACT = "Mit Trips Local Contact"
ON_TEAM = ("Accepted", "Confirmed", "Completed")
READY_NEEDS = ("hospital_name", "hospital_phone", "ambulance_number", "meeting_point")
CONTACT_FIELDS = ["name", "full_name", "phone", "room"]
LEADERS_ONLY_FIELDS = [
	"emergency_contact_name",
	"emergency_contact_phone",
	"emergency_contact_relationship",
	"allergies",
	"medications",
	"medical_notes",
]


def check_emergency_plan(trip) -> None:
	"""Refuse a phone tree with people not on *trip*, or a plan marked Ready with its key parts empty."""
	rows = trip.get("phone_tree") or []
	check_on_trip([r.caller for r in rows] + [r.calls for r in rows], trip.name)
	if any(r.caller == r.calls for r in rows):
		frappe.throw(_("A caller cannot call themselves in the phone tree."))
	if trip.emergency_status == "Ready":
		missing = [trip.meta.get_label(field) for field in READY_NEEDS if not trip.get(field)]
		if missing:
			frappe.throw(_("Fill in {0} before marking the emergency plan Ready.").format(", ".join(missing)))


def get_team_contacts(trip: str) -> list[dict]:
	"""*trip*'s team, with emergency contacts and medical notes only for a reader allowed them."""
	fields = list(CONTACT_FIELDS)
	if 1 in frappe.get_meta(PARTICIPANT).get_permlevel_access("read"):
		fields += LEADERS_ONLY_FIELDS
	return frappe.get_list(
		PARTICIPANT,
		filters={"trip": trip, "status": ["in", ON_TEAM]},
		fields=fields,
		order_by="full_name asc",
	)


def get_local_contacts(trip: str) -> list[dict]:
	"""*trip*'s local contacts marked On the Emergency Card, that the reader may see."""
	return frappe.get_list(
		LOCAL_CONTACT,
		filters={"trip": trip, "on_emergency_card": 1},
		fields=["full_name", "contact_role", "phone", "has_whatsapp", "languages"],
		order_by="contact_role asc, full_name asc",
	)
