# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Gifts by card, through Stripe.

The giver says on /donate/<slug> what they want to give, pays on Stripe's own page (a Checkout Session) and
comes back. The payments app keeps the keys, in Stripe Settings, and brings the stripe library. Its own card
page is not used: it charges the amount that the browser sends, counts every currency in hundredths, which is
wrong for yen, and cannot do the extra check that many banks ask for.

There is no webhook to set up, because that step is easy to get wrong. The site asks Stripe instead: when the
giver comes back, and every hour about each checkout that is still open. Both end in record_payment, under a
lock on the checkout, so one payment makes one gift. What was paid, and in which currency, is what Stripe says.
"""

from contextlib import contextmanager
from datetime import UTC, datetime
from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_url, now_datetime
from frappe.utils.data import convert_utc_to_system_timezone
from frappe.utils.password import get_decrypted_password

from missionsit.mit_contacts.doctype.mit_contacts_supporter.mit_contacts_supporter import (
	find_or_make_supporter,
)

CHECKOUT = "Mit Stewardship Checkout"
DONATION = "Mit Stewardship Donation"
GIFT_PAGE = "Mit Stewardship Donation Page"
CAMPAIGN = "Mit Web App Campaign"
FUND = "Mit Stewardship Fund"
WEB_APP = "Mit Configs Web App Settings"
STRIPE_SETTINGS = "Stripe Settings"

ONE_TIME = "One-time"
# A checkout that nobody paid keeps the giver's name and email this long.
KEEP_UNPAID_DAYS = 30
# What Stripe calls a payment that will not come any more.
REFUSED = {"requires_payment_method", "canceled"}
# Seconds. A giver waits for the answer.
TIMEOUT = 20
# Currencies without cents. Stripe still counts the krona and the shilling in hundredths, always 00.
# See https://docs.stripe.com/currencies
WHOLE = set("BIF CLP DJF GNF ISK JPY KMF KRW MGA PYG RWF UGX VND VUV XAF XOF XPF".split())
WHOLE_IN_HUNDREDTHS = {"ISK", "UGX"}
IN_THOUSANDTHS = {"BHD", "JOD", "KWD", "OMR", "TND"}


# --- Setup -------------------------------------------------------------------------------------------


def get_closed_reason() -> str | None:
	"""Why nobody can give online now, in words for a visitor, or None when they can."""
	if not frappe.get_cached_doc(WEB_APP).enable_donations:
		return _("Online giving is paused for now. To give, contact the office.")
	if not get_stripe_account():
		return _("Online giving is not set up yet. To give, contact the office.")
	return None


def get_stripe_accounts() -> list[str]:
	"""The Stripe Settings records of the site. The doctype is the payments app's, so a site may lack it."""
	if not frappe.db.exists("DocType", STRIPE_SETTINGS):
		return []
	return frappe.get_all(STRIPE_SETTINGS, order_by="name asc", pluck="name")


def get_stripe_account() -> str | None:
	"""Where new gifts go: the Stripe account chosen in Web App Settings, or the only one that there is. None
	until it has both its keys."""
	accounts = get_stripe_accounts()
	if chosen := frappe.get_cached_doc(WEB_APP).stripe_account:
		accounts = [account for account in accounts if account == chosen]
	if len(accounts) != 1:
		return None
	has_keys = frappe.db.get_value(STRIPE_SETTINGS, accounts[0], "publishable_key") and _get_secret_key(
		accounts[0]
	)
	return accounts[0] if has_keys else None


def _get_secret_key(account: str) -> str | None:
	return get_decrypted_password(STRIPE_SETTINGS, account, "secret_key", raise_exception=False)


# --- Asking Stripe -----------------------------------------------------------------------------------


class StripeError(Exception):
	"""Stripe refused, or did not answer. *code* is Stripe's word for the reason, if it gave one."""

	def __init__(self, message: str, code: str | None = None):
		super().__init__(message)
		self.code = code

	@property
	def is_unknown(self) -> bool:
		"""Whether these keys know no such payment, as after a change from test keys to live ones."""
		return self.code == "resource_missing"


@contextmanager
def connect(account: str):
	"""A Stripe client with the keys of *account*. Stripe's own errors end here, so that the app works without
	the library, and no log gets the values of the code that ran, which hold the key."""
	import stripe

	try:
		yield stripe.StripeClient(
			_get_secret_key(account),
			http_client=stripe.RequestsClient(timeout=TIMEOUT),
			max_network_retries=1,
		)
	except stripe.StripeError as error:
		raise StripeError(f"{type(error).__name__}: {error}", getattr(error, "code", None)) from None


def log_failure(name: str) -> None:
	"""Keep what went wrong with the record *name*. Written later, so that it outlives a request that fails."""
	frappe.log_error(f"Online giving: {name}", frappe.get_traceback(), defer_insert=True)


def _get_units(currency: str) -> int:
	"""How many of Stripe's units make one of *currency*."""
	if currency in IN_THOUSANDTHS:
		return 1000
	return 1 if currency in WHOLE - WHOLE_IN_HUNDREDTHS else 100


def to_units(amount: float, currency: str) -> int:
	"""*amount* as Stripe counts it: 10.99 dollars are 1099, 500 yen are 500."""
	return round(round_amount(amount, currency) * _get_units(currency))


def round_amount(amount: float, currency: str) -> float:
	return flt(amount, 0 if currency in WHOLE else 2)


def get_step(currency: str) -> float:
	"""The smallest part of *currency* that a card can pay. Stripe takes a dinar in hundredths too."""
	return 1 if currency in WHOLE else 0.01


def from_units(units: int, currency: str) -> float:
	return units / _get_units(currency)


def to_local_time(timestamp: int) -> datetime:
	"""A time from Stripe in the site's own time zone."""
	return convert_utc_to_system_timezone(datetime.fromtimestamp(timestamp, UTC)).replace(tzinfo=None)


# --- Paying ------------------------------------------------------------------------------------------


def open_checkout(checkout) -> str:
	"""Open Stripe's page for *checkout*, a new Online Gift, and return its address."""
	try:
		with connect(checkout.stripe_account) as stripe:
			session = stripe.checkout.sessions.create(params=get_session_params(checkout))
	except StripeError as error:
		if error.code == "amount_too_small":
			frappe.throw(_("This amount is too small for a payment by card. Give a larger one."))
		if error.code == "amount_too_large":
			frappe.throw(_("This amount is too large for a payment by card. Give a smaller one."))
		log_failure(checkout.name)
		frappe.throw(_("The payment page could not be opened. Please try again, or write to us."))
	checkout.db_set("session_id", session.id)
	return session.url


def get_session_params(checkout) -> dict:
	"""What Stripe's page needs to know about *checkout*."""
	page = frappe.db.get_value(GIFT_PAGE, checkout.donation_page, ["title", "slug"], as_dict=True)
	campaign = checkout.campaign and frappe.db.get_value(CAMPAIGN, checkout.campaign, "campaign_name")
	address = get_url(f"/donate/{page.slug}")
	back = {"back": 1, **({"campaign": checkout.campaign} if campaign else {})}
	price = {
		"currency": checkout.currency.lower(),
		"unit_amount": to_units(checkout.amount, checkout.currency),
		"product_data": {"name": campaign or page.title},
	}
	return {
		"mode": "payment",
		"submit_type": "donate",
		"line_items": [{"price_data": price, "quantity": 1}],
		"customer_email": checkout.email,
		"client_reference_id": checkout.name,
		# Stripe puts the ID in place of the braces.
		"success_url": f"{address}?session_id={{CHECKOUT_SESSION_ID}}",
		"cancel_url": f"{address}?{urlencode(back)}",
		# With this address Stripe sends its receipt.
		"payment_intent_data": {"description": checkout.name, "receipt_email": checkout.email},
	}


def check_checkout(name: str) -> str:
	"""Ask Stripe about the checkout *name*, record its gift when it is paid, and return where it stands:
	paid, waiting (the bank still works on it), open or expired."""
	checkout = frappe.get_doc(CHECKOUT, name)
	if checkout.status == "Paid":
		return "paid"
	try:
		with connect(checkout.stripe_account) as stripe:
			session = stripe.checkout.sessions.retrieve(
				checkout.session_id, params={"expand": ["payment_intent"]}
			)
	except StripeError as error:
		if not error.is_unknown:
			raise
		log_failure(name)
		checkout.db_set("status", "Expired")
		return "expired"

	# Stripe took its time, so somebody else may have recorded the gift since.
	checkout = frappe.get_doc(CHECKOUT, name, for_update=True)
	if checkout.status == "Paid":
		return "paid"
	if session.payment_status == "paid":
		_record_checkout(checkout, session)
		return "paid"
	if session.status == "expired" or _is_refused(session):
		checkout.db_set("status", "Expired")
		return "expired"
	return "waiting" if session.status == "complete" else "open"


def _is_refused(session) -> bool:
	"""Whether the bank said no after its giver had left Stripe's page, as with a payment from an account."""
	intent = session.payment_intent
	return session.status == "complete" and bool(intent) and intent.status in REFUSED


def _record_checkout(checkout, session) -> None:
	"""Record what was paid on Stripe's page. The caller holds the lock on *checkout*."""
	payment = _read_session(session)
	supporter = find_or_make_supporter(checkout.missionary, checkout.email, checkout.giver_name)
	# A page, campaign or fund can be deleted while its giver pays.
	links = {"donation_page": GIFT_PAGE, "campaign": CAMPAIGN, "fund": FUND}
	given_through = {
		field: checkout.get(field)
		for field, doctype in links.items()
		if checkout.get(field) and frappe.db.exists(doctype, checkout.get(field))
	}
	donation = record_payment(payment, supporter=supporter, missionary=checkout.missionary, **given_through)
	checkout.db_set(
		{"status": "Paid", "donation": donation, "amount": payment.amount, "currency": payment.currency}
	)


def _read_session(session) -> frappe._dict:
	"""What was paid on Stripe's page. When a giver paid in the money of their own country, this is what it
	came to in the currency of the gift page."""
	converted = session.get("currency_conversion")
	if converted:
		units, currency = converted.amount_total, converted.source_currency
	else:
		units, currency = session.amount_total, session.currency
	intent = session.payment_intent
	return _get_payment(intent.id, units, currency, intent.created)


def _get_payment(reference: str, units: int, currency: str, timestamp: int) -> frappe._dict:
	currency = currency.upper()
	return frappe._dict(
		reference=reference,
		amount=from_units(units, currency),
		currency=currency,
		paid_at=to_local_time(timestamp),
	)


def record_payment(payment, **gift) -> str:
	"""Record a *payment* that Stripe took as a Donation, once, and return its name. The caller holds the lock
	on the record that the payment belongs to."""
	recorded = frappe.db.get_value(DONATION, {"reference": payment.reference})
	if recorded:
		return recorded
	donation = {
		"doctype": DONATION,
		"amount": payment.amount,
		"currency": payment.currency,
		"donation_date": payment.paid_at.date(),
		"payment_method": "Online",
		"reference": payment.reference,
		**gift,
	}
	return frappe.get_doc(donation).insert(ignore_permissions=True).name


# --- Jobs --------------------------------------------------------------------------------------------


def check_open_checkouts() -> None:
	"""Hourly job: record the gifts of givers who paid and did not come back, or whose bank was slow. It also
	runs while online giving is switched off, because somebody may have paid just before."""
	check_each(CHECKOUT, {"status": "Started"}, check_checkout)


def delete_unpaid_checkouts() -> None:
	"""Daily job: forget who opened Stripe's page and did not give."""
	created = ["<", add_days(now_datetime(), -KEEP_UNPAID_DAYS)]
	frappe.db.delete(CHECKOUT, {"status": ["!=", "Paid"], "creation": created})


def check_each(doctype: str, filters: dict, check) -> None:
	"""Ask Stripe about each record on its own: when one fails, the others still get their gift, and it is
	asked about again next time. An account that does not answer is not asked again now."""
	silent = set()
	for row in frappe.get_all(
		doctype, filters=filters, fields=["name", "stripe_account"], order_by="creation"
	):
		if row.stripe_account in silent:
			continue
		try:
			check(row.name)
		except Exception as error:
			frappe.db.rollback()
			log_failure(row.name)
			if isinstance(error, StripeError) and not error.is_unknown:
				silent.add(row.stripe_account)
		# A payment stays recorded, and its lock ends, before Stripe is asked about the next one.
		frappe.db.commit()
