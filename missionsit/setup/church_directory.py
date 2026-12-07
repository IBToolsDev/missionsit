# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Load a CSV list of churches into the Church Directory.

Put the file at missionsit/setup/data/cd.csv (or pass another path) and run:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.church_directory.import_churches

The first row names the columns, using Church field names: church_name (required),
address_line, city, state_province, postal_code, country, location, and optionally
pastor_name, phone, email, website and info_sources. `location` is the GeoJSON a Geolocation
field stores. info_sources is the contact details the list gives, kept as they are: no one
can change them in the desk.

Churches are created Active, so they appear on the public map, where the web app shows only
each church's name and pin (see mit_directory/api.py get_public_map_pins). A church already in
the directory with the same name, city and state is skipped, so the import is safe to re-run.
A re-run only fills in a pin, a postal code or info_sources that the church does not have yet.

Churches that host missionaries in a prophet's chamber come from their own list, so the
deputation church map can show them when Prophet's Chamber is picked. Put the file at
missionsit/setup/data/prophets-chamber-churches.csv and run:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.church_directory.import_prophets_chambers

Its columns are directory_name, address, city, state, zip, country, lat and lng, separated by
commas or tabs. See import_prophets_chambers.
"""

import csv
import json
import os

import frappe
from frappe import _

DEFAULT_FILE = os.path.join(os.path.dirname(__file__), "data", "cd.csv")
FIELDS = (
	"church_name",
	"pastor_name",
	"address_line",
	"city",
	"state_province",
	"postal_code",
	"country",
	"phone",
	"email",
	"website",
	"location",
	"info_sources",
)
COMMIT_EVERY = 200


def import_churches(path: str | None = None, status: str = "Active") -> dict:
	path = path or DEFAULT_FILE
	if not os.path.exists(path):
		frappe.throw(_("No church list at {0}. Put the CSV there, or pass path=...").format(path))

	counts = {"created": 0, "pinned": 0, "info_sources": 0, "skipped": 0, "no_location": 0, "errors": 0}
	countries = set(frappe.get_all("Country", pluck="name"))
	writes = 0

	with open(path, newline="", encoding="utf-8-sig") as f:
		for line, row in enumerate(csv.DictReader(f), start=2):
			values = {k: (row.get(k) or "").strip() or None for k in FIELDS}
			if not values["church_name"]:
				counts["skipped"] += 1
				continue
			values["location"] = _point(values["location"])
			if values["country"] and values["country"] not in countries:
				values["country"] = None

			match = _match_church(values)
			if match:
				counts["skipped"] += 1
				updates = {}
				if values["location"] and not match.location:
					updates["location"] = values["location"]
					counts["pinned"] += 1
				if values["postal_code"] and not match.postal_code:
					updates["postal_code"] = values["postal_code"]
				if values["info_sources"] and not match.info_sources:
					updates["info_sources"] = values["info_sources"]
					counts["info_sources"] += 1
				if updates:
					try:
						frappe.db.set_value("Mit Directory Church", match.name, updates)
						writes += 1
					except Exception:
						counts["errors"] += 1
						frappe.log_error(title=f"Church update, line {line}: {values['church_name']}")
				if writes and writes % COMMIT_EVERY == 0:
					frappe.db.commit()
				continue

			if not values["location"]:
				counts["no_location"] += 1

			try:
				frappe.get_doc(
					{
						"doctype": "Mit Directory Church",
						**values,
						"status": status,
						"data_source": os.path.basename(path),
					}
				).insert(ignore_permissions=True)
				counts["created"] += 1
				writes += 1
			except Exception:
				counts["errors"] += 1
				frappe.log_error(title=f"Church import, line {line}: {values['church_name']}")

			if writes and writes % COMMIT_EVERY == 0:
				frappe.db.commit()

	frappe.db.commit()
	print(
		f"Created {counts['created']}, pinned {counts['pinned']} existing churches, "
		f"added info and sources to {counts['info_sources']}, "
		f"skipped {counts['skipped']} (blank or already listed), "
		f"{counts['no_location']} new without a map location, "
		f"{counts['errors']} errors (see Error Log)."
	)
	return counts


def _match_church(values: dict):
	"""Find the existing directory church this CSV row refers to.

	Matches on name + city + state. If the row has a postal_code, prefer a row with the same
	zip; else fall back to one with no zip (so a fresh zip upgrades the existing row instead
	of creating a duplicate). Returns the single match if there is exactly one candidate at the
	chosen tier, else None."""
	base = {
		"church_name": values["church_name"],
		"city": values["city"] or ["is", "not set"],
		"state_province": values["state_province"] or ["is", "not set"],
	}
	candidates = frappe.get_all(
		"Mit Directory Church",
		filters=base,
		fields=["name", "location", "postal_code", "info_sources"],
	)
	if not candidates:
		return None
	csv_zip = values["postal_code"]
	if csv_zip:
		same_zip = [c for c in candidates if (c.postal_code or "") == csv_zip]
		if same_zip:
			return same_zip[0] if len(same_zip) == 1 else None
		blank_zip = [c for c in candidates if not c.postal_code]
		if len(blank_zip) == 1:
			return blank_zip[0]
		return None
	# CSV row has no zip. Match any candidate, with a blank-zip one preferred.
	blank_zip = [c for c in candidates if not c.postal_code]
	if blank_zip:
		return blank_zip[0] if len(blank_zip) == 1 else None
	return candidates[0] if len(candidates) == 1 else None


def _point(raw: str | None) -> str | None:
	"""The location as GeoJSON if it holds a usable point, else None."""
	if not raw:
		return None
	try:
		data = json.loads(raw)
		lng, lat = data["features"][0]["geometry"]["coordinates"][:2]
		if -90 <= float(lat) <= 90 and -180 <= float(lng) <= 180:
			return json.dumps(data, separators=(",", ":"))
	except (ValueError, KeyError, IndexError, TypeError):
		pass
	return None


# --- Prophet's chambers ----------------------------------------------------------------------

PROPHETS_CHAMBER_FILE = os.path.join(os.path.dirname(__file__), "data", "prophets-chamber-churches.csv")
PROPHETS_CHAMBER = "Prophet's Chamber"
# The list's columns, as Church fields.
CHAMBER_COLUMNS = {
	"directory_name": "church_name",
	"address": "address_line",
	"city": "city",
	"state": "state_province",
	"zip": "postal_code",
	"country": "country",
}
COUNTRY_ALIASES = {
	"us": "United States",
	"usa": "United States",
	"u.s.": "United States",
	"u.s.a.": "United States",
	"united states of america": "United States",
	"uk": "United Kingdom",
	"gb": "United Kingdom",
	"great britain": "United Kingdom",
}


def import_prophets_chambers(path: str | None = None) -> dict:
	"""Mark the churches in a list as offering a prophet's chamber to visiting missionaries.

	Each row is matched to a church already in the directory by its name, city and state (and
	by name alone when the list leaves the city out and only one church has that name). A
	church that is not there yet is added, Active, with its pin from lat and lng. Each church
	then gets a Prophet's Chamber accommodation unless it has one already, so the import is
	safe to re-run. A matched church with no map location gets its pin from the list too.
	"""
	path = path or PROPHETS_CHAMBER_FILE
	if not os.path.exists(path):
		frappe.throw(_("No prophet's chamber list at {0}. Put the CSV there, or pass path=...").format(path))

	counts = {
		"marked": 0,
		"already": 0,
		"created": 0,
		"pinned": 0,
		"no_location": 0,
		"skipped": 0,
		"errors": 0,
	}
	countries = {name.lower(): name for name in frappe.get_all("Country", pluck="name")}
	source = os.path.basename(path)
	writes = 0

	with open(path, newline="", encoding="utf-8-sig") as f:
		sample = f.read(4096)
		f.seek(0)
		try:
			dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
		except csv.Error:
			dialect = csv.excel
		for line, raw in enumerate(csv.DictReader(f, dialect=dialect), start=2):
			row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
			values = {field: row.get(column) or None for column, field in CHAMBER_COLUMNS.items()}
			if not values["church_name"]:
				counts["skipped"] += 1
				continue
			values["country"] = _country(values["country"], countries)
			location = _point_from(row.get("lat"), row.get("lng") or row.get("lon") or row.get("long"))

			try:
				written = _mark_prophets_chamber(values, location, source, counts)
			except Exception:
				counts["errors"] += 1
				frappe.log_error(title=f"Prophet's chamber import, line {line}: {values['church_name']}")
				continue
			if written:
				writes += 1
				if writes % COMMIT_EVERY == 0:
					frappe.db.commit()

	frappe.db.commit()
	print(
		f"Marked {counts['marked']} churches with a prophet's chamber ({counts['created']} of them new "
		f"to the directory), {counts['already']} already had one. Added {counts['pinned']} map pins; "
		f"{counts['no_location']} still have no map location and will not show on the map. "
		f"Skipped {counts['skipped']} blank rows, {counts['errors']} errors (see Error Log)."
	)
	return counts


def _mark_prophets_chamber(values: dict, location: str | None, source: str, counts: dict) -> bool:
	"""Find or add the row's church and give it a prophet's chamber. True if anything was saved.

	*counts* is updated only once the church has been saved."""
	name = _find_church(values)
	if name:
		doc = frappe.get_doc("Mit Directory Church", name)
	else:
		doc = frappe.get_doc(
			{"doctype": "Mit Directory Church", **values, "status": "Active", "data_source": source}
		)

	pinned = bool(location and not doc.location)
	if pinned:
		doc.location = location
	marked = not any(a.accommodation_type == PROPHETS_CHAMBER for a in doc.accommodations)
	if marked:
		doc.append("accommodations", {"accommodation_type": PROPHETS_CHAMBER, "available": 1})

	if not name:
		doc.insert(ignore_permissions=True)
	elif pinned or marked:
		doc.save(ignore_permissions=True)

	if not name:
		counts["created"] += 1
	elif pinned:
		counts["pinned"] += 1
	counts["marked" if marked else "already"] += 1
	if not doc.location:
		counts["no_location"] += 1
	return not name or pinned or marked


def _find_church(values: dict) -> str | None:
	"""The church in the directory this row names, if there is exactly one."""
	filters = {"church_name": values["church_name"]}
	if values["city"]:
		filters["city"] = values["city"]
		if values["state_province"]:
			filters["state_province"] = values["state_province"]
	found = frappe.get_all("Mit Directory Church", filters=filters, pluck="name", limit=2)
	return found[0] if len(found) == 1 else None


def _country(raw: str | None, countries: dict) -> str | None:
	if not raw:
		return None
	key = raw.strip().lower()
	return countries.get(key) or countries.get(COUNTRY_ALIASES.get(key, "").lower())


def _point_from(lat: str | None, lng: str | None) -> str | None:
	"""A Geolocation field's GeoJSON for one point, or None if lat and lng are not usable."""
	try:
		lat, lng = float(lat), float(lng)
	except (TypeError, ValueError):
		return None
	if not (-90 <= lat <= 90 and -180 <= lng <= 180) or (lat == 0 and lng == 0):
		return None
	return json.dumps(
		{
			"type": "FeatureCollection",
			"features": [
				{
					"type": "Feature",
					"properties": {},
					"geometry": {"type": "Point", "coordinates": [lng, lat]},
				}
			],
		},
		separators=(",", ":"),
	)
