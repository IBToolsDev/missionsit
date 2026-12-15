# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move `Mit Contacts Organization` into the Deputation module as `Mit Deputation Organization`.

An organization is a sending church, agency or mission board that a missionary works under, so it sits
with the churches and the rest of deputation. Contacts keeps the people. This patch runs under
`pre_model_sync` so the rename lands before `sync_all` imports the new JSON. Otherwise migrate would
create an empty `Mit Deputation Organization` and drop the old DocType as an orphan, leaving its records
in a table that nothing reads, and every Link to it would point at nothing.

`rename_doc` renames the table and every Link and Dynamic Link to it, including the sidebar link. Set the
module here as well, so the DocType is under Deputation even before the JSON import sets it.
"""

import frappe

OLD, NEW = "Mit Contacts Organization", "Mit Deputation Organization"


def execute():
	if frappe.db.exists("DocType", OLD) and not frappe.db.exists("DocType", NEW):
		frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)

	if frappe.db.exists("DocType", NEW):
		frappe.db.set_value("DocType", NEW, "module", "Mit Deputation", update_modified=False)
	frappe.db.commit()
