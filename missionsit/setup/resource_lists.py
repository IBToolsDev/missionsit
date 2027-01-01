# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Load the Directory's resource lists from their own CSV files: springs, free RV camping and food pantries.

Put each file in missionsit/setup/data/ and run:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_springs

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_camping_rv

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.resource_lists.import_food_pantries

Pass --kwargs '{"path": "..."}' to read another file. Columns may be separated by commas, tabs or
semicolons, and every column the list has is kept in a field of its own (see the COLUMNS of each
list below). Each place is added Active, with its pin from lat and lng (or latitude and longitude).

A place already there with the same name, city and state is skipped, so the import is safe to
re-run. Food pantries match on name, address and city instead, as one ministry often runs pantries
at several addresses in a city. A row without a name is skipped, and a row whose lat and lng are
missing or off the globe is added without a pin: the church map shows only places with a pin. A row
whose country is not known is held for a person to check: it is printed, and written to <list>-held.csv
beside the list.
"""

import csv
import json
import os

import frappe
from frappe import _
from frappe.utils import getdate, split_emails, validate_email_address, validate_phone_number, validate_url

from missionsit.countries import find_country, get_countries
from missionsit.setup.church_directory import COMMIT_EVERY, _report_held, _unknown_country

DATA = os.path.join(os.path.dirname(__file__), "data")

SPRING = "Mit Directory Spring Water"
CAMPING = "Mit Directory Camping RV"
FOOD = "Mit Directory Food Pantries"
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


def _import(doctype: str, columns: dict, path: str, adjust, same_place: tuple = SAME_PLACE) -> dict:
	"""Add each named row of the CSV at *path* to *doctype*, and print what was done.

	A row whose *same_place* fields match a place already there, case ignored, is not added.
	"""
	if not os.path.exists(path):
		frappe.throw(_("No list at {0}. Put the CSV there, or pass path=...").format(path))
	counts = {"added": 0, "already": 0, "no_location": 0, "skipped": 0, "errors": 0}
	countries = get_countries()
	held = []
	source = os.path.basename(path)
	known = {_key(row, same_place) for row in frappe.get_all(doctype, fields=list(same_place))}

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
		key = _key(values, same_place)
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
	territory = TERRITORIES.get((values.get("state_province") or "").upper())
	values["country"] = (territory and frappe.db.exists("Country", territory)) or "United States"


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
