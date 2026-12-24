# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""/donate/<slug>: a gift page, the form that leads to Stripe's payment page, and the thank-you after it.

Stripe sends the giver back here with the ID of the checkout, and the gift is recorded then. The same page
shows both, so a page that was closed in the meantime still thanks who paid.
"""

import frappe
from frappe import _
from frappe.utils import sanitize_html

from missionsit.api.giving import get_page
from missionsit.mit_stewardship import online_giving
from missionsit.mit_stewardship.online_giving import CHECKOUT

no_cache = 1


def get_context(context):
	slug = frappe.form_dict.get("slug")
	if not slug:
		frappe.local.flags.redirect_location = "/"
		raise frappe.Redirect
	page = get_page({"slug": slug})
	checkout = get_checkout(page) if page else None
	if not page or not (page.is_active or checkout):
		raise frappe.PageDoesNotExistError

	context.no_cache = 1
	context.title = page.title
	context.page = page
	for field in ("description", "thank_you_message"):
		page[field] = sanitize_html(page[field] or "", always_sanitize=True)
	context.missionary_name = frappe.db.get_value(
		"Mit Directory Missionaries", page.missionary, "missionary_name"
	)
	context.checkout = checkout
	context.state = get_state(checkout) if checkout else "back" if frappe.form_dict.get("back") else "new"
	if context.state not in ("paid", "waiting"):
		context.closed_reason = online_giving.get_closed_reason()
		context.campaign = online_giving.get_active_campaign(
			frappe.form_dict.get("campaign"), page.missionary
		)
		context.step = online_giving.get_step(page.currency)
		context.giver = get_giver()


def get_checkout(page):
	"""The checkout that the giver comes back from. Its ID is known only to them, so it must be the whole one:
	a request can also hold a list, which the database would read as a condition."""
	filters = {"session_id": str(frappe.form_dict.get("session_id") or ""), "donation_page": page.name}
	name = frappe.db.get_value(CHECKOUT, filters)
	return frappe.get_doc(CHECKOUT, name) if name else None


def get_state(checkout) -> str:
	"""Record the gift when it is paid. Whatever goes wrong, a giver who has paid must not read that they have
	not: the hourly job tries again."""
	try:
		state = online_giving.check_checkout(checkout.name)
		frappe.db.commit()  # A page that is only read rolls back.
	except Exception:
		frappe.db.rollback()
		online_giving.log_failure(checkout.name)
		return "waiting"
	checkout.reload()
	return "back" if state in ("open", "expired") else state


def get_giver() -> dict:
	"""The name and email of a signed-in giver, so that the gift shows up in their Member Portal."""
	if frappe.session.user == "Guest":
		return frappe._dict()
	return frappe.db.get_value("User", frappe.session.user, ["full_name", "email"], as_dict=True)
