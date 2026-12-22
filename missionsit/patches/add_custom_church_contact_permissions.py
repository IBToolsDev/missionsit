# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give customized church permissions the new rows at permission level 1.

A church's email, phone, notes, updates and places to stay moved to permission level 1, and the doctype
file gives each role that read them before a row at that level. Where an admin changed the permissions of
Mit Directory Church in Role Permission Manager, Frappe reads only those custom rows, so no role could read
these fields any more. Copy each level 1 row of the doctype file that the custom rows do not have.
"""

import frappe

CHURCH = "Mit Directory Church"


def execute():
	if not frappe.db.exists("Custom DocPerm", {"parent": CHURCH}):
		return

	for perm in frappe.get_all("DocPerm", filters={"parent": CHURCH, "permlevel": 1}, fields="*"):
		if not frappe.db.exists("Custom DocPerm", {"parent": CHURCH, "role": perm.role, "permlevel": 1}):
			# As frappe.permissions.copy_perms copies a row.
			frappe.new_doc("Custom DocPerm").update(perm).insert(ignore_permissions=True)
	frappe.clear_cache(doctype=CHURCH)
