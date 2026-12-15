# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move `Mit Contacts Interaction` into the Correspondence module as `Mit Correspondence Interaction`.

An interaction is something a missionary did, a call, a letter or a visit, so it sits with the other
records of what was sent and said. Contacts keeps the people. This patch runs under `pre_model_sync`
so the rename lands before `sync_all` imports the new JSON. Otherwise migrate would create an empty
`Mit Correspondence Interaction` and drop the old DocType as an orphan, leaving its records in a table
that nothing reads.

`rename_doc` renames the table and every Link and Dynamic Link to it, including the sidebar link.
Set the module here as well, so the DocType is under Correspondence even before the JSON import sets it.
"""

import frappe

OLD, NEW = "Mit Contacts Interaction", "Mit Correspondence Interaction"


def execute():
	if frappe.db.exists("DocType", OLD) and not frappe.db.exists("DocType", NEW):
		frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)

	if frappe.db.exists("DocType", NEW):
		frappe.db.set_value("DocType", NEW, "module", "Mit Correspondence", update_modified=False)
	frappe.db.commit()
