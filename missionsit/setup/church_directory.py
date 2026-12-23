# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Load a CSV list of churches into the Church Directory.

Put the file at missionsit/setup/data/cd.csv (or pass another path) and run:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.church_directory.import_churches

The first row names the columns, using Church field names: church_name (required),
address_line, city, state_province, postal_code, country, location, and optionally
pastor_name, phone, email, website, info_sources and status. `location` is the GeoJSON a Geolocation
field stores. info_sources is the contact details the list gives, kept as they are: no one
can change them in the desk. A phone number, email or website that cannot be saved as one is kept in the church's notes.

Each church is created with the row's status (Active, Closed or Unknown). A row without one, or with
another word, is created with the status passed to import_churches, Active unless told otherwise.
Active churches appear on the public map, where the web app shows only
each church's name and pin (see mit_directory/api.py get_public_map_pins). A church already in
the directory with the same name, city and state is skipped, so the import is safe to re-run.
A re-run only fills in a pin, a postal code or info_sources that the church does not have yet.

Common names repeat: many towns have a Fundamental Baptist Church. So a row whose name, city and state
match a church but whose pin is more than a kilometre from it is a different church, unless its pin
looks wrong or it repeats a listing (see _classify). So is a row that fits more than one church when its
pin does not single one out. Held rows are neither added nor used to change a church. A row whose
country is not known is held too, since a church in a restricted country must never show on the map
(missionsit/countries.py has the spellings it knows). So is a row in a restricted country whose church is
Public in the directory: correct the country of that church. A row with no country gets the site's own.
Each command here lists the held rows, and writes them to <list>-held.csv beside the list.

To correct the address, country or pin of churches already in the directory from a newer list, run
update_churches. It shows what it would change, and saves only with save=1:

	pilot -b church-dev frappe --site missionsit.localhost \\
		execute missionsit.setup.church_directory.update_churches --kwargs '{"save": 1}'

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
import math
import os
import re
from collections import Counter, defaultdict

import frappe
from frappe import _
from frappe.utils import (
	escape_html,
	split_emails,
	validate_email_address,
	validate_phone_number,
)

from missionsit.countries import find_country, get_countries
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import is_restricted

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
STATUSES = ("Active", "Closed", "Unknown")


def import_churches(path: str | None = None, status: str = "Active") -> dict:
	path = path or DEFAULT_FILE
	if not os.path.exists(path):
		frappe.throw(_("No church list at {0}. Put the CSV there, or pass path=...").format(path))

	counts = {"created": 0, "pinned": 0, "info_sources": 0, "skipped": 0, "no_location": 0, "errors": 0}
	held = []
	countries = get_countries()
	writes = 0

	with open(path, newline="", encoding="utf-8-sig") as f:
		for line, row in enumerate(csv.DictReader(f), start=2):
			values = {k: (row.get(k) or "").strip() or None for k in FIELDS}
			if not values["church_name"]:
				counts["skipped"] += 1
				continue
			values["location"] = _point(values["location"])
			row_status = (row.get("status") or "").strip().title()

			kind, match, reason = _classify(values)
			if kind == "hold":
				held.append(_held_row(line, values, match, reason))
				continue
			country = find_country(values["country"], countries)
			if reason := _country_to_check(values["country"], country, values["location"], match):
				held.append(_held_row(line, values, match, reason))
				continue
			if match:
				counts["skipped"] += 1
				updates = {}
				if values["location"] and not match.location:
					updates.update({"location": values["location"], "has_location": 1})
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

			if bad := take_bad_contacts(values):
				values["notes"] = "<br>".join(
					f"{field.title()}: {escape_html(value)}" for field, value in bad
				)

			try:
				frappe.get_doc(
					{
						"doctype": "Mit Directory Church",
						**values,
						"country": country,
						"status": row_status if row_status in STATUSES else status,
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
	counts["held"] = len(held)
	print(
		f"Created {counts['created']}, pinned {counts['pinned']} existing churches, "
		f"added info and sources to {counts['info_sources']}, "
		f"skipped {counts['skipped']} (blank or already listed), "
		f"{counts['no_location']} new without a map location, "
		f"{counts['errors']} errors (see Error Log)."
	)
	_report_held(held, path)
	return counts


# --- Corrections from a newer list ------------------------------------------------------------

CHURCH = "Mit Directory Church"
CORRECTED_FIELDS = ("address_line", "country", "location")
# A pin closer than this to the list's is left where it is: the two differ only in rounding.
PIN_TOLERANCE_METRES = 20
EXAMPLES = 5


def update_churches(path: str | None = None, save: bool = False) -> dict:
	"""Correct the address, country and map pin of churches already in the directory from *path*.

	Only a church that came from this list, and that no one has verified or given Updates, is changed.
	A value is never blanked. An address that differs only in case, spacing or punctuation stays, and a
	pin moves only when it is more than PIN_TOLERANCE_METRES off. A church that two rows of the list
	give different values is left alone. Without *save* it changes nothing and prints what it would do.
	"""
	path = path or DEFAULT_FILE
	if not os.path.exists(path):
		frappe.throw(_("No church list at {0}. Put the CSV there, or pass path=...").format(path))
	save = frappe.utils.cint(save)
	changes, counts, held = _collect_corrections(path)
	examples = defaultdict(list)
	for name, fields in changes.items():
		for field in fields:
			counts[field] += 1
			if len(examples[field]) < EXAMPLES:
				examples[field].append(name)
	if save:
		counts["saved"], counts["errors"] = _save_corrections(changes)

	print(("Saved" if save else "Would change (run with save=1 to save)") + f": {len(changes)} churches.")
	for field in CORRECTED_FIELDS:
		print(f"  {field}: {counts[field]}, for example {', '.join(examples[field]) or 'none'}")
	print(
		f"Left alone: {counts['protected']} verified or updated by people, {counts['other_source']} from "
		f"another source, {counts['conflict']} with conflicting rows, {counts['unmatched']} rows with no "
		f"single match, {counts['same_address']} addresses that differ only in spacing or punctuation."
	)
	if save:
		print(f"{counts['errors']} errors (see Error Log).")
	counts["held"] = len(held)
	_report_held(held, path)
	return dict(counts)


def _collect_corrections(path: str) -> tuple[dict, defaultdict, list]:
	"""What each church of *path* would change to, as {church: {field: value}}, the counts of what was
	left alone, and the held rows."""
	counts = defaultdict(int)
	source = os.path.basename(path)
	protected = _protected_churches()
	countries = get_countries()
	proposed, conflicts, held = {}, set(), []
	with open(path, newline="", encoding="utf-8-sig") as f:
		for line, row in enumerate(csv.DictReader(f), start=2):
			values = {k: (row.get(k) or "").strip() or None for k in FIELDS}
			if not values["church_name"]:
				continue
			values["location"] = _point(values["location"])
			kind, match, reason = _classify(values)
			if kind == "hold":
				held.append(_held_row(line, values, match, reason))
				continue
			if not match:
				counts["unmatched"] += 1
				continue
			church = frappe.db.get_value(
				CHURCH, match.name, ["name", *CORRECTED_FIELDS, "data_source"], as_dict=True
			)
			if church.name in protected:
				counts["protected"] += 1
				continue
			if church.data_source != source:
				counts["other_source"] += 1
				continue
			country = find_country(values["country"], countries)
			if values["country"] and not country:
				held.append(_held_row(line, values, church, _unknown_country(values["country"])))
				continue
			fields = _corrections(church, {**values, "country": country}, counts)
			if church.name in proposed and proposed[church.name] != fields:
				conflicts.add(church.name)
			proposed.setdefault(church.name, fields)
	counts["conflict"] = len(conflicts)
	changes = {name: fields for name, fields in proposed.items() if fields and name not in conflicts}
	return changes, counts, held


def _protected_churches() -> set[str]:
	"""Churches that people have verified, given Updates, or edited in the desk."""
	names = set(
		frappe.get_all(
			CHURCH, or_filters={"last_verified": ["is", "set"], "verified_by": ["is", "set"]}, pluck="name"
		)
	)
	names.update(
		frappe.get_all("Mit Directory Church Info Change", filters={"parenttype": CHURCH}, pluck="parent")
	)
	names.update(
		frappe.get_all(
			"Version",
			filters={"ref_doctype": CHURCH, "owner": ["not in", ["Administrator", "Guest"]]},
			pluck="docname",
		)
	)
	return names


def _corrections(church, values: dict, counts: defaultdict) -> dict:
	"""The fields of *church* that the list's *values* correct."""
	fields = {}
	address = values["address_line"]
	if address and address != (church.address_line or ""):
		if _plain(address) == _plain(church.address_line):
			counts["same_address"] += 1
		else:
			fields["address_line"] = address
	if values["country"] and values["country"] != church.country:
		fields["country"] = values["country"]
	location = values["location"]
	if location and _metres_apart(location, church.location) > PIN_TOLERANCE_METRES:
		fields["location"] = location
	return fields


def _save_corrections(changes: dict) -> tuple[int, int]:
	"""Save each church with its corrections through its controller, so a church moved into a
	restricted country turns Private and its map pin flag is set. Returns (saved, errors)."""
	saved = errors = 0
	for name, fields in changes.items():
		try:
			doc = frappe.get_doc(CHURCH, name)
			doc.update(fields)
			doc.save(ignore_permissions=True)
			saved += 1
		except Exception:
			errors += 1
			frappe.log_error(title=f"Church correction: {name}")
		if saved and saved % COMMIT_EVERY == 0:
			frappe.db.commit()
	frappe.db.commit()
	return saved, errors


def _plain(text: str | None) -> str:
	"""*text* in lower case with only its letters and digits, for comparing addresses."""
	return "".join(ch for ch in (text or "").casefold() if ch.isalnum())


def _metres_apart(first: str, second: str | None) -> float:
	"""Roughly how far apart two Geolocation points are, or infinity when *second* has none."""
	try:
		lng1, lat1 = json.loads(first)["features"][0]["geometry"]["coordinates"][:2]
		lng2, lat2 = json.loads(second)["features"][0]["geometry"]["coordinates"][:2]
	except (TypeError, ValueError, KeyError, IndexError):
		return math.inf
	x = math.radians(float(lng2) - float(lng1)) * math.cos(math.radians((float(lat1) + float(lat2)) / 2))
	y = math.radians(float(lat2) - float(lat1))
	return math.hypot(x, y) * 6_371_000


# A row's pin this far from a church of the same name, city and state means a different church.
SAME_CHURCH_METRES = 1000
# ...unless the pin is this far off, when it is more likely wrong: the row is held for review.
HOLD_KM = 100
# A name no other church in the directory has is held from this distance.
HOLD_UNIQUE_NAME_KM = 25


def _classify(values: dict) -> tuple[str, dict | None, str | None]:
	"""What a list row is to the directory: ("match", church, None), ("new", None, None), or
	("hold", nearest church, reason) when it should be checked by a person first.

	A church whose pin is more than SAME_CHURCH_METRES from the row's is a different church. When every
	church of the row's name, city and state is that far, the row is a new church, but it is held when
	its pin is over HOLD_KM off (more likely a wrong pin), when its name is unique in the directory and
	it is over HOLD_UNIQUE_NAME_KM off, or when it has a street address (the same listing again, geocoded
	differently; a church listed only by its GPS pin is a church of its own).
	"""
	candidates = _candidates(values)
	near = [c for c in candidates if not _is_far(values["location"], c.location)]
	if near or not candidates:
		found = _pick(near, values["postal_code"], values["location"])
		if len(found) > 1:
			return "hold", found[0], _more_than_one()
		return ("match", found[0], None) if found else ("new", None, None)
	nearest = min(candidates, key=lambda c: _metres_apart(values["location"], c.location))
	km = _metres_apart(values["location"], nearest.location) / 1000
	nearest.km = round(km, 1)
	if km > HOLD_KM:
		return "hold", nearest, _("Pin over {0} km from the church of the same name").format(HOLD_KM)
	if km > HOLD_UNIQUE_NAME_KM and frappe.db.count(CHURCH, {"church_name": values["church_name"]}) == 1:
		return "hold", nearest, _("Unique name, pin over {0} km away").format(HOLD_UNIQUE_NAME_KM)
	if values["address_line"]:
		return "hold", nearest, _("Has a street address: likely the same church listed again")
	return "new", None, None


def _is_far(location: str | None, other: str | None) -> bool:
	"""Whether two pins are far enough apart to be different churches; without both, it cannot tell."""
	return bool(location and other) and _metres_apart(location, other) > SAME_CHURCH_METRES


def _candidates(values: dict) -> list:
	"""The directory churches with the row's name, city and state."""
	return frappe.get_all(
		CHURCH,
		filters={
			"church_name": values["church_name"],
			"city": values["city"] or ["is", "not set"],
			"state_province": values["state_province"] or ["is", "not set"],
		},
		fields=["name", "location", "postal_code", "info_sources", "visibility"],
	)


def _pick(candidates: list, postal_code: str | None, location: str | None) -> list:
	"""The churches of *candidates* that the row may refer to: none for a new church, one, or several
	when it is not clear.

	With a postal code, prefer those with the same code, else those with none (so a fresh code
	upgrades it instead of making a duplicate). Without, prefer those with no code. Among several, the
	one whose pin is within SAME_CHURCH_METRES of the row's."""
	blank = [c for c in candidates if not c.postal_code]
	if postal_code:
		found = [c for c in candidates if (c.postal_code or "") == postal_code] or blank
	else:
		found = blank or candidates
	return (len(found) > 1 and _pinned_at(found, location)) or found


def _pinned_at(candidates: list, location: str | None) -> list:
	"""The one church of *candidates* whose pin is where *location* is, as a list, or an empty list."""
	near = [c for c in candidates if location and _metres_apart(location, c.location) <= SAME_CHURCH_METRES]
	return near if len(near) == 1 else []


def _more_than_one() -> str:
	return _("Fits more than one church in the directory")


def _held_row(line: int, values: dict, church, reason: str) -> dict:
	"""A row for a person to check, with the church it is near or would change, if there is one."""
	return {
		"line": line,
		"church_name": values["church_name"],
		"city": values["city"] or "",
		"state_province": values["state_province"] or "",
		"km": church.km if church else None,
		"church": church.name if church else None,
		"reason": reason,
	}


def _unknown_country(country: str) -> str:
	return _("Country not known: {0}").format(country)


def _country_to_check(given: str | None, country: str | None, location: str | None, church) -> str | None:
	"""Why a person should check the row's country before the row is used, or None. *country* is the record
	that *given* names.

	A *church* that is there already keeps its country, which can be wrong. So a row must not add its pin
	to the public map when the list puts it in a restricted country, or in one that is not known."""
	if church and church.visibility == "Private":
		return None
	if church and is_restricted(country):
		return _("Public in the directory, but the list says {0}").format(country)
	if given and not country and (not church or (location and not church.location)):
		return _unknown_country(given)
	return None


def _report_held(held: list, path: str) -> None:
	"""Print the held rows, how many for each reason, and write them to <list>-held.csv beside the list."""
	if not held:
		return
	target = os.path.splitext(path)[0] + "-held.csv"
	with open(target, "w", newline="", encoding="utf-8") as f:
		writer = csv.DictWriter(f, fieldnames=list(held[0]))
		writer.writeheader()
		writer.writerows(held)
	print(f"Held {len(held)} rows for review, neither added nor used to change anything: see {target}")
	for reason, count in Counter(row["reason"] for row in held).most_common():
		print(f"  {count}: {reason}")
	for row in held:
		line, name, city, state = list(row.values())[:4]
		near = f", {row['km']} km from {row['church']}" if row.get("km") else ""
		print(f"  line {line}: {', '.join(filter(None, (name, city, state)))}{near}: {row['reason']}")


def take_bad_contacts(values: dict) -> list[tuple[str, str]]:
	"""Blank each email, phone or link of *values* that cannot be saved as one, and return them as (field,
	value) to keep as a note, so the record still saves. A website without a scheme gets https://."""
	for field, longest in (("website", 140), ("source_url", 500)):
		link = f"https://{values.get(field)}"
		if len(link) <= longest and _is_web_address(link):
			values[field] = link
	checks = {
		"email": lambda v: all(validate_email_address(e) for e in split_emails(v)),
		"phone": validate_phone_number,
		"website": _is_web_address,
		"source_url": _is_web_address,
	}
	bad = []
	for field, is_valid in checks.items():
		value = values.get(field)
		if value and not is_valid(value):
			bad.append((field, value))
			values[field] = None
	return bad


def _is_web_address(link: str) -> bool:
	"""Whether readers can follow *link* on the web. Frappe takes any scheme, and "n/a" after https://."""
	return bool(re.fullmatch(r"https?://[^\s/@]+\.[^\s/@]+(/\S*)?", link, re.IGNORECASE))


def _point(raw: str | None) -> str | None:
	"""The location as GeoJSON if it holds a usable point, else None.

	It may be GeoJSON already, or a point as "lng lat" text, with or without POINT( ) around it."""
	if not raw:
		return None
	text = raw.strip().upper().removeprefix("POINT").strip(" ()")
	parts = text.replace(",", " ").split()
	if len(parts) == 2:
		return _point_from(parts[1], parts[0])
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


def import_prophets_chambers(path: str | None = None) -> dict:
	"""Mark the churches in a list as offering a prophet's chamber to visiting missionaries.

	Each row is matched to a church already in the directory by its name, city and state (and
	by name alone when the list leaves the city out and only one church has that name). A
	church that is not there yet is added, Active, with its pin from lat and lng. Each church
	then gets a Prophet's Chamber accommodation unless it has one already, so the import is
	safe to re-run. A matched church with no map location gets its pin from the list too.
	A row whose country has to be checked first is held (see _country_to_check).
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
	countries = get_countries()
	source = os.path.basename(path)
	held = []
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
			location = _point_from(row.get("lat"), row.get("lng") or row.get("lon") or row.get("long"))
			found = _find_church(values, location)
			if len(found) > 1:
				held.append(_held_row(line, values, found[0], _more_than_one()))
				continue
			church = found[0] if found else None
			country = find_country(values["country"], countries)
			if reason := _country_to_check(values["country"], country, location, church):
				held.append(_held_row(line, values, church, reason))
				continue
			values["country"] = country

			try:
				written = _mark_prophets_chamber(church, values, location, source, counts)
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
	counts["held"] = len(held)
	_report_held(held, path)
	return counts


def _mark_prophets_chamber(church, values: dict, location: str | None, source: str, counts: dict) -> bool:
	"""Give *church* a prophet's chamber, or add the row's church with one. True if anything was saved.

	*counts* is updated only once the church has been saved."""
	if church:
		doc = frappe.get_doc("Mit Directory Church", church.name)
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

	if not church:
		doc.insert(ignore_permissions=True)
	elif pinned or marked:
		doc.save(ignore_permissions=True)

	if not church:
		counts["created"] += 1
	elif pinned:
		counts["pinned"] += 1
	counts["marked" if marked else "already"] += 1
	if not doc.location:
		counts["no_location"] += 1
	return not church or pinned or marked


def _find_church(values: dict, location: str | None) -> list:
	"""The churches in the directory that this row may name: none, one, or several when it is not
	clear."""
	filters = {"church_name": values["church_name"]}
	if values["city"]:
		filters["city"] = values["city"]
		if values["state_province"]:
			filters["state_province"] = values["state_province"]
	found = frappe.get_all(CHURCH, filters=filters, fields=["name", "location", "postal_code", "visibility"])
	if len(found) < 2:
		return found
	picked = _pick(found, values["postal_code"], location)
	# Without a city, a church of the name that has no postal code may be anywhere: only the pin can tell.
	if not values["city"] and any(not church.postal_code for church in picked):
		return _pinned_at(found, location) or found
	return picked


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
