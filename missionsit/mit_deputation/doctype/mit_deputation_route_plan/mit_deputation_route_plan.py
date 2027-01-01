# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Route Plan: the churches on one trip, in the order they are driven.

Each stop's distance from the one before is a straight line between the two churches' map
pins (the road is always longer), and the plan adds them up. The form draws the route on a map
(get_route_map), with the churches near it that offer a visiting missionary somewhere to stay:
a prophet's chamber, RV space, a room or a member's home. Those places come from the shared
Church Directory, so they are shown only to those the deputation church map is for.

A stop tells no more about its church than the directory does: a missionary who may not read the church
gets its name and pin when it is on the public map, and nothing but its ID when it is not.
"""

import math

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.mit_deputation import permissions
from missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map import map_access
from missionsit.mit_directory.api import _lat_lng
from missionsit.mit_marketplace.doctype.mit_marketplace_need.mit_marketplace_need import check_date_order

ROUTE = "Mit Deputation Route Plan"
CHURCH = "Mit Directory Church"
MISSIONARY = "Mit Directory Missionaries"
VISIT = "Mit Deputation Church Visit"
EARTH_MILES = 3958.8
# How far from a stop a church can be and still be offered as a place to stay.
STAY_MILES = 40
STAY_TYPES = ("Prophet's Chamber", "RV Space", "Room", "Member Home")


class MitDeputationRoutePlan(Document):
	"""One trip's churches, in order."""

	def validate(self):
		permissions.set_own_missionary(self)
		check_date_order(self, "start_date", "end_date")
		self.work_out_distances()

	def work_out_distances(self):
		# The plan keeps what it works out, so it goes by what its missionary may read, whoever saves it.
		reader = frappe.db.get_value(MISSIONARY, self.missionary, "user") if self.missionary else None
		churches = _churches([stop.church for stop in self.stops], reader)
		total, previous = 0.0, None
		for stop in self.stops:
			church = churches.get(stop.church) or {}
			stop.place = church.get("place")
			point = church.get("point")
			stop.miles_from_previous = (
				round(miles_between(previous, point), 1) if previous and point else None
			)
			total += flt(stop.miles_from_previous)
			previous = point or previous
		self.total_miles = round(total, 1)


def miles_between(a, b) -> float:
	"""Great-circle miles between two (lat, lng) points."""
	lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
	h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
	return 2 * EARTH_MILES * math.asin(math.sqrt(h))


def _churches(names, user: str | None = None) -> dict:
	"""What *user* (the session's when not given) may know of each church, by church: its name, place and
	map point. A church they may not read has no place, and is left out unless the public map shows it."""
	names = list({n for n in names if n})
	if not names:
		return {}
	found = {}
	for c in frappe.get_all(
		CHURCH,
		filters={"name": ["in", names]},
		fields=[
			"name",
			"church_name",
			"city",
			"state_province",
			"country",
			"location",
			"status",
			"visibility",
		],
	):
		can_read = frappe.has_permission(CHURCH, "read", doc=c.name, user=user)
		if not can_read and (c.status, c.visibility) != ("Active", "Public"):
			continue
		found[c.name] = {
			"title": c.church_name,
			"place": ", ".join(p for p in (c.city, c.state_province, c.country) if p) if can_read else None,
			"point": _lat_lng(c.location),
		}
	return found


@frappe.whitelist(methods=["GET"])
def get_route_map(name: str) -> dict:
	"""The route's stops as map points, in order, and the places to stay near them."""
	route = frappe.get_doc(ROUTE, name)
	route.check_permission("read")
	churches = _churches([stop.church for stop in route.stops])
	stops = []
	for i, stop in enumerate(route.stops, start=1):
		church = churches.get(stop.church) or {}
		point = church.get("point")
		stops.append(
			{
				"index": i,
				"church": stop.church,
				"title": church.get("title") or stop.church,
				"place": church.get("place"),
				"date": str(stop.stop_date) if stop.stop_date else None,
				"purpose": stop.purpose,
				"lat": point[0] if point else None,
				"lng": point[1] if point else None,
			}
		)
	located = [(s["lat"], s["lng"]) for s in stops if s["lat"] is not None]
	can_see_stays = map_access() == "ok"
	return {
		"stops": stops,
		"total_miles": route.total_miles,
		"stays": _stays_near(located, {s["church"] for s in stops}) if can_see_stays and located else [],
		"stays_shown": can_see_stays,
	}


def _stays_near(points, skip) -> list[dict]:
	"""Churches within STAY_MILES of any point that offer somewhere to stay."""
	offers = {}
	for row in frappe.get_all(
		"Mit Directory Church Accommodation",
		filters={"parenttype": CHURCH, "accommodation_type": ["in", STAY_TYPES], "available": 1},
		fields=["parent", "accommodation_type"],
	):
		if row.parent not in skip:
			offers.setdefault(row.parent, set()).add(row.accommodation_type)
	if not offers:
		return []
	stays = []
	for c in frappe.get_all(
		CHURCH,
		filters={"name": ["in", list(offers)]},
		fields=["name", "church_name", "city", "state_province", "location"],
	):
		point = _lat_lng(c.location)
		if not point:
			continue
		nearest = min(miles_between(point, p) for p in points)
		if nearest > STAY_MILES:
			continue
		stays.append(
			{
				"church": c.name,
				"title": c.church_name,
				"place": ", ".join(p for p in (c.city, c.state_province) if p),
				"lat": point[0],
				"lng": point[1],
				"offers": sorted(offers[c.name]),
				"miles": round(nearest, 1),
			}
		)
	return sorted(stays, key=lambda s: s["miles"])


@frappe.whitelist(methods=["POST"])
def create_visits(name: str) -> int:
	"""A planned Church Visit for each Visit or Meeting stop that has none yet. Changes data."""
	route = frappe.get_doc(ROUTE, name)
	route.check_permission("write")
	made = 0
	for stop in route.stops:
		if stop.church_visit or stop.purpose not in ("Visit", "Meeting"):
			continue
		visit = frappe.get_doc(
			{
				"doctype": VISIT,
				"church": stop.church,
				"missionary": route.missionary,
				"visit_date": stop.stop_date or route.start_date or frappe.utils.today(),
				"visit_type": "Meeting with Pastor" if stop.purpose == "Meeting" else None,
				"schedule": route.schedule,
				"status": "Planned",
			}
		).insert()
		stop.church_visit = visit.name
		made += 1
	if made:
		route.save()
	else:
		frappe.msgprint(_("Every visit and meeting on this route already has a Church Visit."))
	return made


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions(ROUTE, user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
