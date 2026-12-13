# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename the Peoples module and its doctypes to Contacts.

Sites migrated before this rename hold a `Mit Peoples` Module Def, its eight doctypes
`Mit Peoples Church` through `Mit Peoples Supporter Referral`, and a Workspace, Sidebar
and Desktop Icon named `Peoples`. This patch runs under `pre_model_sync`, after
`sync_module_defs` has registered `Mit Contacts` from `modules.txt` but before
`sync_all` imports the new Workspace, Sidebar and other module-rooted JSONs.

Rename the DocTypes first so `tabMit Peoples X` becomes `tabMit Contacts X` and every
Link column that points at them follows. Carry each module-linked child row to the new
Module Def by primary key (MariaDB's sql_safe_updates mode blocks UPDATE by non-key).
Drop the old Module Def. Delete the old `Peoples` Workspace and Sidebar so `sync_all`
can land the new `Contacts` records on names that are global to the site. Re-import
the dock so its link to the sidebar names `Contacts`. Rename the Desktop Icon.

Finally, force-reimport the `Supporters` Number Card. `rename_doc` updates the Link
column `document_type` but leaves `filters_json`, a plain text blob, with the old
doctype name, which breaks `get_dashboard` with `DocType Mit Peoples Supporter not
found`. The shipped JSON holds the corrected filter.
"""

import os

import frappe
from frappe.modules.import_file import import_file_by_path

DOCTYPE_RENAMES = {
	"Mit Peoples Church": "Mit Contacts Church",
	"Mit Peoples Interaction": "Mit Correspondence Interaction",
	"Mit Peoples Missionary": "Mit Contacts Missionaries",
	"Mit Peoples Organization": "Mit Deputation Organization",
	"Mit Peoples Partnership Stage": "Mit Contacts Partnership Stage",
	"Mit Peoples Supporter": "Mit Contacts Supporter",
	"Mit Peoples Supporter Group": "Mit Contacts Supporter Group",
	"Mit Peoples Supporter Referral": "Mit Contacts Supporter Referral",
}

MODULE_LINKED_DOCTYPES = (
	"DocType",
	"Workspace",
	"Sidebar",
	"Page",
	"Dashboard",
	"Dashboard Chart",
	"Number Card",
	"Report",
	"Print Format",
	"Custom Field",
	"Property Setter",
	"Kanban Board",
)

# Number Cards whose `filters_json` blob still names a renamed doctype. `rename_doc`
# updates Link columns but not blobs, so re-import the shipped JSON to refresh them.
NUMBER_CARDS_WITH_STALE_FILTERS = ("supporters",)


def execute():
	for old, new in DOCTYPE_RENAMES.items():
		if frappe.db.exists("DocType", old) and not frappe.db.exists("DocType", new):
			frappe.rename_doc("DocType", old, new, force=True, merge=False)

	for dt in MODULE_LINKED_DOCTYPES:
		if not frappe.db.table_exists(dt, cached=False):
			continue
		for name in frappe.get_all(dt, filters={"module": "Mit Peoples"}, pluck="name"):
			frappe.db.set_value(dt, name, "module", "Mit Contacts", update_modified=False)
	if frappe.db.exists("Module Def", "Mit Peoples"):
		if frappe.db.exists("Module Def", "Mit Contacts"):
			frappe.delete_doc("Module Def", "Mit Peoples", force=True, ignore_permissions=True)
		else:
			frappe.rename_doc("Module Def", "Mit Peoples", "Mit Contacts", force=True, merge=False)

	modules = set(frappe.get_all("Module Def", filters={"app_name": "missionsit"}, pluck="name"))

	def owned(doctype, name, field="module"):
		return frappe.db.exists(doctype, name) and frappe.db.get_value(doctype, name, field) in modules

	for doctype in ("Sidebar", "Workspace"):
		if owned(doctype, "Peoples"):
			frappe.delete_doc(doctype, "Peoples", force=True, ignore_permissions=True)

	app_path = frappe.get_app_path("missionsit")
	import_file_by_path(os.path.join(app_path, "dock", "missionsit", "missionsit.json"), force=True)

	icon = frappe.db.get_value("Desktop Icon", "Peoples", ["app", "link_to"], as_dict=True)
	if icon and icon.app == "missionsit":
		if frappe.db.exists("Desktop Icon", "Contacts"):
			frappe.delete_doc("Desktop Icon", "Peoples", force=True, ignore_permissions=True)
		else:
			frappe.rename_doc("Desktop Icon", "Peoples", "Contacts", force=True, show_alert=False)
			frappe.db.set_value(
				"Desktop Icon",
				"Contacts",
				{"label": "Contacts", "link_to": "Contacts"},
				update_modified=False,
			)

	for name in NUMBER_CARDS_WITH_STALE_FILTERS:
		path = os.path.join(app_path, "mit_overview", "number_card", name, f"{name}.json")
		if os.path.isfile(path):
			import_file_by_path(path, force=True)

	frappe.db.commit()
	# The module rename above moved rows in `tabModule Def`; clear the caches that
	# hold the app's module list so later patches and the rest of migrate see it.
	frappe.cache.delete_value("app_modules")
	frappe.client_cache.delete_value("installed_app_modules")
	frappe.setup_module_map(include_all_apps=False)
	frappe.clear_cache()
