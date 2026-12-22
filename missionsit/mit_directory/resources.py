# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Resources: places a missionary on the road can use that are not at a church.

Camping RV, Spring Water, Food Pantries, Laundromats and Rest Areas (the menu's On the Road
group) are each a list of their own, filled from their own data sets. Each place keeps its own
address and a latitude and longitude. The church map pins one list at a time beside the churches
when the reader picks it under Resources. Embassies, Christian Camps and Hospitals are places of
their own too, and check their coordinates the same way, but are not on the map.
"""

import frappe
from frappe import _

# Each resource list, by the name the map's Resources drop-down shows.
RESOURCES = {
	"Camping RV": "Mit Directory Camping RV",
	"Spring Water": "Mit Directory Spring Water",
	"Food Pantries": "Mit Directory Food Pantries",
	"Laundromats": "Mit Directory Laundromats",
	"Rest Areas": "Mit Directory Rest Areas",
}


def check_coordinates(doc) -> None:
	"""Refuse a latitude or longitude that is off the globe, or one without the other."""
	# A Float field left empty reads as 0.
	has_latitude, has_longitude = bool(doc.latitude), bool(doc.longitude)
	if has_latitude != has_longitude:
		frappe.throw(_("Enter both the latitude and the longitude, or leave both empty."))
	if has_latitude and not -90 <= float(doc.latitude) <= 90:
		frappe.throw(_("The latitude must be between -90 and 90."))
	if has_longitude and not -180 <= float(doc.longitude) <= 180:
		frappe.throw(_("The longitude must be between -180 and 180."))


def get_resource_pins(resource: str | None) -> list[dict]:
	"""Map pins for the Active places of *resource* that the reader may read and that have a location."""
	doctype = RESOURCES.get(resource or "")
	if not doctype:
		return []
	rows = frappe.get_list(
		doctype,
		filters={"status": "Active", "latitude": ["!=", 0], "longitude": ["!=", 0]},
		fields=["name", "place_name", "city", "state_province", "country", "latitude", "longitude"],
		limit_page_length=0,
	)
	return [
		{
			"id": r.name,
			"doctype": doctype,
			"resource": resource,
			"name": r.place_name,
			"city": r.city,
			"state_province": r.state_province,
			"country": r.country,
			"lat": r.latitude,
			"lng": r.longitude,
		}
		for r in rows
	]
