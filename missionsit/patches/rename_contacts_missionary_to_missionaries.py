# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename the `Mit Contacts Missionary` DocType to `Mit Contacts Missionaries`.

Each record is one missionary together with that missionary's contacts. This patch runs under
`pre_model_sync`, after `rename_peoples_to_contacts`, so the rename lands before `sync_all`
imports the new JSON. Otherwise migrate would create an empty `Mit Contacts Missionaries` and
drop the old DocType as an orphan, leaving its records in a table that nothing reads.

`rename_doc` renames the table and every Link, Dynamic Link and Table option that points at
it: the Link fields across the modules, the `Missionary` Number Card's `document_type`, the
Contacts sidebar and the rows of Blocked from Flow Knowledge. That card's `filters_json` names
no doctype, so it needs no re-import.

The two empty stubs `Mit Contacts Church` and `Mit Contacts Partnership Stage` need no patch:
their folders are gone, so migrate's `remove_orphan_doctypes` deletes them, and the
`after_migrate` hook `forget_missing_blocked_doctypes` drops their Flow rows.
"""

import frappe


def execute():
	old, new = "Mit Contacts Missionary", "Mit Contacts Missionaries"
	if not frappe.db.exists("DocType", old) or frappe.db.exists("DocType", new):
		return

	frappe.rename_doc("DocType", old, new, force=True, merge=False, show_alert=False)
	frappe.db.commit()
