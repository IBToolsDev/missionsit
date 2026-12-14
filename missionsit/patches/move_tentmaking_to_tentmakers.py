# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give each missionary with tentmaking work a Tentmaker record, and put their jobs and skills under it.

Tentmaker Jobs and Skills named a missionary. They now name a tentmaker, a record of its own in the
Directory with the Tentmaker role. For each missionary named on a job or a skill, or whose support model
is Tentmaker, this patch creates a Tentmaker record from the missionary's, gives their login the
Tentmaker role, and points the jobs and skills at the new record. It runs under `post_model_sync`: the
`tentmaker` column exists by then, and the old `missionary` column stays in the table until it is trimmed.
"""

import frappe

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
WORK = ("Mit Tentmaker Job", "Mit Tentmaker Skills Services")
ROLE = "Tentmaker"
# The fields a Tentmaker record copies from the missionary's record.
COPIED = ("user", "field_country", "home_country", "organization", "sending_church", "email", "phone")


def execute():
	if not frappe.db.table_exists(TENTMAKER):
		return
	ensure_role()
	for missionary in get_tentmaking_missionaries():
		tentmaker = get_tentmaker(missionary)
		for doctype in WORK:
			if frappe.db.has_column(doctype, "missionary"):
				frappe.db.sql(
					f"""update `tab{doctype}` set `tentmaker` = %s
					where `missionary` = %s and ifnull(`tentmaker`, '') = ''""",
					(tentmaker, missionary),
				)


def ensure_role() -> None:
	"""The Tentmaker role, before the fixtures sync it."""
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc(
			{"doctype": "Role", "role_name": ROLE, "desk_access": 1, "home_page": "/desk/tentmaker"}
		).insert(ignore_permissions=True)


def get_tentmaking_missionaries() -> list[str]:
	"""The missionaries named on a job or a skill, or whose support model is Tentmaker."""
	names = set(frappe.get_all(MISSIONARY, filters={"support_model": "Tentmaker"}, pluck="name"))
	for doctype in WORK:
		if frappe.db.has_column(doctype, "missionary"):
			names.update(
				frappe.db.sql_list(
					f"select distinct `missionary` from `tab{doctype}` where ifnull(`missionary`, '') != ''"
				)
			)
	return sorted(name for name in names if frappe.db.exists(MISSIONARY, name))


def get_tentmaker(missionary: str) -> str:
	"""The Tentmaker record made from *missionary*, created when there is none."""
	name = frappe.db.get_value(TENTMAKER, {"missionary": missionary}, "name")
	if name:
		return name
	record = frappe.db.get_value(MISSIONARY, missionary, ["missionary_name", *COPIED], as_dict=True)
	values = {field: record[field] for field in COPIED}
	if values["user"] and frappe.db.exists(TENTMAKER, {"user": values["user"]}):
		values["user"] = None
	doc = frappe.get_doc(
		{"doctype": TENTMAKER, "tentmaker_name": record.missionary_name, "missionary": missionary, **values}
	)
	doc.insert(ignore_permissions=True)
	if values["user"]:
		frappe.get_doc("User", values["user"]).add_roles(ROLE)
	return doc.name
