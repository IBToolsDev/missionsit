# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Member Portal module pages: the desk's modules, read-only, for a signed-in member.

The modules and the DocTypes in each come from the app's own sidebars, in the order of the
navbar, so the portal shows the same structure as the desk. Only those DocTypes can be read
through here, and every read goes through Frappe's permission checks: the member's roles, the
app's permission query conditions and permission levels. A member sees in the portal exactly
what they could see in the desk, and nothing more.
"""

import glob
import html
import json
import os
import re

import frappe
from frappe import _
from frappe.desk.link_title import get_link_titles
from frappe.model import get_permitted_fields
from frappe.utils import strip_html_tags
from frappe.utils.html_utils import sanitize_html

# Modules the portal leaves out: Overview is the desk's own home, and Web App is the portal.
SKIPPED_SIDEBARS = {"Overview", "Web App"}
LIST_PAGE = 20
LIST_COLUMNS = 4
TEXT_TYPES = {"Text Editor", "HTML Editor", "Markdown Editor", "Text", "Long Text", "Code", "JSON"}
# The portal shows these as HTML.
RICH_TYPES = ("Text Editor", "HTML Editor")
LINK_TYPES = ("Link", "Dynamic Link")
SKIPPED_TYPES = {
	"Section Break",
	"Column Break",
	"Tab Break",
	"HTML",
	"Button",
	"Password",
	"Fold",
	"Heading",
	"Image",
	"Signature",
}


@frappe.whitelist()
def get_modules() -> list[dict]:
	"""The modules this member can open, each with the DocTypes in it they can read. A module whose own
	DocTypes are all closed to them stays out: Deputation lists churches too, but those are the Directory's."""
	_require_sign_in()
	modules = []
	for sidebar in _app_sidebars():
		doctypes = [d for d in sidebar["doctypes"] if frappe.has_permission(d["doctype"], "read")]
		if any(frappe.get_meta(d["doctype"]).module == sidebar["module"] for d in doctypes):
			modules.append({**sidebar, "doctypes": doctypes})
	return modules


@frappe.whitelist()
def get_records(doctype: str, search: str | None = None, start: int = 0) -> dict:
	"""One page of *doctype*'s records the member may read, newest first, with the columns
	the desk shows in its list view."""
	meta = _readable(doctype)
	columns = _list_columns(meta)
	shown = [meta.get_field(c["fieldname"]) for c in columns]
	if meta.title_field:
		shown.append(meta.get_field(meta.title_field))
	money = [df for df in shown if df.fieldtype == "Currency"]
	currency_fields = [df.options for df in money if meta.has_field(df.options or "")]

	rows = frappe.get_list(
		doctype,
		or_filters=_search_filters(meta, shown, search.strip()) if search else None,
		fields=list(dict.fromkeys(["name", "modified", *[df.fieldname for df in shown], *currency_fields])),
		order_by="modified desc",
		start=int(start),
		page_length=LIST_PAGE + 1,
	)
	for row in rows[:LIST_PAGE]:
		row.can_open = bool(frappe.has_permission(doctype, "read", doc=row.name))
		# With the sign of the record's own currency, which may not be the site's.
		for df in money:
			row[df.fieldname] = frappe.format_value(row[df.fieldname], df, frappe._dict(row, doctype=doctype))
	return {
		"doctype": doctype,
		"title_field": meta.title_field or "name",
		"columns": columns,
		"rows": _with_titles(shown, rows[:LIST_PAGE]),
		"more": len(rows) > LIST_PAGE,
	}


@frappe.whitelist()
def get_record(doctype: str, name: str) -> dict:
	"""One record as read-only sections of label and value, keeping only the fields the member
	may read."""
	meta = _readable(doctype)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	named = _with_titles(meta.fields, [doc.as_dict()])[0]

	sections, current = [], {"label": None, "fields": []}
	for df in meta.fields:
		if df.fieldtype in ("Section Break", "Tab Break"):
			# A section with no heading carries on the one above it, as it looks in the desk.
			if df.fieldtype == "Section Break" and not df.label and current["label"]:
				continue
			if current["fields"]:
				sections.append(current)
			current = {"label": _(df.label) if df.label else None, "fields": []}
			continue
		if df.hidden or df.fieldtype in SKIPPED_TYPES or df.fieldname == "naming_series":
			continue
		if not doc.has_permlevel_access_to(df.fieldname, df, permission_type="read"):
			continue
		value = doc.get(df.fieldname)
		if value in (None, "", []) or (df.fieldtype == "Check" and not value):
			continue
		entry = {"fieldname": df.fieldname, "label": _(df.label), "fieldtype": df.fieldtype, "options": df.options}
		if df.fieldtype in ("Table", "Table MultiSelect"):
			entry.update(_table(df, value))
		elif df.fieldtype in ("Attach", "Attach Image"):
			# Only files anyone may load; a private file would show as a broken link.
			if not str(value).startswith("/files/"):
				continue
			entry["value"] = value
		elif df.fieldtype == "Check":
			entry["value"] = _("Yes")
		elif df.fieldtype == "Geolocation":
			entry["value"] = _points(value)
			if not entry["value"]:
				continue
		elif df.fieldtype in LINK_TYPES:
			entry["value"] = named[df.fieldname]
		elif df.fieldtype in RICH_TYPES:
			entry["value"] = sanitize_html(value, always_sanitize=True)
		else:
			entry["value"] = _format(value, df, doc)
		current["fields"].append(entry)
	if current["fields"]:
		sections.append(current)

	user_type = frappe.db.get_value("User", frappe.session.user, "user_type")
	return {
		"doctype": doctype,
		"name": doc.name,
		"title": (named.get(meta.title_field) if meta.title_field else None) or doc.name,
		"modified": str(doc.modified),
		"sections": sections,
		"desk_url": frappe.utils.get_url_to_form(doctype, doc.name) if user_type == "System User" else None,
	}


# --- Helpers ---------------------------------------------------------------------------------


def _format(value, df, doc):
	"""*value* of the field *df* as the desk writes it. The page shows a small text as plain lines, so a line
	break in it, which Frappe writes as <br>, stays a line break."""
	if df.fieldtype == "Small Text":
		return re.sub(r"<br\s*/?>", "\n", value or "")
	return value if df.fieldtype in TEXT_TYPES else frappe.format_value(value, df, doc)


def _linked_doctype(df, row) -> str | None:
	return df.options if df.fieldtype == "Link" else row.get(df.options)


def _get_title_field(doctype: str) -> str | None:
	"""The field with the title that a link to *doctype* shows, or None when the member may not read it. Who
	may only choose a record, as a Trip Leader does a missionary, reads its title too."""
	meta = frappe.get_meta(doctype)
	if not meta.show_title_field_in_link or not any(
		frappe.has_permission(doctype, ptype) for ptype in ("read", "select")
	):
		return None
	return meta.title_field if meta.title_field in get_permitted_fields(doctype) else None


def _with_titles(fields: list, rows: list[dict]) -> list[dict]:
	"""*rows*, with the title of each linked record in place of its code such as SUP-00015: of the records that
	the member may read or choose, and the ones that the record itself keeps, as a gift does its supporter's."""
	links = [df for df in fields if df.fieldtype in LINK_TYPES]
	names = {}
	for row in rows:
		for df in links:
			if row.get(df.fieldname):
				names.setdefault(_linked_doctype(df, row), set()).add(row[df.fieldname])
	titles = {}
	for doctype, linked in names.items():
		if title_field := _get_title_field(doctype):
			titles[doctype] = get_link_titles(doctype, title_field, linked)
	kept = {df.fetch_from: df.fieldname for df in fields if df.fetch_from}
	for row in rows:
		for df in links:
			name = row.get(df.fieldname)
			doctype = _linked_doctype(df, row)
			own = kept.get(f"{df.fieldname}.{frappe.get_meta(doctype).title_field}") if name else None
			row[df.fieldname] = titles.get(doctype, {}).get(name) or row.get(own) or name
	return rows


def _search_filters(meta, shown: list, search: str) -> list[list]:
	"""The records with *search* in their title. Where the title is a link, or the list has none, a linked
	record's title counts too, so that a gift is found by its giver."""
	like = ["like", f"%{search}%"]
	title = meta.get_field(meta.title_field) if meta.title_field else None
	filters = [[meta.title_field or "name", *like]]
	for df in [title] if title else shown:
		if df.fieldtype == "Link" and (title_field := _get_title_field(df.options)):
			# An empty list would find the records that name nobody.
			if found := frappe.get_list(df.options, filters={title_field: like}, pluck="name", limit=0):
				filters.append([df.fieldname, "in", found])
	return filters


def _points(geojson) -> list[dict]:
	"""The map points in a Geolocation field's *geojson*, as lat and lng."""
	try:
		data = json.loads(geojson) if isinstance(geojson, str) else geojson
		features = data.get("features") or []
	except (ValueError, AttributeError):
		return []
	points = []
	for feature in features:
		geometry = (feature or {}).get("geometry") or {}
		coordinates = geometry.get("coordinates") or []
		if geometry.get("type") == "Point" and len(coordinates) >= 2:
			points.append({"lat": float(coordinates[1]), "lng": float(coordinates[0])})
	return points


def _require_sign_in():
	if frappe.session.user == "Guest":
		frappe.throw(_("Sign in to open the Member Portal."), frappe.PermissionError)


def _app_sidebars() -> list[dict]:
	"""The app's sidebars that link to its own DocTypes, in the navbar's order."""
	app_path = frappe.get_app_path("missionsit")
	modules = set(frappe.get_all("Module Def", filters={"app_name": "missionsit"}, pluck="name"))
	order = _dock_order(app_path)

	sidebars = []
	for path in glob.glob(os.path.join(app_path, "*", "sidebar", "*", "*.json")):
		with open(path) as f:
			doc = json.load(f)
		if doc.get("doctype") != "Sidebar" or doc["name"] in SKIPPED_SIDEBARS:
			continue
		doctypes, seen = [], set()
		for item in doc.get("items", []):
			doctype = item.get("link_to")
			if item.get("type") != "Link" or item.get("link_type") != "DocType" or doctype in seen:
				continue
			meta = frappe.get_meta(doctype) if frappe.db.exists("DocType", doctype) else None
			if not meta or meta.module not in modules or meta.istable or meta.issingle:
				continue
			seen.add(doctype)
			doctypes.append({"doctype": doctype, "label": _(item.get("label") or doctype)})
		if doctypes:
			sidebars.append(
				{
					"name": doc["name"],
					"title": _(doc.get("title") or doc["name"]),
					"slug": frappe.scrub(doc["name"]).replace("_", "-"),
					"module": doc["module"],
					"icon": doc.get("header_icon"),
					"doctypes": doctypes,
				}
			)
	return sorted(sidebars, key=lambda s: (order.get(s["name"], len(order)), s["title"]))


def _dock_order(app_path: str) -> dict[str, int]:
	try:
		with open(os.path.join(app_path, "dock", "missionsit", "missionsit.json")) as f:
			items = json.load(f).get("items", [])
	except (OSError, ValueError):
		return {}
	return {item.get("link_to"): i for i, item in enumerate(items)}


def _readable(doctype: str):
	"""*doctype*'s meta, if it is one of the portal's DocTypes and the member may read it."""
	_require_sign_in()
	allowed = {d["doctype"] for s in _app_sidebars() for d in s["doctypes"]}
	if doctype not in allowed:
		frappe.throw(_("{0} is not part of the Member Portal.").format(doctype), frappe.PermissionError)
	if not frappe.has_permission(doctype, "read"):
		frappe.throw(_("You do not have access to {0}.").format(_(doctype)), frappe.PermissionError)
	return frappe.get_meta(doctype)


def _list_columns(meta) -> list[dict]:
	"""The DocType's list-view fields, without the ones a short row cannot show."""
	columns = []
	for df in meta.fields:
		if not df.in_list_view or df.hidden or df.fieldtype in SKIPPED_TYPES | TEXT_TYPES:
			continue
		if df.fieldtype in ("Table", "Table MultiSelect", "Attach", "Attach Image") or df.permlevel:
			continue
		if df.fieldname == meta.title_field:
			continue
		columns.append({"fieldname": df.fieldname, "label": _(df.label), "fieldtype": df.fieldtype, "options": df.options})
		if len(columns) == LIST_COLUMNS:
			break
	return columns


def _table(df, rows) -> dict:
	"""A child table as a few columns of formatted values."""
	child = frappe.get_meta(df.options)
	cols = [
		c
		for c in child.fields
		# A Text Editor column, such as a mailing address, is short enough to show as one line.
		if c.in_list_view and not c.hidden and c.fieldtype not in SKIPPED_TYPES | TEXT_TYPES - {"Text Editor"}
	][:LIST_COLUMNS]
	named = _with_titles(cols, [row.as_dict() for row in rows])
	return {
		"columns": [{"fieldname": c.fieldname, "label": _(c.label)} for c in cols],
		"rows": [{c.fieldname: _cell(c, row) for c in cols} for row in named],
	}


def _cell(df, row) -> str:
	if df.fieldtype != "Text Editor":
		return _format(row.get(df.fieldname), df, row)
	lines = re.sub(r"<br\s*/?>|</p>|</div>", "\n", row.get(df.fieldname) or "")
	return ", ".join(line.strip() for line in html.unescape(strip_html_tags(lines)).splitlines() if line.strip())
