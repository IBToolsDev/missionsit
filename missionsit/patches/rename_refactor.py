# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rename modules and doctypes to their final names: Stewardship, Contacts, Trips and friends.

An earlier version of `rename_to_mit` landed intermediate names on existing sites
(`Mit Finances`, `Mit People`, `Mit Trip`, `Mit Website`, `Mit Setup`, `Mit Summary`,
`Mit Ministries`, `Mit Prayers`, `Mit Help`). The code now points at the final names. On
a fresh site `rename_to_mit` lands the final names directly and this patch is a no-op;
on a migrated site this patch carries the stragglers over.

The `Mit People X` targets originally pointed at `Mit Peoples X`. When Peoples was
renamed to Contacts, the map was retargeted so that a very old site lands at the final
`Mit Contacts X` names in one hop; `rename_peoples_to_contacts` carries the rest.

Renaming a DocType renames `tabX` to `tabY`, updates every Link and Dynamic Link that
points at it, and rewrites `doctype` columns in child rows. Carrying each child row's
`module` across happens first, by primary key so MariaDB's `sql_safe_updates` does not
reject it; only then does the Module Def itself rename or get dropped if the new name
already exists (`bench migrate` registers the new modules from `modules.txt` before this
patch runs, so the new row is often already there).
"""

import frappe

DOCTYPE_RENAMES = {
	"Mit Finances Budget": "Mit Stewardship Budget",
	"Mit Finances Donation": "Mit Stewardship Donation",
	"Mit Finances Donation Page": "Mit Stewardship Donation Page",
	"Mit Finances Expense": "Mit Stewardship Expense",
	"Mit Finances Financial Period": "Mit Stewardship Financial Period",
	"Mit Finances Fund": "Mit Stewardship Fund",
	"Mit Finances General Ledger": "Mit Stewardship General Ledger",
	"Mit Finances Pledge": "Mit Stewardship Pledge",
	"Mit Finances Recurring Donation": "Mit Stewardship Recurring Donation",
	"Mit Help Articles": "Mit Helps Articles",
	"Mit Help Faq": "Mit Helps Faq",
	"Mit Ministries Activity": "Mit Outreach Activity",
	"Mit Ministries Partner": "Mit Outreach Partner",
	"Mit Ministries Project": "Mit Outreach Project",
	"Mit People Church": "Mit Contacts Church",
	"Mit People Interaction": "Mit Correspondence Interaction",
	"Mit People Missionary": "Mit Contacts Missionaries",
	"Mit People Organization": "Mit Deputation Organization",
	"Mit People Partnership Stage": "Mit Contacts Partnership Stage",
	"Mit People Supporter": "Mit Contacts Supporter",
	"Mit People Supporter Group": "Mit Contacts Supporter Group",
	"Mit People Supporter Referral": "Mit Contacts Supporter Referral",
	"Mit Trip": "Mit Trips",
	"Mit Trip Application": "Mit Trips Application",
	"Mit Trip Expense": "Mit Trips Expense",
	"Mit Trip Participant": "Mit Trips Participant",
	"Mit Website Campaign": "Mit Web App Campaign",
	"Mit Website Missionary Profile Page": "Mit Web App Missionary Profile Page",
	"Mit Website Portal": "Mit Web App Portal",
	"Mit Website Web Form Settings": "Mit Web App Web Form Settings",
}

MODULE_RENAMES = {
	"Mit Finances": "Mit Stewardship",
	"Mit Help": "Mit Helps",
	"Mit Ministries": "Mit Outreach",
	"Mit People": "Mit Contacts",
	"Mit Prayers": "Mit Prayer Wall",
	"Mit Setup": "Mit Configs",
	"Mit Summary": "Mit Overview",
	"Mit Trip": "Mit Trips",
	"Mit Website": "Mit Web App",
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


def execute():
	# DocTypes first so their tables and link fields move before the modules go.
	for old, new in DOCTYPE_RENAMES.items():
		if frappe.db.exists("DocType", old) and not frappe.db.exists("DocType", new):
			frappe.rename_doc("DocType", old, new, force=True, merge=False)

	# MariaDB's sql_safe_updates mode blocks `UPDATE ... WHERE <non-key>`, so filter by
	# primary key when carrying children of a renamed Module Def across.
	for old, new in MODULE_RENAMES.items():
		for dt in MODULE_LINKED_DOCTYPES:
			if not frappe.db.table_exists(dt, cached=False):
				continue
			for name in frappe.get_all(dt, filters={"module": old}, pluck="name"):
				frappe.db.set_value(dt, name, "module", new, update_modified=False)
		if frappe.db.exists("Module Def", old):
			if frappe.db.exists("Module Def", new):
				frappe.delete_doc("Module Def", old, force=True, ignore_permissions=True)
			else:
				frappe.rename_doc("Module Def", old, new, force=True, merge=False)

	# The overview page moved with the Mit Summary → Mit Overview rename, so any Role
	# that pointed at the old home_page now lands on a 404.
	for name in frappe.get_all("Role", filters={"home_page": "/desk/summary"}, pluck="name"):
		frappe.db.set_value("Role", name, "home_page", "/desk/overview", update_modified=False)

	frappe.db.commit()
	frappe.cache.delete_value("app_modules")
	frappe.client_cache.delete_value("installed_app_modules")
	frappe.setup_module_map(include_all_apps=False)
