# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What a giver does on the site: start a gift by card on a gift page (missionsit.mit_stewardship.online_giving).

A supporter is made only from a payment, so a form that nobody pays for leaves nothing in the contacts.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import flt, fmt_money

from missionsit.api.contact import _get_person
from missionsit.mit_stewardship import online_giving
from missionsit.mit_stewardship.online_giving import CAMPAIGN, CHECKOUT, GIFT_PAGE
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)  # A whole church may give from one network.
def start_checkout(
	donation_page=None, giver_name=None, email=None, amount=None, campaign=None, website_url=None
) -> dict:
	"""Open Stripe's payment page for a gift on *donation_page*. Returns its address, *{payment_url}*.
	`website_url` is a honeypot, as on the church form. For a blocked sender no page opens."""
	if website_url:
		return {"payment_url": None}
	if reason := online_giving.get_closed_reason():
		frappe.throw(reason)
	page = get_page({"name": donation_page})
	if not page or not page.is_active:
		frappe.throw(_("This gift page is not active."))
	giver_name, email = _get_person(giver_name, email)
	amount = _get_amount(amount, page)
	if is_blocked(email):
		return {"payment_url": None}

	campaign = get_campaign(campaign, page.missionary)
	checkout = frappe.get_doc(
		{
			"doctype": CHECKOUT,
			"giver_name": giver_name,
			"email": email,
			"missionary": page.missionary,
			"donation_page": page.name,
			"campaign": campaign.name if campaign else "",
			"fund": page.fund or "",
			"amount": amount,
			"currency": page.currency,
			"stripe_account": online_giving.get_stripe_account(),
		}
	).insert(ignore_permissions=True)
	return {"payment_url": online_giving.open_checkout(checkout)}


def get_page(filters: dict) -> dict | None:
	"""The gift page that matches *filters*. Without a currency of its own, it takes gifts in the site's."""
	fields = ["name", "slug", "title", "missionary", "fund", "currency", "minimum_amount", "is_active"]
	fields += ["goal_amount", "description", "thank_you_message", "allow_recurring"]
	page = frappe.db.get_value(GIFT_PAGE, filters, fields, as_dict=True)
	if page:
		page.currency = page.currency or frappe.db.get_default("currency")
	return page


def get_campaign(name: str | None, missionary: str) -> dict | None:
	"""The campaign *name*, when it is an active one of *missionary*."""
	if not name:
		return None
	filters = {"name": name, "missionary": missionary, "status": "Active"}
	return frappe.db.get_value(CAMPAIGN, filters, ["name", "campaign_name"], as_dict=True)


def _get_amount(amount, page) -> float:
	"""The *amount* that the giver typed, in whole units of the page's currency."""
	amount = flt(amount)
	if not 0 < amount < float("inf"):
		frappe.throw(_("Enter the amount you want to give."))
	amount = online_giving.round_amount(amount, page.currency)
	smallest = max(flt(page.minimum_amount), online_giving.get_step(page.currency))
	if amount < smallest:
		smallest = fmt_money(smallest, currency=page.currency)
		frappe.throw(_("The smallest gift on this page is {0}.").format(smallest))
	return amount
