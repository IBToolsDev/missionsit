# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give the church account role a name that no other app uses: Church User becomes Missions Church User.

churchit ships a Role called Church User too, for its members. On a site with both apps, two kinds of users
shared one role, with one home page and the permissions of both apps. Migrate has already moved the
permission rows in this app's doctype files to the new name.

Where no other app uses Church User, rename it, so that each user, role profile and custom permission that
names it follows. Where another app uses it, the role and its users belong to that app too, so they stay:
make the new role, move the custom permissions on this app's doctypes to it, and give it to the users that
a User Permission ties to this app's records, as it ties church and agency accounts to their churches. A user
whose roles come from a Role Profile cannot keep a role outside it, so the patch names those users instead.
"""

import os

import frappe

OLD = "Church User"
NEW = "Missions Church User"


def execute():
	if not frappe.db.exists("Role", OLD):
		return

	own_doctypes = get_own_doctypes()
	if not is_used_by_another_app(own_doctypes):
		frappe.rename_doc(
			"Role",
			OLD,
			NEW,
			force=True,
			merge=bool(frappe.db.exists("Role", NEW)),
			show_alert=False,
			rebuild_search=False,
		)
		return

	make_new_role()
	for table in ("DocPerm", "Custom DocPerm"):
		perm = frappe.qb.DocType(table)
		frappe.qb.update(perm).set(perm.role, NEW).where(
			(perm.role == OLD) & perm.parent.isin(own_doctypes)
		).run()

	accounts = set(frappe.get_all("User Permission", filters={"allow": ["in", own_doctypes]}, pluck="user"))
	accounts &= set(frappe.get_all("Has Role", filters={"role": OLD, "parenttype": "User"}, pluck="parent"))
	# A Role Profile sets the roles of its users at each save, so a role outside it does not stay.
	profiled = set(frappe.get_all("User Role Profile", filters={"parenttype": "User"}, pluck="parent"))
	for user in sorted(accounts - profiled):
		frappe.get_doc("User", user).add_roles(NEW)
	frappe.clear_cache()
	print(
		f"{OLD} belongs to another app too, so it stays. Its users with a User Permission on a MissionsIT "
		f"record now also have {NEW}. Give {NEW} to any other church or agency account."
	)
	if left_out := sorted(accounts & profiled):
		print(
			f"A Role Profile sets the roles of {', '.join(left_out)}, so they do not have {NEW}. "
			f"Give each of them a Role Profile that has {NEW}."
		)


def get_own_doctypes() -> list[str]:
	modules = frappe.get_all("Module Def", filters={"app_name": "missionsit"}, pluck="name")
	return frappe.get_all("DocType", filters={"module": ["in", modules]}, pluck="name")


def is_used_by_another_app(own_doctypes: list[str]) -> bool:
	"""True when a doctype of another app gives the old role a permission, or another app ships the role."""
	others = frappe.get_all(
		"DocPerm", filters={"role": OLD, "parent": ["not in", own_doctypes]}, pluck="parent"
	)
	if others and frappe.db.exists("DocType", {"name": ["in", others], "custom": 0}):
		return True
	for app in frappe.get_installed_apps():
		path = frappe.get_app_path(app, "fixtures", "role.json")
		if app != "missionsit" and os.path.exists(path):
			if any(role.get("name") == OLD for role in frappe.get_file_json(path)):
				return True
	return False


def make_new_role() -> None:
	"""The new role as this app's fixture defines it, so that it gives no desk access."""
	if frappe.db.exists("Role", NEW):
		return
	roles = frappe.get_file_json(frappe.get_app_path("missionsit", "fixtures", "role.json"))
	frappe.get_doc(next(role for role in roles if role["name"] == NEW)).insert(ignore_permissions=True)
