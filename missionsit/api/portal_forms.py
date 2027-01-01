# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The forms of the Member Portal: one record to read, add or change, laid out as the desk form is.

A form comes from the DocType itself: its tabs, sections, columns and field rules. Reading and saving go
through Frappe's own checks, as on the desk: the member's roles, the app's permission hooks, permission levels
and each controller's validation. Nothing here ignores permissions. A field the member may not read is left
out, and one they may not change comes back read-only. Only the fields that changed are sent, and a save on
top of someone else's is refused.
"""

import frappe
from frappe import _
from frappe.desk.form.load import run_onload
from frappe.permissions import is_system_user

from missionsit.api import portal
from missionsit.mit_configs.editor import renderer
from missionsit.mit_configs.editor.api import extend_bootinfo

LAYOUT = {"Tab Break", "Section Break", "Column Break"}
VALUELESS = {*LAYOUT, "HTML", "Button", "Heading", "Fold", "Image", "Password"}
TABLES = ("Table", "Table MultiSelect")
# What the page needs of a field. Its label and description come translated.
PROPERTIES = (
	"fieldname", "fieldtype", "options", "reqd", "read_only", "hidden", "depends_on", "mandatory_depends_on",
	"read_only_depends_on", "collapsible", "collapsible_depends_on", "fetch_from", "fetch_if_empty",
	"set_only_once", "link_filters", "ignore_user_permissions", "non_negative", "precision", "length",
	"placeholder", "in_list_view", "bold", "sort_options", "max_height",
)  # fmt: skip
ROW_FIELDS = ("name", "idx")
DOC_FIELDS = ("name", "owner", "creation", "modified", "docstatus")
COMMENTS = 50


@frappe.whitelist(methods=["GET"])
def get_session() -> dict:
	"""What the desk's form scripts ask about the member: who they are, and what they may open or add."""
	portal._require_sign_in()
	names = frappe.get_all(
		"DocType", {"module": ["in", portal._app_modules()], "istable": 0, "issingle": 0}, pluck="name"
	)
	boot = frappe._dict()
	# Which DocTypes have the letter editor, and whose photos readers see, as the desk is told.
	extend_bootinfo(boot)
	return {
		"user": frappe.session.user,
		"full_name": frappe.utils.get_fullname(),
		"roles": frappe.get_roles(),
		"has_desk": is_system_user(),
		"can_read": [name for name in names if frappe.has_permission(name, "read")],
		"can_create": [name for name in names if frappe.has_permission(name, "create")],
		"currency": frappe.db.get_default("currency") or "USD",
		"boot": boot,
	}


@frappe.whitelist(methods=["GET"])
def get_form(
	doctype: str, name: str | None = None, copy_of: str | None = None, values: str | dict | None = None
) -> dict:
	"""The form of the record *name*. Without it, the form of a new record: with the DocType's defaults, what
	*values* gives, or what a copy of the record *copy_of* starts with."""
	meta = portal._readable(doctype)
	if name:
		doc = frappe.get_doc(doctype, name)
		doc.check_permission("read")
		run_onload(doc)
	else:
		if not frappe.has_permission(doctype, "create"):
			frappe.throw(
				_("You cannot add to {0}.").format(portal.get_label(doctype)), frappe.PermissionError
			)
		doc = _copy(doctype, copy_of) if copy_of else _blank(doctype)
		given = frappe.parse_json(values) if values else {}
		if not isinstance(given, dict):
			frappe.throw(_("These values cannot be read."))
		_apply(doc, {field: value for field, value in given.items() if not isinstance(value, list | dict)})
	return _form(meta, doc, is_new=not name)


@frappe.whitelist(methods=["POST"])
def save(doctype: str, values: str | dict, name: str | None = None, modified: str | None = None) -> dict:
	"""Save *values*, the fields that changed, on the record *name* or as a new one, and return its form.
	*modified* is when the member's copy was last saved: Frappe refuses the save if it has changed since."""
	portal._readable(doctype)
	values = frappe.parse_json(values)
	if not isinstance(values, dict):
		frappe.throw(_("These values cannot be read."))
	if name:
		doc = frappe.get_doc(doctype, name)
		doc.check_permission("write")
		if modified:
			doc.modified = modified
		_apply(doc, values)
		doc.save()
	else:
		doc = _blank(doctype)
		_apply(doc, values)
		doc.insert()
	# The save itself can take the record out of the member's reach, as when they pass it on to someone.
	if not frappe.has_permission(doctype, "read", doc=doc.name):
		return {"doctype": doctype, "name": doc.name, "is_out_of_reach": True}
	return get_form(doctype, doc.name)


@frappe.whitelist(methods=["GET"])
def get_related(doctype: str, name: str) -> dict:
	"""What belongs to a record beside its fields: the records that link to it, its files and, for an account
	with the desk, its comments."""
	meta = portal._readable(doctype)
	frappe.get_doc(doctype, name).check_permission("read")
	return {
		"connections": _connections(meta, name),
		"attachments": frappe.get_all(
			"File",
			filters={"attached_to_doctype": doctype, "attached_to_name": name},
			fields=["name", "file_name", "file_url", "is_private", "attached_to_field"],
			order_by="creation desc",
		),
		"comments": frappe.get_all(
			"Comment",
			filters={"reference_doctype": doctype, "reference_name": name, "comment_type": "Comment"},
			fields=["name", "comment_by", "comment_email", "content", "creation"],
			order_by="creation desc",
			limit=COMMENTS,
		)
		if is_system_user()
		else None,
	}


# --- The form ---------------------------------------------------------------------------------


def _form(meta, doc, is_new: bool) -> dict:
	may_write = is_new or bool(doc.has_permission("write"))
	read = _levels(doc, "read")
	write = _levels(doc, "write")
	fields = _fields(meta, read, write)
	tables = {}
	for df in fields:
		if df["fieldtype"] in TABLES:
			child = frappe.get_meta(df["options"])
			row_fields = _fields(child, read, write)
			tables[child.name] = {
				"fields": row_fields,
				"label": portal.get_label(child.name),
				"blank": _row_values(frappe.new_doc(child.name, as_dict=True), row_fields),
			}

	values = {"doctype": meta.name, **_row_values(doc, fields)}
	for df in fields:
		if df["fieldtype"] in TABLES:
			child_fields = tables[df["options"]]["fields"]
			values[df["fieldname"]] = [
				{
					"doctype": df["options"],
					**{key: row.get(key) for key in ROW_FIELDS},
					**_row_values(row, child_fields),
				}
				for row in doc.get(df["fieldname"]) or []
			]
	if not is_new:
		values |= {key: doc.get(key) for key in DOC_FIELDS}
		values["modified"] = str(doc.modified)
		values["__onload"] = doc.get("__onload") or {}

	letter = renderer.get_registry().get(meta.name)
	return {
		"doctype": meta.name,
		"label": portal.get_label(meta.name),
		"name": None if is_new else doc.name,
		"title": None if is_new else (doc.get(meta.title_field) if meta.title_field else None) or doc.name,
		"title_field": meta.title_field,
		"autoname": meta.autoname,
		"fields": fields,
		"tables": tables,
		"doc": values,
		"titles": _titles(meta, doc, fields, tables),
		"can": {
			"write": may_write,
			"create": bool(frappe.has_permission(meta.name, "create")),
			"delete": not is_new and bool(doc.has_permission("delete")),
			"print": not is_new and bool(doc.has_permission("print")),
		},
		"letter_field": letter["blocks_field"] if letter else None,
		"desk_url": frappe.utils.get_url_to_form(meta.name, doc.name)
		if not is_new and is_system_user()
		else None,
	}


def _levels(doc, ptype: str) -> set[int]:
	"""The permission levels of *doc* that the member has *ptype* on. Level 0 is checked with the record."""
	if frappe.session.user == "Administrator":
		return set(range(10))
	return {0, *doc.get_permlevel_access(ptype)}


def _is_secret(df) -> bool:
	"""Whether *df* holds the key of a link sent by email, which no form shows."""
	return bool(df.hidden) and df.fieldname.endswith("_key")


def _fields(meta, read: set[int], write: set[int]) -> list[dict]:
	"""The fields of *meta* the member may read, with what the page needs to draw them."""
	fields = []
	for df in meta.fields:
		level = df.permlevel or 0
		if df.fieldtype not in LAYOUT and (level not in read or df.fieldtype == "Password" or _is_secret(df)):
			continue
		field = {key: df.get(key) for key in PROPERTIES if df.get(key)}
		field["label"] = _(df.label) if df.label else ""
		if df.description:
			field["description"] = _(df.description)
		if level not in write:
			field["read_only"] = 1
		fields.append(field)
	return fields


def _row_values(doc, fields: list[dict]) -> dict:
	return {
		df["fieldname"]: doc.get(df["fieldname"])
		for df in fields
		if df["fieldtype"] not in VALUELESS and df["fieldtype"] not in TABLES
	}


def _titles(meta, doc, fields: list[dict], tables: dict) -> dict[str, dict[str, str]]:
	"""The names to show for the links in *doc* and its rows, by DocType and ID."""
	found = {}
	rows = [(fields, [doc])]
	rows += [
		(tables[df["options"]]["fields"], doc.get(df["fieldname"]) or [])
		for df in fields
		if df["fieldtype"] in TABLES
	]
	for row_fields, records in rows:
		for df in row_fields:
			for record in records:
				value = record.get(df["fieldname"]) if df["fieldtype"] in ("Link", "Dynamic Link") else None
				linked = record.get(df["options"]) if df["fieldtype"] == "Dynamic Link" else df.get("options")
				if value and linked:
					found.setdefault(linked, set()).add(value)
	titles = {linked: portal.get_names(linked, names) for linked, names in found.items()}
	return {linked: names for linked, names in titles.items() if names}


def _blank(doctype: str):
	"""A new record with its defaults. Made from a dict, as frappe.new_doc fails on a DocType that has a field
	named `update`."""
	return frappe.get_doc(frappe.new_doc(doctype, as_dict=True))


def _copy(doctype: str, name: str):
	"""A new record like *name*, without the fields the member may not read or the DocType does not copy."""
	source = frappe.get_doc(doctype, name)
	source.check_permission("read")
	source.apply_fieldlevel_read_permissions()
	return frappe.copy_doc(source)


# --- Saving -----------------------------------------------------------------------------------


def _apply(doc, values: dict) -> None:
	"""Set *values* on *doc*. Frappe puts back a field above the member's permission level when it saves."""
	for field, value in values.items():
		df = doc.meta.get_field(field)
		if not df or df.fieldtype in VALUELESS or _is_secret(df):
			continue
		if df.fieldtype in TABLES:
			_apply_rows(doc, df, value or [])
		else:
			doc.set(field, value)


def _apply_rows(doc, df, given: list[dict]) -> None:
	"""Make the rows of a table those in *given*, in that order. A row that is there already keeps what the
	member was not shown."""
	known = {row.name: row for row in doc.get(df.fieldname) or [] if row.name}
	child = frappe.get_meta(df.options)
	doc.set(df.fieldname, [])
	for values in given:
		shown = {
			field: value
			for field, value in values.items()
			if (cdf := child.get_field(field)) and cdf.fieldtype not in VALUELESS and not _is_secret(cdf)
		}
		row = known.pop(values.get("name"), None)
		if row:
			for field, value in {**shown, "idx": None}.items():
				row.set(field, value)
		doc.append(df.fieldname, row or shown)


# --- Beside the form --------------------------------------------------------------------------


def _connections(meta, name: str) -> list[dict]:
	"""The DocType's Connections, in their groups, each with how many records the member may read."""
	groups = {}
	modules = portal._app_modules()
	for link in meta.links:
		in_table = bool(link.is_child_table)
		doctype = link.parent_doctype if in_table else link.link_doctype
		if (
			link.hidden
			or not portal._is_listed(doctype, modules)
			or not frappe.has_permission(doctype, "read")
		):
			continue
		if in_table:
			names = frappe.get_list(
				doctype,
				filters=[[link.link_doctype, link.link_fieldname, "=", name]],
				pluck="name",
				distinct=True,
				limit_page_length=0,
			)
			filters, count = {"name": ["in", names or [""]]}, len(names)
		else:
			if link.link_fieldname not in frappe.get_meta(doctype).get_permitted_fieldnames():
				continue
			filters = {link.link_fieldname: name}
			count = portal._count_records(doctype, filters, None)
		groups.setdefault(link.group or "", []).append(
			{
				"doctype": doctype,
				"label": portal.get_label(doctype),
				"filters": filters,
				"count": count,
				# A new row of a table is added on its own record.
				"can_create": not in_table and bool(frappe.has_permission(doctype, "create")),
			}
		)
	return [{"label": _(group) if group else None, "links": links} for group, links in groups.items()]
