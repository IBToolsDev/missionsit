# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename the letter editor's doctypes from `Mit Correspondence Editor...` to `Mit Configs Editor...`.

The editor is shared by every doctype that writes letters, not only by Correspondence, so it now sits in
Configs with the other shared settings. This patch runs under `pre_model_sync`, so the records move before
`sync_all` imports the new JSON. Otherwise migrate would create empty editor doctypes and the organization's
look, styles and blocks would stay behind in tables that nothing reads.

The child tables are renamed first, so the editor's Table fields already point at their new names when the
editor itself is renamed. `rename_doc` renames a Single's values, but the rows of its child tables, its
attachments and its history name the Single by its doctype, and those are moved after it.
"""

import frappe
from frappe.model.utils.user_settings import clear_user_settings_cache, sync_user_settings

OLD, NEW = "Mit Correspondence Editor", "Mit Configs Editor"
CHILDREN = ("Block", "Doctype", "Palette Block", "Style")
MODULE = "Mit Configs"


def execute():
	for old, new in [(f"{OLD} {child}", f"{NEW} {child}") for child in CHILDREN] + [(OLD, NEW)]:
		if frappe.db.exists("DocType", old) and not frappe.db.exists("DocType", new):
			frappe.rename_doc("DocType", old, new, force=True, merge=False, show_alert=False)
			frappe.db.set_value("DocType", new, "module", MODULE, update_modified=False)
			rename_property_setters(old, new)
			move_user_settings(old, new)
	if frappe.db.exists("DocType", NEW):
		move_editor_references()
	frappe.db.commit()


def move_editor_references() -> None:
	"""Point the editor's own rows, files, versions and comments at its new name."""
	for child in ("Doctype", "Palette Block", "Style"):
		table = frappe.qb.DocType(f"{NEW} {child}")
		frappe.qb.update(table).set(table.parent, NEW).set(table.parenttype, NEW).where(
			(table.parent == OLD) & (table.parenttype.isin([OLD, NEW]))
		).run()
	for doctype, type_field, name_field in (
		("File", "attached_to_doctype", "attached_to_name"),
		("Version", "ref_doctype", "docname"),
		("Comment", "reference_doctype", "reference_name"),
	):
		table = frappe.qb.DocType(doctype)
		frappe.qb.update(table).set(table[type_field], NEW).set(table[name_field], NEW).where(
			(table[type_field].isin([OLD, NEW])) & (table[name_field] == OLD)
		).run()


def rename_property_setters(old: str, new: str) -> None:
	"""Give the doctype's Property Setters names that match its new name."""
	for name in frappe.get_all(
		"Property Setter", filters={"doc_type": new, "name": ["like", f"{old}-%"]}, pluck="name"
	):
		frappe.db.sql(
			"update `tabProperty Setter` set name = %s where name = %s", (new + name[len(old) :], name)
		)


def move_user_settings(old: str, new: str) -> None:
	"""Move each user's saved list settings to the new name."""
	sync_user_settings()
	frappe.db.sql("""update ignore `__UserSettings` set `doctype` = %s where `doctype` = %s""", (new, old))
	frappe.db.sql("""delete from `__UserSettings` where `doctype` = %s""", old)
	clear_user_settings_cache(old)
	clear_user_settings_cache(new)
