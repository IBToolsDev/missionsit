# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Move the review notes of Marketplace listings sent from the web app into a field of their own.

What the form could not use, such as an email address with a mistake, was kept in Notes. Review Notes, Sent By
and Sender Email are at permission level 1, for admins, and stay out of the listing's history, so take them out
of the history that is there.

Where an admin changed the permissions of listings in Role Permission Manager, Frappe reads only those
custom rows, so copy the rows at level 1 there too, as add_custom_church_contact_permissions does.
"""

import frappe

LISTING = "Mit Marketplace Listing"
FROM_REVIEW = ("notes", "submitter_name", "submitter_email")


def execute():
	from_web = frappe.get_all(
		LISTING, filters={"from_web": 1, "review_notes": ["is", "not set"]}, pluck="name"
	)
	if from_web:
		listing = frappe.qb.DocType(LISTING)
		(
			frappe.qb.update(listing)
			.set(listing.review_notes, listing.notes)
			.set(listing.notes, None)
			.where(listing.name.isin(from_web) & (listing.notes != ""))
		).run()
		clean_history(from_web)
	copy_custom_permissions()


def clean_history(listings: list[str]) -> None:
	for version in frappe.get_all(
		"Version", filters={"ref_doctype": LISTING, "docname": ["in", listings]}, fields=["name", "data"]
	):
		data = frappe.parse_json(version.data)
		changed = [change for change in data.get("changed") or [] if change[0] not in FROM_REVIEW]
		if len(changed) != len(data.get("changed") or []):
			data["changed"] = changed
			frappe.db.set_value(
				"Version", version.name, "data", frappe.as_json(data, indent=None), update_modified=False
			)


def copy_custom_permissions() -> None:
	if not frappe.db.exists("Custom DocPerm", {"parent": LISTING}):
		return
	for perm in frappe.get_all("DocPerm", filters={"parent": LISTING, "permlevel": 1}, fields="*"):
		if not frappe.db.exists("Custom DocPerm", {"parent": LISTING, "role": perm.role, "permlevel": 1}):
			frappe.new_doc("Custom DocPerm").update(perm).insert(ignore_permissions=True)
	frappe.clear_cache(doctype=LISTING)
