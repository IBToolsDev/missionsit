# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Member Portal module pages: the desk's modules for a signed-in member, each opening on its own Home.

The modules and the DocTypes in each come from the app's own sidebars, in the order of the
navbar, so the portal shows the same structure as the desk. A module's Home is the desk page's own
payload, drawn by the same script. Only this app's DocTypes can be read through here, and every read goes
through Frappe's permission checks: the member's roles, the app's permission query conditions and
permission levels. A member sees in the portal exactly what they could see in the desk, and nothing more.

Records open, and are added and changed, in the forms of portal_forms.py. What changes a record straight from
a Home (a row's action, a switch) is for an account with the desk; for any other account get_home leaves it out.
"""

import glob
import json
import os

import frappe
from frappe import _
from frappe.permissions import is_system_user

from missionsit import module_home as mh

WORK = "missions/portal/work"
# A church or agency account is one of these roles, and User Permissions name its churches.
ACCOUNT_LINKS = ("Mit Directory Church", "Mit Directory Organizations")
LIST_PAGE = 20
LIST_COLUMNS = 4
# What a list filter may ask, as the Homes and the sidebars write them.
OPERATORS = {"=", "!=", ">", ">=", "<", "<=", "in", "not in", "like", "not like", "between", "is"}
STANDARD_FIELDS = {
	"name": "ID",
	"creation": "Created On",
	"modified": "Last Updated On",
	"owner": "Created By",
}
# A filter that names more values than this says how many instead.
VALUES_SHOWN = 3
TEXT_TYPES = {"Text Editor", "HTML Editor", "Markdown Editor", "Text", "Long Text", "Code", "JSON"}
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


def get_account_home_page(user: str) -> str | None:
	"""get_website_user_home_page hook: Your work in the portal for a church or agency account, or None for
	Frappe's own choice. ChurchIt gives its members the Church User role too, so beside it such an account is
	one whose User Permissions name a church or an organization."""
	roles = set(frappe.get_roles(user))
	if is_system_user(user) or not roles & {"Church User", "Agency User"}:
		return None
	if "Agency User" in roles or "churchit" not in frappe.get_installed_apps():
		return WORK
	return WORK if frappe.db.exists("User Permission", {"user": user, "allow": ["in", ACCOUNT_LINKS]}) else None


@frappe.whitelist()
def get_modules() -> list[dict]:
	"""The modules this member can open, each with the DocTypes in it they can read."""
	_require_sign_in()
	modules = []
	for sidebar in _app_sidebars():
		doctypes = [
			{**d, "can_create": bool(frappe.has_permission(d["doctype"], "create"))}
			for d in sidebar["doctypes"]
			if frappe.has_permission(d["doctype"], "read")
		]
		if doctypes and _has_work(sidebar, doctypes):
			modules.append({**sidebar, "doctypes": doctypes})
	return modules


def _has_work(sidebar: dict, readable: list[dict]) -> bool:
	"""Whether *readable* has a DocType of the sidebar's own module. A menu also links to DocTypes of other
	modules, such as the churches in Deputation, and those alone would open an empty Home. The Overview has none
	of its own."""
	own = {
		d["doctype"]
		for d in sidebar["doctypes"]
		if frappe.get_meta(d["doctype"]).module == sidebar["module"]
	}
	return not own or any(d["doctype"] in own for d in readable)


@frappe.whitelist(methods=["GET"])
def get_home(module: str) -> dict:
	"""The Home of *module*, by its slug: the desk page's own payload, and under `lists` the DocTypes in it that
	open in the portal. An account without the desk gets it without the changes that only the desk's Home makes."""
	found = next((m for m in get_modules() if m["slug"] == module), None)
	if not found:
		frappe.throw(_("This part of the portal is not open to you"), frappe.PermissionError)
	folder, page = frappe.scrub(found["module"]), frappe.scrub(found["name"])
	method = "get_dashboard" if found["name"] == "Overview" else "get_home"
	has_desk = is_system_user()
	frappe.flags.only_readable_names = not has_desk
	try:
		home = frappe.get_attr(f"missionsit.{folder}.page.{page}.{page}.{method}")()
	finally:
		frappe.flags.only_readable_names = False

	modules = _app_modules()
	lists = {doctype for doctype in _doctypes_in(home) if _is_listed(doctype, modules) and mh.can_read(doctype)}
	if not has_desk:
		home = _without_desk(home, lists)
		home["actions"] = [a for a in home.get("actions") or [] if a.get("url") or a.get("copy") or a.get("doctype")]
		for part in ("attention", "links", "cards"):
			if part in home:
				home[part] = [row for row in home[part] if row.get("doctype") or row.get("document_type")]
		if home.get("prayers"):
			home["prayers"]["read_only"] = True
	return {**home, "lists": sorted(lists)}


@frappe.whitelist()
def get_records(
	doctype: str, search: str | None = None, start: int = 0, filters: str | dict | None = None
) -> dict:
	"""One page of *doctype*'s records the member may read, newest first, with the columns
	the desk shows in its list view. *filters* are the ones a Home opens its lists with."""
	meta = _readable(doctype)
	conditions, asked = _list_filters(meta, filters)
	columns = _list_columns(meta)
	fields = ["name", "modified", *[c["fieldname"] for c in columns]]
	title = meta.title_field if meta.title_field and meta.title_field not in fields else None
	if title:
		fields.append(title)

	or_filters = _search_filters(meta, columns, search.strip()) if search else None
	rows = frappe.get_list(
		doctype,
		filters=conditions,
		or_filters=or_filters,
		fields=fields,
		order_by="modified desc",
		start=int(start),
		page_length=LIST_PAGE + 1,
	)
	for field in {*(c["fieldname"] for c in columns if c["fieldtype"] == "Link"), title} - {None}:
		names = _link_names(doctype, field, [row.get(field) for row in rows])
		for row in rows:
			row[field] = names.get(row.get(field), row.get(field))
	return {
		"doctype": doctype,
		"label": get_label(doctype),
		"title_field": meta.title_field or "name",
		"columns": columns,
		"filters": asked,
		"rows": rows[:LIST_PAGE],
		"more": len(rows) > LIST_PAGE,
		"can_create": bool(frappe.has_permission(doctype, "create")),
		# Counted once, for the first page.
		"total": None if int(start) else _count_records(doctype, conditions, or_filters),
	}


def _count_records(doctype: str, filters: dict, or_filters: list | None) -> int:
	"""How many records of *doctype* match that the member may read."""
	found = frappe.get_list(
		doctype,
		filters=filters,
		or_filters=or_filters,
		fields=[{"COUNT": "*", "as": "total"}],
		order_by=None,
		limit_page_length=0,
	)
	return found[0].total if found else 0


def _list_filters(meta, filters: str | dict | None) -> tuple[dict, list[dict]]:
	"""*filters* as get_list takes them, and each as a label and text for the page. Only a field that the
	member may read can be asked about, as a filter also tells what a field holds."""
	asked = frappe.parse_json(filters) if filters else {}
	if not isinstance(asked, dict):
		frappe.throw(_("These filters cannot be read."))
	permitted = {*meta.get_permitted_fieldnames(), *STANDARD_FIELDS}
	conditions, shown = {}, []
	for field, condition in asked.items():
		operator, value = condition if isinstance(condition, list) and len(condition) == 2 else ("=", condition)
		operator = str(operator).lower()
		if field not in permitted or operator not in OPERATORS or isinstance(value, dict):
			frappe.throw(_("This list cannot be filtered by {0}.").format(field), frappe.PermissionError)
		conditions[field] = [operator, value]
		df = meta.get_field(field)
		shown.append(
			{"label": _(df.label if df else STANDARD_FIELDS[field]), "text": _filter_text(meta, df, operator, value)}
		)
	return conditions, shown


def _filter_text(meta, df, operator: str, value) -> str:
	"""What a filter on the field *df* asks for, in words."""
	if operator == "is":
		return _("set") if value == "set" else _("not set")
	values = value if isinstance(value, list) else [value]
	if operator in ("in", "not in") and len(values) > VALUES_SHOWN:
		text = _("{0} chosen").format(len(values))
	else:
		texts = [_filter_value(meta, df, v) for v in values]
		if operator == "between":
			# The Homes write "up to a day" as a range from long ago, which leaves out records with no date.
			since_ever = str(values[0]) <= "2000-01-01"
			return _("up to {0}").format(texts[-1]) if since_ever else _("{0} to {1}").format(texts[0], texts[-1])
		text = ", ".join(texts)
	words = {
		"!=": _("not {0}"),
		"not in": _("not {0}"),
		"not like": _("not {0}"),
		">": _("more than {0}"),
		">=": _("{0} or more"),
		"<": _("less than {0}"),
		"<=": _("{0} or less"),
	}
	if (df.fieldtype if df else "Datetime") in ("Date", "Datetime"):
		words |= {">": _("after {0}"), ">=": _("from {0}"), "<": _("before {0}"), "<=": _("up to {0}")}
	return words[operator].format(text) if operator in words else text


def _filter_value(meta, df, value) -> str:
	fieldtype = df.fieldtype if df else None
	if fieldtype == "Check":
		return _("Yes") if frappe.utils.cint(value) else _("No")
	if fieldtype == "Link":
		return _link_names(meta.name, df.fieldname, [value]).get(value) or str(value)
	if fieldtype in ("Date", "Datetime") or (not df and str(value)[:4].isdigit()):
		return frappe.utils.formatdate(value)
	return _(str(value)) if fieldtype == "Select" else str(value)


def _search_filters(meta, columns: list[dict], search: str) -> list[list]:
	"""What finds *search* in a list: the title of a record, or the name that a link in one of *columns* shows,
	such as the giver of a gift. Only the linked records that the member may read are searched."""
	like = ["like", f"%{search}%"]
	found = [[meta.title_field or "name", *like]]
	for column in columns:
		linked = frappe.get_meta(column["options"]) if column["fieldtype"] == "Link" else None
		if not linked or not (linked.show_title_field_in_link and linked.title_field):
			continue
		if not frappe.has_permission(linked.name, "read"):
			continue
		names = frappe.get_list(
			linked.name, filters={linked.title_field: like}, pluck="name", limit_page_length=0
		)
		if names:
			found.append([column["fieldname"], "in", names])
	return found


def _link_names(doctype: str, field: str, names) -> dict[str, str]:
	"""The names that the link *field* shows for *names*. Empty for any other field."""
	df = frappe.get_meta(doctype).get_field(field)
	return get_names(df.options, names) if df and df.fieldtype == "Link" else {}


def get_names(linked: str, names) -> dict[str, str]:
	"""The names that a link to *linked* shows for the IDs in *names*. A member without the desk gets only
	those of records they may read, and sees the ID of any other."""
	meta = frappe.get_meta(linked)
	found = mh.titles(linked, meta.title_field, names) if meta.show_title_field_in_link else {}
	if not found or is_system_user():
		return found
	return {name: title for name, title in found.items() if frappe.has_permission(linked, "read", doc=name)}


# --- Helpers ---------------------------------------------------------------------------------


def get_label(doctype: str) -> str:
	"""What the portal calls *doctype*: its name without the app's and its module's, such as Supporter for Mit
	Contacts Supporter."""
	module = frappe.get_meta(doctype).module
	return _(doctype.removeprefix(f"{module} ").removeprefix("Mit "))


def _require_sign_in():
	if frappe.session.user == "Guest":
		frappe.throw(_("Sign in to open the Member Portal."), frappe.PermissionError)


def _app_modules() -> set[str]:
	return set(frappe.get_all("Module Def", filters={"app_name": "missionsit"}, pluck="name"))


def _is_listed(doctype: str | None, modules: set[str]) -> bool:
	"""Whether the portal shows lists of *doctype*: one of this app's (*modules*), with records of its own."""
	if not doctype or not frappe.db.exists("DocType", doctype):
		return False
	meta = frappe.get_meta(doctype)
	return meta.module in modules and not meta.istable and not meta.issingle


def _doctypes_in(value) -> set[str]:
	"""Every DocType that a Home's payload names."""
	if isinstance(value, dict):
		own = {value.get("doctype"), value.get("document_type")} - {None, ""}
		return own.union(*(_doctypes_in(v) for v in value.values()))
	if isinstance(value, list | tuple):
		return set().union(*(_doctypes_in(v) for v in value))
	return set()


def _without_desk(value, lists: set[str]):
	"""A Home's payload for an account without the desk: no row's action or switch changes a record, and only
	the DocTypes in *lists* open."""
	if isinstance(value, list | tuple):
		return [_without_desk(v, lists) for v in value]
	if not isinstance(value, dict):
		return value
	kept = {key: _without_desk(v, lists) for key, v in value.items() if key not in ("action", "method")}
	for key in ("doctype", "document_type"):
		if kept.get(key) and kept[key] not in lists:
			kept[key] = None
	if "can_edit" in kept:
		kept["can_edit"] = False
	return kept


def _app_sidebars() -> list[dict]:
	"""The app's sidebars that link to its own DocTypes, in the navbar's order."""
	app_path = frappe.get_app_path("missionsit")
	modules = _app_modules()
	order = _dock_order(app_path)

	sidebars = []
	for path in glob.glob(os.path.join(app_path, "*", "sidebar", "*", "*.json")):
		with open(path) as f:
			doc = json.load(f)
		if doc.get("doctype") != "Sidebar":
			continue
		doctypes, seen, section = [], set(), None
		for item in doc.get("items", []):
			if item.get("type") == "Section Break":
				section = item.get("label")
			doctype = item.get("link_to")
			if item.get("type") != "Link" or item.get("link_type") != "DocType" or doctype in seen:
				continue
			if item.get("hidden") or not _is_listed(doctype, modules):
				continue
			seen.add(doctype)
			doctypes.append(
				{
					"doctype": doctype,
					"label": _(item.get("label") or doctype),
					"icon": item.get("icon"),
					"section": _(section) if section else None,
					"filters": _sidebar_filters(item.get("filters")),
				}
			)
		if doctypes:
			sidebars.append(
				{
					"name": doc["name"],
					"module": doc["module"],
					"title": _(doc.get("title") or doc["name"]),
					"slug": frappe.scrub(doc["name"]).replace("_", "-"),
					"icon": doc.get("header_icon"),
					"doctypes": doctypes,
				}
			)
	return sorted(sidebars, key=lambda s: (order.get(s["name"], len(order)), s["title"]))


def _sidebar_filters(filters: str | None) -> dict:
	"""A sidebar item's filters, a list of [doctype, field, operator, value], as get_records takes them."""
	return {
		field: value if operator == "=" else [operator, value]
		for _doctype, field, operator, value, *_rest in frappe.parse_json(filters or "[]")
	}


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
	if not _is_listed(doctype, _app_modules()):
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
