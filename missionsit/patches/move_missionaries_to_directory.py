# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename the missionary record `Mit Contacts Missionaries` to `Mit Directory Missionaries`,
in the Directory module.

`Mit Contacts Missionaries` is now a contact list of fellow missionaries, like Tentmakers. This patch
runs under `pre_model_sync`, so the records and every Link to them move before `sync_all` imports the
new JSON. Otherwise migrate would lay the contact list over the missionary records and create an empty
`Mit Directory Missionaries`.

The old record's Connections name doctypes that were renamed long ago (`Pledge`, `Church Visit`), and the
rename refuses a broken link: drop them first. The sync loads the right ones from the new JSON.

`rename_doc` renames the table and every Link and Dynamic Link that points at it, including the
`Missionary` Number Card and the rows of Blocked from Flow Knowledge. It keeps the names of the record's
Property Setters, such as the naming series one, and leaves each user's saved list settings on the old
name, so both are moved after it. It also points the
Contacts sidebar's Missionaries link at the record: `relink_missionary_sidebars` points it back.
"""

import frappe
from frappe.model.utils.user_settings import clear_user_settings_cache, sync_user_settings

OLD, NEW = "Mit Contacts Missionaries", "Mit Directory Missionaries"


def execute():
	if not frappe.db.exists("DocType", OLD) or frappe.db.exists("DocType", NEW):
		return
	if not frappe.db.has_column(OLD, "missionary_name"):
		return

	frappe.db.delete("DocType Link", {"parent": OLD, "parenttype": "DocType"})
	frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)
	rename_property_setters()
	move_user_settings()
	frappe.db.commit()


def rename_property_setters() -> None:
	"""Give the record's Property Setters names that match it. The rename moves them to
	`Mit Directory Missionaries` but keeps names such as `Mit Contacts Missionaries-naming_series-options`, which the new contact list
	needs for its own."""
	prefix = f"{OLD}-"
	for name in frappe.get_all(
		"Property Setter", filters={"doc_type": NEW, "name": ["like", f"{prefix}%"]}, pluck="name"
	):
		frappe.db.sql(
			"update `tabProperty Setter` set name = %s where name = %s", (NEW + name[len(OLD) :], name)
		)


def move_user_settings() -> None:
	"""Move each user's saved list settings to `Mit Directory Missionaries`. The rename leaves them on
	the old name, where they would sort and filter the contact list by the record's fields, such as Missionary Name,
	and Frappe refuses that list."""
	sync_user_settings()
	frappe.db.sql("""update ignore `__UserSettings` set `doctype` = %s where `doctype` = %s""", (NEW, OLD))
	frappe.db.sql("""delete from `__UserSettings` where `doctype` = %s""", OLD)
	clear_user_settings_cache(OLD)
	clear_user_settings_cache(NEW)
