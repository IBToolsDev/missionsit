# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Load the Directory's resource lists from their own CSV files: springs, free RV camping,
food pantries, laundromats and rest areas.

Put each file in missionsit/setup/data/ and run:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_springs

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_camping_rv

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_food_pantries

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_laundromats

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_rest_areas

Pass --kwargs '{"path": "..."}' to read another file. Columns may be separated by commas, tabs or
semicolons, and every column the list has is kept in a field of its own (see the COLUMNS of each
list below), or in the notes if the doctype has no field for it (see the NOTES of a list). Each
place is added Active, with its pin from lat and lng (or latitude and longitude).

A place already there with the same name, city and state is skipped, so the import is safe to
re-run. Food pantries match on name, address and city instead, as one ministry often runs pantries
at several addresses in a city. Laundromats match the same way, or on name and pin when there is no
address, and rest areas on their source link, as many share a name such as "Coin Laundry". A row
without a name is skipped, and a row whose lat and lng are missing or off the globe is added without
a pin: the church map shows only places with a pin. A row whose country is not known is held for a
person to check: it is printed, and written to <list>-held.csv beside the list.
"""

import csv
import json
import os

import frappe
from frappe import _
from frappe.utils import (
	escape_html,
	flt,
	getdate,
	split_emails,
	validate_email_address,
	validate_phone_number,
	validate_url,
)

from missionsit.countries import find_country, get_countries
from missionsit.setup.church_directory import COMMIT_EVERY, _report_held, _unknown_country

DATA = os.path.join(os.path.dirname(__file__), "data")

SPRING = "Mit Directory Spring Water"
CAMPING = "Mit Directory Camping RV"
FOOD = "Mit Directory Food Pantries"
LAUNDROMAT = "Mit Directory Laundromats"
REST_AREA = "Mit Directory Rest Areas"
SAME_PLACE = ("place_name", "city", "state_province")

# Each list's columns, as fields of its doctype. lat and lng are read apart (see _coordinates).
SPRING_COLUMNS = {
	"name": "place_name",
	"spring_type": "place_type",
	"access": "access",
	"type_terms": "also_called",
	"locations": "locations",
	"address": "address",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"country": "country",
	"cautionary": "caution",
	"date_added": "listed_on",
	"source_url": "source_url",
}
CAMPING_COLUMNS = {
	"source": "source",
	"name": "place_name",
	"host_org": "host",
	"street": "address",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"country": "country",
	"phone": "phone",
	"email": "email",
	"website": "website",
	"hours": "hours",
	"notes": "notes",
	"source_url": "source_url",
}
FOOD_COLUMNS = {
	"name": "place_name",
	"organization": "run_by",
	"resource_type": "place_type",
	"address": "address",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"phone": "phone",
	"website": "website",
	"data_source": "source",
	"last_verified_date": "verified_on",
	"verification_status": "verification_status",
	"hours_json": "open_hours",
	"requirements_text": "eligibility",
	"services_offered_json": "services",
	"languages_offered": "languages",
	"accepts_walkins": "accepts_walk_ins",
	"requires_appointment": "requires_appointment",
	"requires_id": "requires_id",
	"requires_residency": "requires_residency",
	"source_url": "source_url",
}
LAUNDROMAT_COLUMNS = {
	"name": "place_name",
	"address": "address",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"country": "country",
	"phone": "phone",
	"website": "website",
	"hours": "open_hours",
	"self_service": "self_service",
	"laundry_service": "laundry_service",
	"payment": "payment",
	"operator": "operator",
	"data_source": "source",
	"source_url": "source_url",
	"last_verified_date": "last_verified",
	"verification_status": "verification_status",
}
REST_AREA_COLUMNS = {
	"name": "place_name",
	"highway": "highway",
	"milepost": "milepost",
	"direction": "direction",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"country": "country",
	"operator": "operator",
	"facilities": "facilities",
	"restrooms": "restrooms",
	"truck_parking": "truck_parking",
	"rv_dump": "dump_station",
	"resource_type": "place_type",
	"data_source": "source",
	"source_url": "source_url",
	"last_verified_date": "last_verified",
	"verification_status": "verification_status",
}
# Columns that the doctype has no field for, by their label in the notes.
LAUNDROMAT_NOTES = {
	"operator": "Operator",
	"self_service": "Self-service",
	"laundry_service": "Laundry service",
	"payment": "Payment",
	"last_verified": "Last verified",
	"verification_status": "Verification",
}
REST_AREA_NOTES = {
	"milepost": "Milepost",
	"operator": "Operator",
	"facilities": "Facilities",
	"truck_parking": "Truck parking",
	"last_verified": "Last verified",
	"verification_status": "Verification",
}
# The list's spring types are the Kind choices. A blank or other type is Other.
SPRING_KINDS = {
	"public drinking spring": "Public Drinking Spring",
	"private drinking spring": "Private Drinking Spring",
	"free hot spring": "Free Hot Spring",
	"paid hot spring": "Paid Hot Spring",
	"swimming spring": "Swimming Spring",
}
# A camping place's Kind, by a word in the list's source: dump sites are dump stations, and the
# Bureau of Land Management and Forest Service sites are public land.
CAMPING_KINDS = (
	("dump", "Dump Station"),
	("blm", "Public Land"),
	("forest service", "Public Land"),
	("freecampsites", "Free Campsite"),
)
FOOD_KINDS = {
	"food_pantry": "Food Pantry",
	"mobile_pantry": "Mobile Pantry",
	"food_bank": "Food Bank",
	"soup_kitchen": "Soup Kitchen",
	"community_fridge": "Community Fridge",
}
REST_AREA_KINDS = {
	"rest_area": "Rest Area",
	"welcome_center": "Welcome Center",
	"service_plaza": "Service Plaza",
}
DIRECTIONS = {"NB": "Northbound", "SB": "Southbound", "EB": "Eastbound", "WB": "Westbound"}
CARDS = ("card", "visa", "mastercard", "american express")
# The laundromat list says United States for these towns across the Rio Grande, with no state.
MEXICAN_CITIES = {
	"ciudad camargo",
	"ciudad río bravo",
	"gustavo díaz ordaz",
	"heroica matamoros",
	"matamoros",
	"nuevo laredo",
	"reynosa",
	"río bravo",
}
# The list is of the United States: a state column that is a territory or freely associated
# state names its own country, if the site has it.
TERRITORIES = {
	"AS": "American Samoa",
	"FM": "Micronesia, Federated States of",
	"GU": "Guam",
	"MH": "Marshall Islands",
	"MP": "Northern Mariana Islands",
	"PR": "Puerto Rico",
	"VI": "Virgin Islands, U.S.",
}
YES = {"1", "true", "yes", "y", "t"}
WEEKDAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


def import_springs(path: str | None = None) -> dict:
	"""Add the springs in springs.csv to Spring Water."""
	return _import(SPRING, SPRING_COLUMNS, path or os.path.join(DATA, "springs.csv"), _spring_kind)


def import_camping_rv(path: str | None = None) -> dict:
	"""Add the free RV and camping places in camping-rv.csv to Camping RV, each at no cost."""
	return _import(CAMPING, CAMPING_COLUMNS, path or os.path.join(DATA, "camping-rv.csv"), _free_camping)


def import_food_pantries(path: str | None = None) -> dict:
	"""Add the food pantries, banks, soup kitchens and fridges in food-pantries.csv to Food Pantries."""
	return _import(
		FOOD,
		FOOD_COLUMNS,
		path or os.path.join(DATA, "food-pantries.csv"),
		_food_pantry,
		same_place=("place_name", "address", "city"),
	)


def import_laundromats(path: str | None = None) -> dict:
	"""Add the laundromats in laundromats.csv to Laundromats."""
	return _import(
		LAUNDROMAT,
		LAUNDROMAT_COLUMNS,
		path or os.path.join(DATA, "laundromats.csv"),
		_laundromat,
		same_place=("place_name", "address", "city", "latitude", "longitude"),
		get_key=_laundromat_key,
	)


def import_rest_areas(path: str | None = None) -> dict:
	"""Add the rest areas, welcome centers and service plazas in rest-areas.csv to Rest Areas."""
	return _import(
		REST_AREA,
		REST_AREA_COLUMNS,
		path or os.path.join(DATA, "rest-areas.csv"),
		_rest_area,
		same_place=("source_url",),
	)


def _import(
	doctype: str, columns: dict, path: str, adjust, same_place: tuple = SAME_PLACE, get_key=None
) -> dict:
	"""Add each named row of the CSV at *path* to *doctype*, and print what was done.

	A row whose *same_place* fields match a place already there, case ignored, is not added.
	*get_key* makes the key to match on from those fields, if they are not simply compared.
	"""
	get_key = get_key or _key
	if not os.path.exists(path):
		frappe.throw(_("No list at {0}. Put the CSV there, or pass path=...").format(path))
	counts = {"added": 0, "already": 0, "no_location": 0, "skipped": 0, "errors": 0}
	countries = get_countries()
	held = []
	source = os.path.basename(path)
	known = {get_key(row, same_place) for row in frappe.get_all(doctype, fields=list(same_place))}

	for line, row in _rows(path):
		values = {field: row.get(column) or None for column, field in columns.items()}
		if not values["place_name"]:
			counts["skipped"] += 1
			continue
		given_country = values.get("country")
		values["country"] = find_country(given_country, countries)
		values["latitude"], values["longitude"] = _coordinates(
			row.get("lat") or row.get("latitude"), row.get("lng") or row.get("lon") or row.get("longitude")
		)
		for field in ("listed_on", "verified_on"):
			if field in values:
				values[field] = _date(values[field])
		values["source"] = values.get("source") or source
		adjust(values)
		_keep_bad_contacts_in_notes(values)
		key = get_key(values, same_place)
		if key in known:
			counts["already"] += 1
			continue
		if given_country and not values["country"]:
			place = {field: values.get(field) for field in SAME_PLACE}
			held.append({"line": line, **place, "reason": _unknown_country(given_country)})
			continue
		known.add(key)
		try:
			frappe.get_doc({"doctype": doctype, "status": "Active", **_known(doctype, values)}).insert(
				ignore_permissions=True
			)
		except Exception:
			counts["errors"] += 1
			frappe.log_error(title=f"{_(doctype)} import, line {line}: {values['place_name']}")
			continue
		counts["added"] += 1
		counts["no_location"] += not values["latitude"]
		if counts["added"] % COMMIT_EVERY == 0:
			frappe.db.commit()

	frappe.db.commit()
	print(
		f"{_(doctype)}: added {counts['added']}, {counts['no_location']} of them with no pin. "
		f"{counts['already']} were there already, {counts['skipped']} rows had no name, "
		f"{counts['errors']} errors (see Error Log)."
	)
	counts["held"] = len(held)
	_report_held(held, path)
	return counts


def _key(values: dict, fields: tuple) -> tuple:
	"""The *fields* of *values* that say two rows are the same place, case and blanks ignored."""
	return tuple((values.get(field) or "").strip().lower() for field in fields)


def _rows(path: str):
	"""Each row of the CSV at *path* with its line number, keyed by lower-case column name."""
	with open(path, newline="", encoding="utf-8-sig") as f:
		sample = f.read(4096)
		f.seek(0)
		try:
			dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
		except csv.Error:
			dialect = csv.excel
		for line, raw in enumerate(csv.DictReader(f, dialect=dialect), start=2):
			yield line, {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}


def _coordinates(lat: str | None, lng: str | None) -> tuple[float | None, float | None]:
	"""*lat* and *lng* as numbers if both are on the globe and not 0, 0; otherwise neither."""
	try:
		lat, lng = float(lat), float(lng)
	except (TypeError, ValueError):
		return None, None
	if not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat == 0 and lng == 0):
		return None, None
	return lat, lng


def _date(raw: str | None):
	"""*raw* as a date, or None when it is not one."""
	try:
		return getdate(raw) if raw else None
	except (ValueError, OverflowError):
		return None


def _keep_bad_contacts_in_notes(values: dict) -> None:
	"""Move an email, phone or link the desk would refuse into the notes, so the row still loads."""
	for field in ("website", "source_url"):
		if values.get(field) and "://" not in values[field]:
			values[field] = f"https://{values[field]}"
	checks = {
		"email": lambda v: all(validate_email_address(e) for e in split_emails(v)),
		"phone": validate_phone_number,
		"website": validate_url,
		"source_url": validate_url,
	}
	kept = []
	for field, is_valid in checks.items():
		value = values.get(field)
		if value and not is_valid(value):
			kept.append(f"{field.replace('_', ' ').title()}: {value}")
			values[field] = None
	if kept:
		values["notes"] = "<br>".join(filter(None, [values.get("notes"), *kept]))


def _known(doctype: str, values: dict) -> dict:
	"""Only the *values* that *doctype* has a field for."""
	meta = frappe.get_meta(doctype)
	return {k: v for k, v in values.items() if meta.has_field(k)}


def _spring_kind(values: dict) -> None:
	"""Put the list's spring type in a Kind choice, keeping an unknown type in Also Called."""
	kind = SPRING_KINDS.get((values.get("place_type") or "").lower(), "Other")
	if values["place_type"] and kind == "Other" and not values.get("also_called"):
		values["also_called"] = values["place_type"]
	values["place_type"] = kind


def _free_camping(values: dict) -> None:
	"""The list is of free places, each of the Kind its source says."""
	values["cost_per_night"] = 0
	source = (values.get("source") or "").lower()
	values["place_type"] = next((kind for word, kind in CAMPING_KINDS if word in source), "Other")
	if values["place_type"] == "Dump Station":
		values["dump_station"] = 1


def _food_pantry(values: dict) -> None:
	"""Put the list's resource type in a Kind choice, its hours in words, and its yes or no columns
	in checks, and name the country from the state."""
	values["place_type"] = FOOD_KINDS.get((values.get("place_type") or "").lower(), "Other")
	values["open_hours"] = _hours(values.get("open_hours"))
	for field in ("accepts_walk_ins", "requires_appointment", "requires_id", "requires_residency"):
		values[field] = int((values.get(field) or "").lower() in YES)
	values["country"] = _country_of_state(values)


def _country_of_state(values: dict) -> str:
	"""The territory that the state column names, or the United States."""
	territory = TERRITORIES.get((values.get("state_province") or "").upper())
	return (territory and frappe.db.exists("Country", territory)) or "United States"


def _laundromat_key(values: dict, fields: tuple) -> tuple:
	"""A laundromat's name, address and city, or its name and pin when it has no address."""
	if values.get("address"):
		return _key(values, ("place_name", "address", "city"))
	pin = (round(flt(values.get("latitude")), 6), round(flt(values.get("longitude")), 6))
	return _key(values, ("place_name",)) + pin


def _laundromat(values: dict) -> None:
	"""Say whether it takes cards, name its country, and keep the other columns in the notes."""
	payment = (values.get("payment") or "").lower()
	values["accepts_cards"] = int(any(card in payment for card in CARDS))
	is_mexican = not values.get("state_province") and (
		(values.get("city") or "").lower() in MEXICAN_CITIES or (values.get("phone") or "").startswith("+52")
	)
	values["country"] = "Mexico" if is_mexican else _country_of_state(values)
	_tidy_state(values)
	_add_notes(values, LAUNDROMAT_NOTES)


def _rest_area(values: dict) -> None:
	"""Put the list's type, direction and facilities in the doctype's choices and checks, and keep the
	other columns in the notes."""
	for field, value in values.items():
		if value == "NA":
			values[field] = None
	values["place_type"] = REST_AREA_KINDS.get((values.get("place_type") or "").lower(), "Other")
	values["place_name"] = values["place_name"] or " ".join(
		filter(None, (values["place_type"], values.get("highway")))
	)
	values["direction"] = DIRECTIONS.get((values.get("direction") or "").upper())
	facilities = (values.get("facilities") or "").lower()
	restrooms = (values.get("restrooms") or "").lower()
	values["restrooms"] = int(restrooms in YES or (not restrooms and "restrooms" in facilities))
	values["potable_water"] = int("drinking water" in facilities)
	values["dump_station"] = int(
		(values.get("dump_station") or "").lower() in YES or "dump station" in facilities
	)
	values["country"] = _country_of_state(values)
	_tidy_state(values)
	_add_notes(values, REST_AREA_NOTES)


def _tidy_state(values: dict) -> None:
	"""Write a two-letter state code in capitals."""
	state = values.get("state_province")
	if state and len(state) == 2:
		values["state_province"] = state.upper()


def _add_notes(values: dict, labels: dict) -> None:
	"""Put the columns in *labels* that have a value in the notes, one to a line."""
	lines = [f"{label}: {escape_html(values[field])}" for field, label in labels.items() if values.get(field)]
	values["notes"] = "<br>".join(lines) or None


def _hours(raw: str | None) -> str | None:
	"""Opening hours given as JSON, such as {"tue": "10am-2pm"}, one day to a line: Tue 10am-2pm.

	Hours that are not JSON, such as OpenStreetMap's "Mo-Fr 08:30-12:00", are kept as they are.
	"""
	try:
		hours = json.loads(raw) if raw else None
	except ValueError:
		return raw
	if not isinstance(hours, dict):
		return str(hours) if hours else raw
	return "\n".join(f"{_days(days)} {time}".strip() for days, time in hours.items() if time) or None


def _days(days: str) -> str:
	"""A day or range of days in short form: thursday is Thu, mon-fri is Mon-Fri, raw is nothing."""
	if days.lower() == "raw":
		return ""
	return "-".join(
		day[:3].title() if day.lower()[:3] in WEEKDAYS else day.title() for day in days.split("-")
	)
