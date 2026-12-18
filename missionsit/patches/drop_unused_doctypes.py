# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Drop the tables of three doctypes that earlier renames left behind with nothing using them.

Mit Prayer Letter, Mit Helps Articles and Mit Deputation Churches had no list, no link and no records.
Migrate removes them as orphan DocTypes because their folders are gone, but it leaves their tables.
A table that still holds rows is kept, so no one loses data.
"""

import frappe

UNUSED = ("Mit Prayer Letter", "Mit Helps Articles", "Mit Deputation Churches")


def execute():
	for doctype in UNUSED:
		if frappe.db.table_exists(doctype) and not frappe.db.count(doctype):
			frappe.db.sql_ddl(f"DROP TABLE `tab{doctype}`")
