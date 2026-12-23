# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trips Map: every trip on a map, with its itinerary stops joined in order.

The map is a Single: its form only draws the map (see mit_trips_map.js), and its filters are never
saved. The same pins feed the map on the Trips desk home. A trip is pinned where its own Map Location
is, or else at its first itinerary stop that has one. Trips are read with the reader's permissions, so a
missionary sees only their own trips.
"""

import frappe
from frappe.model.document import Document

from missionsit.mit_directory.api import _lat_lng

TRIP = "Mit Trips"
STOP = "Mit Trips Itinerary Stop"
MISSIONARY = "Mit Directory Missionaries"
UPCOMING = ["Planning", "Open", "Full"]
SHOWS = {"Upcoming", "All", "Completed"}


class MitTripsMap(Document):
	"""Every trip on a map. Nothing on it is saved: the form only draws the map."""

	def validate(self):
		# The filters are each reader's own choice of what to show; a Single would share them.
		self.show = "Upcoming"
		self.missionary = None
		self.trip = None


@frappe.whitelist(methods=["GET"])
def get_trip_map(show: str = "Upcoming", missionary: str | None = None, trip: str | None = None) -> dict:
	"""The trips the reader may see, each with its pin and its located stops in order."""
	# The Trips home asks for the map whoever opens it, so an account without trips gets an empty one.
	if not frappe.has_permission(TRIP, "read"):
		return {"trips": [], "unplaced": 0, "trip_doctype": TRIP}
	trips = frappe.get_list(
		TRIP,
		filters=_filters(show, missionary, trip),
		fields=[
			"name",
			"trip_name",
			"status",
			"destination",
			"start_date",
			"end_date",
			"location",
			"missionary",
		],
		order_by="start_date asc",
		limit_page_length=0,
	)
	stops = _stops([t.name for t in trips])
	names = dict(
		frappe.get_all(
			MISSIONARY,
			filters={"name": ["in", list({t.missionary for t in trips if t.missionary})]},
			fields=["name", "missionary_name"],
			as_list=True,
		)
	)
	placed, unplaced = [], 0
	for t in trips:
		own = stops.get(t.name, [])
		point = _lat_lng(t.location) or ((own[0]["lat"], own[0]["lng"]) if own else None)
		if not point:
			unplaced += 1
			continue
		placed.append(
			{
				"id": t.name,
				"title": t.trip_name or t.name,
				"status": t.status,
				"destination": t.destination,
				"start_date": str(t.start_date) if t.start_date else None,
				"end_date": str(t.end_date) if t.end_date else None,
				"missionary": names.get(t.missionary),
				"lat": point[0],
				"lng": point[1],
				"stops": own,
			}
		)
	return {"trips": placed, "unplaced": unplaced, "trip_doctype": TRIP}


def _filters(show: str, missionary: str | None, trip: str | None) -> dict:
	if trip:
		return {"name": trip}
	filters = {"status": ["!=", "Cancelled"]}
	if show == "Upcoming" or show not in SHOWS:
		filters["status"] = ["in", UPCOMING]
	elif show == "Completed":
		filters["status"] = "Completed"
	if missionary:
		filters["missionary"] = missionary
	return filters


def _stops(trips: list[str]) -> dict[str, list[dict]]:
	"""Each trip's itinerary stops that have a map location, numbered in their order on the trip."""
	if not trips:
		return {}
	found: dict[str, list[dict]] = {}
	# The trips were read with the reader's permissions, so their rows may be read directly.
	for row in frappe.get_all(
		STOP,
		filters={"parenttype": TRIP, "parentfield": "itinerary", "parent": ["in", trips]},
		fields=["parent", "idx", "place", "stop_date", "activity", "location"],
		order_by="parent asc, idx asc",
	):
		point = _lat_lng(row.location)
		if point:
			found.setdefault(row.parent, []).append(
				{
					"index": row.idx,
					"place": row.place,
					"date": str(row.stop_date) if row.stop_date else None,
					"activity": row.activity,
					"lat": point[0],
					"lng": point[1],
				}
			)
	return found
