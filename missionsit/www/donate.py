# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Context for /donate/<slug>: a Donation Page by its slug, with how to give.

With Take Gifts Online on in Stewardship Settings, the page has a form that leads to the checkout of the payment
gateway (missionsit.mit_stewardship.online_giving). It also shows the Ways to Give from those settings. With
neither, it asks the visitor to contact the mission.
"""

import frappe
from frappe.utils import strip_html

from missionsit.mit_stewardship.online_giving import get_currency, get_gateway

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
			"minimum_amount",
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
	context.currency = get_currency(page)
	context.takes_gifts = bool(get_gateway(context.currency))
	# Set by the gift itself after the checkout. It only chooses the words, so it proves nothing.
	context.thanks = frappe.form_dict.get("thanks")
	return context
