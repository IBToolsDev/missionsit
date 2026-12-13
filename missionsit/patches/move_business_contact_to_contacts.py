# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move `Mit Tentmaker Business Contact` into the Contacts module as `Mit Contacts Business`.

Any missionary may keep business contacts, not only tentmakers, so they sit with the other people
a missionary knows, under the same rule: a Missionary reads only their own. This patch runs under
`pre_model_sync` so the rename lands before `sync_all` imports the new JSON. Otherwise migrate
would create an empty `Mit Contacts Business` and drop the old DocType as an orphan, leaving its
records in a table that nothing reads.

`rename_doc` renames the table and every Link and Dynamic Link to it, including the Tentmaker
sidebar's link. Set the module here as well, so the DocType is under Contacts even before the
JSON import sets it.
"""

import frappe

OLD, NEW = "Mit Tentmaker Business Contact", "Mit Contacts Business"


def execute():
	if frappe.db.exists("DocType", OLD) and not frappe.db.exists("DocType", NEW):
		frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)

	if frappe.db.exists("DocType", NEW):
		frappe.db.set_value("DocType", NEW, "module", "Mit Contacts", update_modified=False)
	frappe.db.commit()
