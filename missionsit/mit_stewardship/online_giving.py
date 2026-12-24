# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Gifts by card, through Stripe.

The giver says on /donate/<slug> what they want to give, pays on Stripe's own page (a Checkout Session) and
comes back. The payments app keeps the keys, in Stripe Settings, and brings the stripe library. Its own card
page is not used: it charges the amount that the browser sends, counts every currency in hundredths, which is
wrong for yen, and cannot do the extra check that many banks ask for.

A gift that repeats is a subscription at Stripe and a Recurring Donation here. Stripe charges the card by itself.

There is no webhook to set up, because that step is easy to get wrong. The site asks Stripe instead: when the
giver comes back, every hour about each checkout that is still open, and every day about each gift that repeats.
All of them end in record_payment, under a lock on the checkout or the Recurring Donation, so one payment makes
one gift. What was paid, and in which currency, is what Stripe says.
"""

from contextlib import contextmanager
from datetime import UTC, date, datetime
from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_datetime, get_url, getdate, now_datetime
from frappe.utils.data import convert_utc_to_system_timezone
from frappe.utils.password import get_decrypted_password

from missionsit.mit_contacts.doctype.mit_contacts_supporter.mit_contacts_supporter import (
	find_or_make_supporter,
)
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import get_open_fund

CHECKOUT = "Mit Stewardship Checkout"
DONATION = "Mit Stewardship Donation"
RECURRING = "Mit Stewardship Recurring Donation"
PLEDGE = "Mit Stewardship Pledge"
GIFT_PAGE = "Mit Stewardship Donation Page"
CAMPAIGN = "Mit Web App Campaign"
WEB_APP = "Mit Configs Web App Settings"
STRIPE_SETTINGS = "Stripe Settings"

ONE_TIME = "One-time"
# How often a gift can repeat, in Stripe's words.
REPEATS = {
	"Monthly": {"interval": "month", "interval_count": 1},
	"Quarterly": {"interval": "month", "interval_count": 3},
	"Annual": {"interval": "year", "interval_count": 1},
}
# A checkout that nobody paid keeps the giver's name and email this long.
KEEP_UNPAID_DAYS = 30
# A gift that ended this many days ago may still have a payment from before that.
ENDED_LATELY_DAYS = 14
# What Stripe calls a payment that will not come any more, and a subscription that charges no card any more.
REFUSED = {"requires_payment_method", "canceled"}
ENDED = {"canceled", "incomplete_expired"}
# What the answer about a checkout holds in full, and not only by its ID.
EXPANDED = {"expand": ["payment_intent", "subscription", "invoice"]}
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


def get_active_campaign(name: str | None, missionary: str, day: date | None = None) -> dict | None:
	"""The campaign *name*, when it is an active one of *missionary* and *day*, or today, is not after
	its end date."""
	if not name:
		return None
	filters = {"name": name, "missionary": missionary, "status": "Active"}
	campaign = frappe.db.get_value(CAMPAIGN, filters, ["name", "campaign_name", "end_date"], as_dict=True)
	if campaign and campaign.end_date and campaign.end_date < (day or getdate()):
		return None
	return campaign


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
	if checkout.frequency in REPEATS:
		price["recurring"] = REPEATS[checkout.frequency]
		kind = {"mode": "subscription", "subscription_data": {"description": checkout.name}}
	else:
		# With this address Stripe sends its receipt. It has no such field for a gift that repeats.
		intent = {"description": checkout.name, "receipt_email": checkout.email}
		kind = {"mode": "payment", "submit_type": "donate", "payment_intent_data": intent}
	return {
		**kind,
		"line_items": [{"price_data": price, "quantity": 1}],
		"customer_email": checkout.email,
		"client_reference_id": checkout.name,
		# Stripe puts the ID in place of the braces.
		"success_url": f"{address}?session_id={{CHECKOUT_SESSION_ID}}",
		"cancel_url": f"{address}?{urlencode(back)}",
	}


def check_checkout(name: str) -> str:
	"""Ask Stripe about the checkout *name*, record its gift when it is paid, and return where it stands:
	paid, waiting (the bank still works on it), open or expired."""
	checkout = frappe.get_doc(CHECKOUT, name)
	if checkout.status == "Paid":
		return "paid"
	try:
		with connect(checkout.stripe_account) as stripe:
			session = stripe.checkout.sessions.retrieve(checkout.session_id, params=EXPANDED)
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
	intent, subscription = session.payment_intent, session.subscription
	return session.status == "complete" and bool(
		(intent and intent.status in REFUSED) or (subscription and subscription.status in ENDED)
	)


def _record_checkout(checkout, session) -> None:
	"""Record what was paid on Stripe's page. The caller holds the lock on *checkout*."""
	payment = _read_invoice(session.invoice) if session.subscription else _read_session(session)
	# A page or campaign can be deleted while its giver pays.
	links = {"donation_page": GIFT_PAGE, "campaign": CAMPAIGN}
	gift = {
		field: checkout.get(field)
		for field, doctype in links.items()
		if checkout.get(field) and frappe.db.exists(doctype, checkout.get(field))
	}
	gift["missionary"] = checkout.missionary
	gift["fund"] = get_open_fund(checkout.fund, checkout.missionary)
	gift["supporter"] = find_or_make_supporter(checkout.missionary, checkout.email, checkout.giver_name)
	if session.subscription:
		recurring = _start_recurring(checkout, session.subscription, payment, gift)
		gift |= {"is_recurring": 1, "recurring_donation": recurring}
		checkout.db_set("recurring_donation", recurring)
	donation = record_payment(payment, **gift)
	checkout.db_set(
		{"status": "Paid", "donation": donation, "amount": payment.amount, "currency": payment.currency}
	)


def _start_recurring(checkout, subscription, payment, gift: dict) -> str:
	"""Keep a gift that repeats as a Recurring Donation, and return its name."""
	doc = frappe.get_doc(
		{
			"doctype": RECURRING,
			**{field: value for field, value in gift.items() if field != "campaign"},
			"pledge": _find_pledge(gift["supporter"], payment.currency),
			"amount": payment.amount,
			"currency": payment.currency,
			"frequency": checkout.frequency,
			"start_date": payment.paid_at.date(),
			"next_payment_date": to_local_time(subscription.current_period_end).date(),
			"payment_method": "Stripe",
			"stripe_account": checkout.stripe_account,
			"gateway_subscription_id": subscription.id,
			"last_payment_on": payment.paid_at,
		}
	)
	doc.flags.from_stripe = True
	return doc.insert(ignore_permissions=True).name


def _find_pledge(supporter: str, currency: str) -> str | None:
	"""The pledge that a new recurring gift of *supporter* in *currency* pays: their only one in it, as on the
	form, unless another recurring gift pays it already. An empty currency is the site's own."""
	regular = {"status": ["in", ["Promised", "Giving"]], "frequency": ["!=", ONE_TIME]}
	found = frappe.get_all(PLEDGE, filters={"supporter": supporter, **regular}, fields=["name", "currency"])
	site_currency = frappe.db.get_default("currency")
	pledges = [pledge.name for pledge in found if (pledge.currency or site_currency) == currency]
	if len(pledges) != 1 or frappe.db.exists(RECURRING, {"pledge": pledges[0], "status": "Active"}):
		return None
	return pledges[0]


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


def _read_invoice(invoice) -> frappe._dict:
	"""What was paid for one turn of a gift that repeats."""
	paid_at = invoice.status_transitions.paid_at
	return _get_payment(invoice.id, invoice.amount_paid, invoice.currency, paid_at)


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


def forget_deleted(doc, method=None) -> None:
	"""after_delete of what an Online Gift names: empty the link, because the next record can get the number of
	the one that was deleted."""
	for field in frappe.get_meta(CHECKOUT).get_link_fields():
		if field.options == doc.doctype:
			frappe.db.set_value(CHECKOUT, {field.fieldname: doc.name}, field.fieldname, None)


# --- Gifts that repeat -------------------------------------------------------------------------------


def check_subscription(name: str) -> None:
	"""Record what Stripe took for the Recurring Donation *name* since the last payment, and end it when it has
	ended at Stripe. Only later payments count, so a gift that was deleted here after a refund stays deleted."""
	gift = frappe.get_doc(RECURRING, name)
	paid = {"subscription": gift.gateway_subscription_id, "status": "paid", "limit": 100}
	with connect(gift.stripe_account) as stripe:
		subscription = stripe.subscriptions.retrieve(gift.gateway_subscription_id)
		invoices = stripe.invoices.list(params=paid).data

	gift = frappe.get_doc(RECURRING, name, for_update=True)
	last = get_datetime(gift.last_payment_on)
	payments = [_read_invoice(invoice) for invoice in invoices if invoice.amount_paid]
	for payment in sorted(payments, key=lambda payment: payment.paid_at):
		if payment.paid_at > last:
			_record_renewal(gift, payment)
			gift.db_set("last_payment_on", payment.paid_at, update_modified=False)

	# While a card fails, the date stays in the past, and the Stewardship home shows the gift as overdue.
	if subscription.status == "active":
		next_date = to_local_time(subscription.current_period_end).date()
		gift.db_set("next_payment_date", next_date, update_modified=False)
	elif subscription.status in ENDED and gift.status in ("Active", "Paused"):
		gift.status = "Cancelled"
		gift.flags.from_stripe = True
		gift.save(ignore_permissions=True)


def _record_renewal(gift, payment) -> None:
	"""Record one more *payment* of the Recurring Donation *gift*. Its campaign gets it until that ends."""
	campaign = frappe.db.get_value(CHECKOUT, {"recurring_donation": gift.name}, "campaign")
	campaign = get_active_campaign(campaign, gift.missionary, payment.paid_at.date())
	record_payment(
		payment,
		supporter=gift.supporter,
		missionary=gift.missionary,
		donation_page=gift.donation_page,
		campaign=campaign.name if campaign else None,
		fund=get_open_fund(gift.fund, gift.missionary),
		is_recurring=1,
		recurring_donation=gift.name,
	)


def change_subscription(gift) -> None:
	"""Do at Stripe what the new status of the Recurring Donation *gift* says. When that fails the change is
	refused, so that nobody believes a gift has stopped while the card is still charged."""
	name = gift.gateway_subscription_id
	goes_on = gift.status in ("Active", "Paused")
	try:
		with connect(gift.stripe_account) as stripe:
			ended = stripe.subscriptions.retrieve(name).status in ENDED
			if goes_on and not ended:
				# While it is paused, Stripe voids what would be due.
				pause = {"behavior": "void"} if gift.status == "Paused" else ""
				stripe.subscriptions.update(name, params={"pause_collection": pause})
			elif not ended:
				stripe.subscriptions.cancel(name)
	except StripeError as error:
		log_failure(gift.name)
		if gift.flags.stopped_by_giver:
			frappe.throw(_("Your gift could not be stopped. Please try again later, or contact the office."))
		if goes_on or (_get_secret_key(gift.stripe_account) and not error.is_unknown):
			frappe.throw(
				_("Stripe could not change this gift, so it stays as it was. Please try again later.")
			)
		# The site has other keys now, or none. The office can still close the gift, and hears what is left to do.
		frappe.msgprint(
			_("Stripe does not know this gift any more. If the card is still charged, stop it in Stripe."),
			indicator="orange",
		)
		return
	if goes_on and ended:
		frappe.throw(_("This gift has ended at Stripe. The giver can start a new one on the gift page."))


# --- Jobs --------------------------------------------------------------------------------------------


def check_open_checkouts() -> None:
	"""Hourly job: record the gifts of givers who paid and did not come back, or whose bank was slow. It also
	runs while online giving is switched off, because somebody may have paid just before."""
	check_each(CHECKOUT, {"status": "Started"}, check_checkout)


def check_subscriptions() -> None:
	"""Daily job: record the payments of the gifts that repeat, also those from just before one ended."""
	ended_lately = [">", add_days(now_datetime(), -ENDED_LATELY_DAYS)]
	for filters in (
		{"status": ["in", ["Active", "Paused"]]},
		{"status": ["in", ["Cancelled", "Completed"]], "modified": ended_lately},
	):
		check_each(RECURRING, {"stripe_account": ["is", "set"], **filters}, check_subscription)


def delete_unpaid_checkouts() -> None:
	"""Daily job: forget who opened Stripe's page and did not give. Stripe closes the page after a day, so one
	that still counts as started could not be asked about or recorded, and may have been paid."""
	created = ["<", add_days(now_datetime(), -KEEP_UNPAID_DAYS)]
	frappe.db.delete(CHECKOUT, {"status": "Expired", "creation": created})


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
