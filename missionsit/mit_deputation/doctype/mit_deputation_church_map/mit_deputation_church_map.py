# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Church Map: the Church Directory on a map, for missionaries seeking support.

The map is a Single: its form only draws the map (see mit_deputation_church_map.js), and its
filters are never saved. The same pins feed the map on the Deputation desk home and on the
Member Portal's Deputation page. Each pin opens that church's profile in the directory.

The pins carry what missionaries have gathered from each church (who the pastor is, whether
the profile has been verified, the accommodations it offers a visitor), so the map is open only
to admins and to missionaries who are raising support and whose Directory Access Request an
admin has approved. The church profiles behind the pins keep their own permission checks.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.missionary_scope import ADMIN_ROLES
from missionsit.mit_directory.api import get_missionary_map
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	has_full_directory_access,
)
from missionsit.mit_directory.resources import get_resource_pins

CHURCH = "Mit Directory Church"
VISIT = "Mit Deputation Church Visit"
MISSIONARY = "Mit Directory Missionaries"

# A missionary is seeking support while on deputation, or while their support model raises it
# from churches (Deputation, or Blended with tentmaking).
SEEKING_STATUSES = {"Deputation"}
SEEKING_SUPPORT_MODELS = {"Deputation", "Blended"}

# Each drop-down on the map is a layer of its own, and None leaves it off. Show pins churches,
# My Visits the reader's visits, Accommodation the churches that offer one, and Resources the places
# of one resource list.
NONE = "None"
VIEWS = {"All", "Verified", "Unverified", "Active"}
VISITS = {
	"All": {"planned", "visited"},
	"Not Visited": {"none"},
	"Planned": {"planned"},
	"Visited": {"visited"},
}
ACCOMMODATIONS = {"Prophet's Chamber", "RV Space", "Room", "Member Home", "Other"}


class MitDeputationChurchMap(Document):
	"""The Church Directory on a map. Nothing on it is saved: the form only draws the map."""

	def validate(self):
		# The filters are each reader's own choice of what to show; a Single would share them.
		self.view = "All"
		self.accommodation = NONE
		self.resources = NONE
		self.visits = NONE


def is_seeking_support(user: str) -> bool:
	"""Whether *user* is a missionary who is raising support from churches."""
	missionary = frappe.db.get_value(MISSIONARY, {"user": user}, ["status", "support_model"], as_dict=True)
	if not missionary:
		return False
	return missionary.status in SEEKING_STATUSES or missionary.support_model in SEEKING_SUPPORT_MODELS


def map_access(user: str | None = None) -> str:
	"""Why *user* may or may not see the church map.

	"ok": an admin, or a missionary seeking support with approved directory access.
	"needs_access": a missionary seeking support who has not yet been approved.
	"not_for_you": anyone else; the map stays out of their way.
	"""
	user = user or frappe.session.user
	if user == "Guest":
		return "not_for_you"
	if set(ADMIN_ROLES) & set(frappe.get_roles(user)):
		return "ok"
	if not is_seeking_support(user):
		return "not_for_you"
	return "ok" if has_full_directory_access(user) else "needs_access"


@frappe.whitelist(methods=["GET"])
def get_church_map(
	view: str = "All", accommodation: str = NONE, visits: str = NONE, resources: str = NONE
) -> dict:
	"""The deputation map's layers: one list of pins for each drop-down that is not None.

	"show" is the churches *view* names, "visits" the churches the reader has visited or planned to
	as *visits* names, and "accommodation" the churches that offer *accommodation*. Each church pin
	carries the reader's latest visit. "resources" is the places of the *resources* list (Camping RV,
	Spring Water or Food Pantries), each with its own location, as they are not at a church.

	Returns {"access": "ok", "layers": {...}} for those the map is for. Otherwise only
	{"access": ...} and no pins, so the page can say why (or show nothing at all).
	"""
	access = map_access()
	if access != "ok":
		return {
			"access": access,
			"message": _(
				"The church map is for missionaries raising support. Ask an admin to approve "
				"your Directory Access Request to see it."
			)
			if access == "needs_access"
			else None,
		}

	churches = []
	if view in VIEWS or visits in VISITS or accommodation in ACCOMMODATIONS:
		churches = get_missionary_map("all")["churches"]
		latest = _my_visits()
		for church in churches:
			visit = latest.get(church.get("id"))
			church["visit"] = visit
			church["visit_state"] = _visit_state(visit)
			church["last_verified"] = str(church["last_verified"]) if church.get("last_verified") else None

	return {
		"access": access,
		"profile_doctype": CHURCH,
		"layers": {
			"show": [c for c in churches if _in_view(c, view)],
			"visits": [c for c in churches if c["visit_state"] in VISITS.get(visits, ())],
			"accommodation": [c for c in churches if accommodation in (c.get("accommodations") or [])],
			"resources": get_resource_pins(resources),
		},
	}


def _in_view(church: dict, view: str) -> bool:
	"""Whether *church* belongs on the Show layer for *view*."""
	if view == "All":
		return True
	if view == "Verified":
		return bool(church.get("last_verified"))
	if view == "Unverified":
		return not church.get("last_verified")
	return view == "Active" and church.get("status") == "Active"


def _my_visits() -> dict:
	"""Each church's latest visit that the reader may see, newest first.

	A missionary sees only their own visits (the Church Visit permission query); an admin sees those
	of the missionaries in their reach, which shows where the organization has already been."""
	latest = {}
	for visit in frappe.get_list(
		VISIT,
		filters={"church": ["is", "set"], "status": ["!=", "Cancelled"]},
		fields=["name", "church", "status", "visit_date", "outcome"],
		order_by="visit_date desc",
		limit_page_length=0,
	):
		if visit.church in latest:
			latest[visit.church]["count"] += 1
			continue
		latest[visit.church] = {
			"name": visit.name,
			"status": visit.status,
			"date": str(visit.visit_date) if visit.visit_date else None,
			"outcome": visit.outcome,
			"count": 1,
		}
	return latest


def _visit_state(visit: dict | None) -> str:
	if not visit:
		return "none"
	return "planned" if visit["status"] == "Planned" else "visited"
