# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Carry the saved AI Settings and Editor over to Configs Settings, where they are the AI and Editor tabs.

Frappe cannot rename a Single, so this copies their stored values in tabSingles to the new name before the
models sync, and moves the rows of their tables (blocked doctypes, styles, blocks, doctypes) to the new parent.
Migrate then drops the old DocTypes as orphans. The fields keep their names, so every value moves as it is.
"""

import frappe

SETTINGS = "Mit Configs Settings"
OLD = ("Mit Configs AI Settings", "Mit Configs Editor")
TABLES = (
	"Mit Configs AI Blocked DocType",
	"Mit Configs Editor Style",
	"Mit Configs Editor Palette Block",
	"Mit Configs Editor Doctype",
)


def execute():
	stored = set(frappe.db.sql_list("select field from `tabSingles` where doctype = %s", SETTINGS))
	for old in OLD:
		for field, value in frappe.db.sql("select field, value from `tabSingles` where doctype = %s", old):
			if field == "name":  # a Single stores its own name, which the page loads as its name
				value = SETTINGS
			if field not in stored:
				frappe.db.sql(
					"insert into `tabSingles` (doctype, field, value) values (%s, %s, %s)",
					(SETTINGS, field, value),
				)
				stored.add(field)
		frappe.db.delete("Singles", {"doctype": old})
	for table in TABLES:
		if frappe.db.table_exists(table):
			frappe.db.sql(
				f"update `tab{table}` set parent = %s, parenttype = %s where parenttype in %s",
				(SETTINGS, SETTINGS, OLD),
			)
	frappe.clear_document_cache(SETTINGS, SETTINGS)
