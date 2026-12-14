# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename `Mit Deputation Organization` to `Mit Directory Organizations`, in the Directory module.

Missionaries, teams, churches and trips all name an organization, so the organizations sit in the
Directory next to them. This patch runs under `pre_model_sync`, so the records and every Link to them
move before `sync_all` imports the new JSON. Otherwise migrate would create an empty
`Mit Directory Organizations` and leave the records in a table that nothing reads.

`rename_doc` renames the table and every Link and Dynamic Link that points at it, including the
sidebar links. It keeps the old names of the record's Property Setters and leaves each user's saved list
settings on the old name, so both are moved after it.
"""

import frappe
from frappe.model.utils.user_settings import clear_user_settings_cache, sync_user_settings

OLD, NEW = "Mit Deputation Organization", "Mit Directory Organizations"


def execute():
	if not frappe.db.exists("DocType", OLD) or frappe.db.exists("DocType", NEW):
		return

	frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)
	frappe.db.set_value("DocType", NEW, "module", "Mit Directory", update_modified=False)
	rename_property_setters()
	move_user_settings()
	frappe.db.commit()


def rename_property_setters() -> None:
	"""Give the record's Property Setters names that match its new name."""
	prefix = f"{OLD}-"
	for name in frappe.get_all(
		"Property Setter", filters={"doc_type": NEW, "name": ["like", f"{prefix}%"]}, pluck="name"
	):
		frappe.db.sql(
			"update `tabProperty Setter` set name = %s where name = %s", (NEW + name[len(OLD) :], name)
		)


def move_user_settings() -> None:
	"""Move each user's saved list settings to the new name."""
	sync_user_settings()
	frappe.db.sql("""update ignore `__UserSettings` set `doctype` = %s where `doctype` = %s""", (NEW, OLD))
	frappe.db.sql("""delete from `__UserSettings` where `doctype` = %s""", OLD)
	clear_user_settings_cache(OLD)
	clear_user_settings_cache(NEW)
