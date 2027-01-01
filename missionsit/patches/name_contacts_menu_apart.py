# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Name the Contacts menu and its Home Ministry Contacts, and give Frappe its own Contacts menu back.

Sidebar names are global to a site, and Frappe ships a sidebar named Contacts too. Ours took its place, so the
Contacts icon under Framework opened ours. This runs before migrate loads the files: once the name is free,
migrate loads Frappe's sidebar again. What people changed on our menu moves with it.
"""

import frappe

OLD, NEW = "Contacts", "Ministry Contacts"
OLD_PAGE, NEW_PAGE = "contacts", "ministry-contacts"
MODULE = "Mit Contacts"


def execute():
	if is_ours("Sidebar", OLD) and not frappe.db.exists("Sidebar", NEW):
		frappe.rename_doc("Sidebar", OLD, NEW, force=True, show_alert=False, rebuild_search=False)
		give_back_to_frappe()
	if is_ours("Page", OLD_PAGE) and not frappe.db.exists("Page", NEW_PAGE):
		frappe.rename_doc("Page", OLD_PAGE, NEW_PAGE, force=True, show_alert=False, rebuild_search=False)
	frappe.clear_cache()


def is_ours(doctype: str, name: str) -> bool:
	return frappe.db.get_value(doctype, name, "module") == MODULE


def give_back_to_frappe():
	"""The rename moved every link to the old name. Those of other apps meant Frappe's own menu."""
	docks = frappe.get_all("Dock", filters={"app": ["!=", "missionsit"]}, pluck="name")
	if docks:
		frappe.db.set_value(
			"Dock Item",
			{"parenttype": "Dock", "parent": ["in", docks], "link_type": "Sidebar", "link_to": NEW},
			"link_to",
			OLD,
			update_modified=False,
		)
	frappe.db.set_value(
		"Custom Sidebar", {"sidebar": NEW, "module": OLD}, "sidebar", OLD, update_modified=False
	)
