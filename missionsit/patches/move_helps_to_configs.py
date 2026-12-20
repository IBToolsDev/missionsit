# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Merge the Helps module into Configs: `Mit Helps Faq` becomes `Mit Configs Faq`.

Helps held only the FAQ, its home page and its sidebar. The FAQ and the how-to articles now show on the
Configs home, and Configs' sidebar links to both. This patch runs under `pre_model_sync`, so the questions
move with the DocType before `sync_all` imports the new JSON. Otherwise migrate would make an empty FAQ
and leave the old one behind.

Then the Helps page, sidebar and dock link are removed, and the `Mit Helps` Module Def with them.
"""

import frappe

from missionsit.patches.move_editor_to_configs import move_user_settings, rename_property_setters

OLD, NEW = "Mit Helps Faq", "Mit Configs Faq"
OLD_MODULE, MODULE = "Mit Helps", "Mit Configs"


def execute():
	if frappe.db.exists("DocType", OLD) and not frappe.db.exists("DocType", NEW):
		frappe.rename_doc("DocType", OLD, NEW, force=True, merge=False, show_alert=False)
		frappe.db.set_value("DocType", NEW, "module", MODULE, update_modified=False)
		rename_property_setters(OLD, NEW)
		move_user_settings(OLD, NEW)
	if frappe.db.table_exists("Dock Item"):
		frappe.db.delete("Dock Item", {"parenttype": "Dock", "parent": "missionsit", "link_to": "Helps"})
	for doctype, name in (("Page", "helps"), ("Sidebar", "Helps")):
		if frappe.db.get_value(doctype, name, "module") == OLD_MODULE:
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
	if frappe.db.exists("Module Def", OLD_MODULE):
		frappe.delete_doc("Module Def", OLD_MODULE, force=True, ignore_permissions=True)
	frappe.cache.delete_value("app_modules")
	frappe.client_cache.delete_value("installed_app_modules")
