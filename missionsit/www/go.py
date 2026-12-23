# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""/go/<slug>: send the visitor on to where an active Short Link goes, and count the click."""

import frappe

SHORT_LINK = "Mit Web App Short Link"

no_cache = 1


def get_context(context):
	slug = (frappe.form_dict.get("slug") or "").strip().lower()
	name = frappe.db.get_value(SHORT_LINK, {"name": slug, "is_active": 1})
	# Worked out now: the profile, gift page or page may have a new address since the link was saved.
	target = frappe.get_doc(SHORT_LINK, name).get_target() if name else None
	if not target:
		raise frappe.PageDoesNotExistError
	# The database adds one, so clicks at the same moment all count.
	link = frappe.qb.DocType(SHORT_LINK)
	frappe.qb.update(link).set(link.clicks, link.clicks + 1).where(link.name == name).run()
	# The redirect ends the request with an exception, which rolls back anything not committed.
	frappe.db.commit()
	frappe.local.flags.redirect_location = target
	# Not the permanent redirect that is Frappe's default: the target can change.
	raise frappe.Redirect(302)
