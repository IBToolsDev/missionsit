# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Turn the Institution typed on each Missionary Training into a link to a Training Institution.

Institution was a text field. It is now a Link to `Mit Directory Training Institution`, so the same school
reads the same everywhere. For each name typed, this patch finds the institution of that name or creates
one, then points the training at it. It runs under `post_model_sync`, once the new doctype exists.
"""

import frappe

TRAINING = "Mit Missionary Training"
INSTITUTION = "Mit Directory Training Institution"
# The institution type that matches each training type; any other is Other.
TYPES = {"Bible College": "Bible College", "Seminary": "Seminary", "Language School": "Language School"}


def execute():
	if not frappe.db.table_exists(TRAINING) or not frappe.db.table_exists(INSTITUTION):
		return
	rows = frappe.db.sql(
		f"""select distinct `institution`, `training_type` from `tab{TRAINING}`
		where ifnull(`institution`, '') != ''""",
		as_dict=True,
	)
	for row in rows:
		if frappe.db.exists(INSTITUTION, row.institution):
			continue
		name = get_institution(row.institution, row.training_type)
		frappe.db.set_value(
			TRAINING, {"institution": row.institution}, "institution", name, update_modified=False
		)


def get_institution(institution_name: str, training_type: str | None) -> str:
	"""The Training Institution called *institution_name*, created when there is none."""
	name = frappe.db.get_value(INSTITUTION, {"institution_name": institution_name}, "name")
	if name:
		return name
	doc = frappe.get_doc(
		{
			"doctype": INSTITUTION,
			"institution_name": institution_name,
			"institution_type": TYPES.get(training_type, "Other"),
		}
	)
	return doc.insert(ignore_permissions=True).name
