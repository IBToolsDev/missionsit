# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Context for /donate/<slug>: a Donation Page by its slug, with how to give.

The page takes no payment. It shows the Ways to Give that an admin writes in Stewardship Settings, or asks the
visitor to contact the mission when there are none.
"""

import frappe
from frappe.utils import strip_html

SETTINGS = "Mit Configs Stewardship Settings"

no_cache = 1


def get_context(context):
	slug = frappe.form_dict.get("slug") or (
		frappe.request.path.split("/donate/", 1)[-1] if frappe.request else ""
	)
	if not slug:
		frappe.local.flags.redirect_location = "/"
		raise frappe.Redirect
	page = frappe.db.get_value(
		"Mit Stewardship Donation Page",
		{"slug": slug, "is_active": 1},
		[
			"name",
			"title",
			"missionary",
			"fund",
			"goal_amount",
			"currency",
			"description",
			"thank_you_message",
		],
		as_dict=True,
	)
	if not page:
		raise frappe.DoesNotExistError(frappe._("Donation page not found."))
	context.no_cache = 1
	context.page = page
	context.missionary_name = frappe.db.get_value(
		"Mit Directory Missionaries", page.missionary, "missionary_name"
	)
	context.title = page.title
	ways_to_give = frappe.get_cached_doc(SETTINGS).ways_to_give or ""
	# An emptied editor still leaves its tags.
	context.ways_to_give = ways_to_give if strip_html(ways_to_give).strip() else ""
	return context
