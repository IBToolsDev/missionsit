# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move each Church Contact Log and Travel Log into `Mit Deputation Log`, as a Contact or a Travel log.

The two lists are now one, Logs, with a tab for each type. Each old record keeps its name, owner, dates and
missionary, and its attachments, comments and history move with it. A travel entry's notes join the shared
Notes, and one with no summary is named from its type and places.

This runs under `post_model_sync`, once the new DocType exists and while the old tables are still there.
Each moved row is deleted, so the patch is safe to run twice, and each old table is dropped once it is
empty. Migrate then removes the old DocTypes as orphans, because their folders are gone.
"""

import frappe

NEW = "Mit Deputation Log"
SERIES = "LOG-.YYYY.-.#####"
CONTACT = "Mit Deputation Church Contact Log"
TRAVEL = "Mit Deputation Travel Log"
COMMON = ("name", "owner", "creation", "modified", "modified_by", "missionary")
CONTACT_FIELDS = (
	"church",
	"summary",
	"direction",
	"contact_method",
	"contact_name",
	"contact_role",
	"notes",
	"meeting_request",
	"next_step",
	"next_step_date",
)
TRAVEL_FIELDS = (
	"expense_type",
	"church_visit",
	"schedule",
	"route_plan",
	"from_place",
	"to_place",
	"miles",
	"mileage_rate",
	"amount",
	"currency",
	"reimbursed",
	"reimbursed_by",
	"receipt",
	"notes",
)
# Records that point at a document by its doctype and name.
REFERENCES = (
	("File", "attached_to_doctype", "attached_to_name"),
	("Comment", "reference_doctype", "reference_name"),
	("Version", "ref_doctype", "docname"),
	("Communication", "reference_doctype", "reference_name"),
	("ToDo", "reference_type", "reference_name"),
)


def execute():
	if not frappe.db.table_exists(NEW):
		return
	for old, log_type, fields, date in (
		(CONTACT, "Contact", CONTACT_FIELDS, "contact_date"),
		(TRAVEL, "Travel", TRAVEL_FIELDS, "travel_date"),
	):
		if not frappe.db.table_exists(old):
			continue
		for row in frappe.db.sql(f"select * from `tab{old}`", as_dict=True):
			move(old, row, log_type, fields, date)
		if not frappe.db.sql(f"select count(*) from `tab{old}`")[0][0]:
			frappe.db.sql_ddl(f"drop table `tab{old}`")
	frappe.db.commit()


def move(old: str, row: dict, log_type: str, fields: tuple, date: str) -> None:
	"""Copy one old log into Logs, point its attachments and history at the copy, then delete it."""
	if not frappe.db.exists(NEW, row.name):
		values = {field: row.get(field) for field in COMMON + fields}
		doc = frappe.get_doc(
			{
				"doctype": NEW,
				**values,
				"naming_series": SERIES,
				"log_type": log_type,
				"log_date": row.get(date),
			}
		)
		if log_type == "Travel":
			doc.summary = get_travel_summary(row)
		doc.db_insert()
	for doctype, type_field, name_field in REFERENCES:
		if frappe.db.table_exists(doctype):
			frappe.db.set_value(
				doctype, {type_field: old, name_field: row.name}, type_field, NEW, update_modified=False
			)
	frappe.db.delete(old, {"name": row.name})


def get_travel_summary(row: dict) -> str:
	"""A travel entry's name in the list, such as "Mileage: Dayton to Akron"."""
	places = f"{row.from_place} to {row.to_place or ''}".strip() if row.get("from_place") else None
	return ": ".join(filter(None, [row.get("expense_type") or "Travel", places]))
