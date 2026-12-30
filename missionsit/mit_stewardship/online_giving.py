# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Online giving: a gift by card or PayPal on a public gift page, through the gateways of the Payments app.

The Payments app is optional. Without it, or with Take Gifts Online off in Stewardship Settings, a gift page
shows only the Ways to Give. A visitor who gives makes a Pending Online Gift and goes to the checkout of the
gateway, which then calls the gift's on_payment_authorized. The checkout takes the amount from the browser, so
only the Integration Request that the gateway completed proves what was charged.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import flt, get_url, validate_email_address

SETTINGS = "Mit Configs Stewardship Settings"
PAGE = "Mit Stewardship Donation Page"
ONLINE_GIFT = "Mit Stewardship Online Gift"
REQUEST = "Integration Request"
STRIPE = "Stripe Settings"
# The gateways of the Payments app whose checkout takes any record and calls it back.
SUPPORTED_GATEWAYS = (STRIPE, "PayPal Settings")
# The Payments app sends Stripe an amount in cents, so a currency that has none would be charged 100 times over.
NO_CENTS = frozenset("BIF CLP DJF GNF JPY KMF KRW MGA PYG RWF UGX VND VUV XAF XOF XPF".split())


def is_payments_on() -> bool:
	"""True when the Payments app is installed on this site."""
	return "payments" in frappe.get_installed_apps()


def is_supported(gateway: str) -> bool:
	return frappe.db.get_value("Payment Gateway", gateway, "gateway_settings") in SUPPORTED_GATEWAYS


def get_currency(page) -> str:
	return page.currency or frappe.db.get_default("currency") or "USD"


def get_gateway(currency: str) -> str | None:
	"""The Payment Gateway that takes a gift in *currency* now, or None when gifts are not taken online."""
	settings = frappe.get_cached_doc(SETTINGS)
	gateway = settings.payment_gateway
	if not settings.take_gifts_online or not gateway or not is_payments_on() or not is_supported(gateway):
		return None
	if currency in NO_CENTS and frappe.db.get_value("Payment Gateway", gateway, "gateway_settings") == STRIPE:
		return None
	return gateway


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)  # A whole church may give from one network.
def start_gift(page: str, giver_name: str, email: str, amount: float) -> dict:
	"""Make a Pending Online Gift for the active gift page *page*. Returns the checkout's address as
	*{payment_url}*. Nothing is charged yet."""
	found = frappe.db.get_value(
		PAGE,
		{"name": page, "is_active": 1},
		["name", "title", "slug", "missionary", "fund", "currency", "minimum_amount"],
		as_dict=True,
	)
	currency = get_currency(found) if found else None
	gateway = get_gateway(currency) if found else None
	if not gateway:
		frappe.throw(_("This page does not take gifts online now."))
	giver_name, email, amount = (giver_name or "").strip(), (email or "").strip().lower(), flt(amount)
	if not giver_name:
		frappe.throw(_("Enter your name."))
	validate_email_address(email, throw=True)
	# The Payments app cuts some amounts with cents, such as 19.99, to one cent less.
	if amount < 1 or amount != int(amount):
		frappe.throw(_("Enter a whole amount, such as 25."))
	if amount < flt(found.minimum_amount):
		frappe.throw(_("The smallest gift on this page is {0}.").format(found.minimum_amount))
	gift = frappe.get_doc(
		{
			"doctype": ONLINE_GIFT,
			"donation_page": found.name,
			"missionary": found.missionary,
			"fund": found.fund,
			"giver_name": giver_name[:140],
			"email": email,
			"amount": amount,
			"currency": currency,
			"payment_gateway": gateway,
		}
	).insert(ignore_permissions=True)
	return {"payment_url": get_payment_url(gift, found)}


def get_payment_url(gift, page) -> str:
	"""The address of the gateway's checkout for *gift*, a gift through *page*."""
	from payments.utils import get_payment_gateway_controller

	controller = get_payment_gateway_controller(gift.payment_gateway)
	controller.validate_transaction_currency(gift.currency)
	if hasattr(controller, "validate_minimum_transaction_amount"):
		controller.validate_minimum_transaction_amount(gift.currency, gift.amount)
	return controller.get_payment_url(
		amount=gift.amount,
		title=page.title,
		description=_("Gift for {0}").format(page.title),
		reference_doctype=gift.doctype,
		reference_docname=gift.name,
		payer_email=gift.email,
		payer_name=gift.giver_name,
		order_id=gift.name,
		currency=gift.currency,
		payment_gateway=gift.payment_gateway,
		# Where a payment that fails goes back to. One that succeeds goes where the gift says.
		redirect_to=get_url(f"/donate/{page.slug}"),
	)


def get_charge(gift) -> dict | None:
	"""What a gateway last charged for *gift*, as *{name, amount, currency}*, or None."""
	request = frappe.db.get_value(
		REQUEST,
		{"reference_doctype": gift.doctype, "reference_docname": gift.name, "status": "Completed"},
		["name", "data"],
		as_dict=True,
		order_by="creation desc",
	)
	if not request:
		return None
	data = frappe.parse_json(request.data or "{}")
	return frappe._dict(name=request.name, amount=flt(data.get("amount"), 2), currency=data.get("currency"))


def record_missed_gifts() -> None:
	"""Daily: record the gifts that a gateway charged, but whose call back to the site never came."""
	pending = frappe.get_all(ONLINE_GIFT, filters={"status": "Pending"}, pluck="name")
	charged = frappe.get_all(
		REQUEST,
		filters={
			"reference_doctype": ONLINE_GIFT,
			"reference_docname": ["in", pending or [""]],
			"status": "Completed",
		},
		pluck="reference_docname",
		distinct=True,
	)
	for name in charged:
		frappe.get_doc(ONLINE_GIFT, name).record_charge()
