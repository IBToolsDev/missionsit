# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""/go/<slug>: send the visitor on to where an active Short Link goes, and count the click."""

import frappe

SHORT_LINK = "Mit Web App Short Link"

no_cache = 1


def get_context(context):
	slug = (frappe.form_dict.get("slug") or "").strip().lower()
	link = frappe.db.get_value(
		SHORT_LINK, {"name": slug, "is_active": 1}, ["name", "target", "clicks"], as_dict=True
	)
	if not link or not link.target:
		raise frappe.PageDoesNotExistError
	frappe.db.set_value(SHORT_LINK, link.name, "clicks", (link.clicks or 0) + 1, update_modified=False)
	# The redirect ends the request with an exception, which rolls back anything not committed.
	frappe.db.commit()
	frappe.local.flags.redirect_location = link.target
	raise frappe.Redirect
