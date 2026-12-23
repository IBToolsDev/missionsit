# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Stewardship home, read by the shared module home island.

What came in and when, what it went to, what is on hand in each account, what is committed
each month, how the budget is holding, and the receipts, claims, statements and renewals that
need a hand.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

DONATION = "Mit Stewardship Donation"
RECURRING = "Mit Stewardship Recurring Donation"
PLEDGE = "Mit Stewardship Pledge"
FUND = "Mit Stewardship Fund"
BUDGET = "Mit Stewardship Budget"
EXPENSE = "Mit Stewardship Expense"
PERIOD = "Mit Stewardship Financial Period"
ACCOUNT = "Mit Stewardship Account"
REIMBURSEMENT = "Mit Stewardship Reimbursement"
GIVING_STATEMENT = "Mit Stewardship Giving Statement"
AGENCY_STATEMENT = "Mit Stewardship Agency Statement"

SETTINGS = ModuleSettings("Mit Configs Stewardship Settings")


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	months = mh.month_keys()
	gifts = mh.rows(
		DONATION,
		{"donation_date": [">=", months[0]]},
		["name", "donation_date", "amount", "currency", "supporter", "fund"],
	)
	currency = mh.one_currency(gifts)
	this_month = [g for g in gifts if g.donation_date and frappe.utils.getdate(g.donation_date) >= months[-1]]
	given_month = sum(g.amount or 0 for g in this_month)
	given_year = sum(g.amount or 0 for g in gifts)
	monthly, monthly_currency = _committed()
	givers = len({g.supporter for g in gifts if g.supporter})

	if gifts:
		headline = _("{0} given in the last 12 months, from {1} givers.").format(
			_money(given_year, currency), givers
		)
	else:
		headline = _("No gifts recorded in the last 12 months. Record the first one.")

	return mh.home(
		module="stewardship",
		title=_("Stewardship"),
		icon="circle-dollar-sign",
		sidebar="Stewardship",
		lede=_(
			"Donations, pledges and recurring gifts rolled up into funds, the accounts the money sits in, "
			"and the expenses, claims and statements that keep the books straight."
		),
		headline=headline,
		headline_reads=DONATION,
		stats=[
			mh.stat(
				_("Given this month"),
				given_month,
				DONATION,
				{"donation_date": [">=", months[-1]]},
				money=True,
				currency=mh.one_currency(this_month) or currency,
				hint=_("since the 1st"),
			),
			mh.stat(
				_("Last 12 months"),
				given_year,
				DONATION,
				{"donation_date": [">=", months[0]]},
				money=True,
				currency=currency,
				hint=_("all gifts"),
			),
			mh.stat(
				_("Committed a month"),
				monthly,
				PLEDGE,
				{"status": "Giving"},
				money=True,
				currency=monthly_currency,
				hint=_("giving pledges and active recurring gifts"),
			),
			_on_hand(),
			_spent_this_month(months[-1]),
		],
		actions=[
			mh.action(_("Record a donation"), DONATION, "plus", primary=True),
			mh.action(_("New pledge"), PLEDGE, "handshake"),
			mh.action(_("Record an expense"), EXPENSE, "receipt"),
		],
		attention_rows=get_attention(),
		sections=[
			_trend(gifts, months, currency),
			_recent(),
			_by_fund(months[0]),
			_budget(),
			_accounts(),
			_claims(),
			_renewals(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Stewardship, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(
			_("Receipts to send"),
			DONATION,
			{"receipt_sent": 0, "donation_date": [">=", mh.days_ago(SETTINGS.receipt_window_days)]},
			"receipt",
		),
		mh.attention(
			_("Recurring gifts past their payment date"),
			RECURRING,
			{"status": "Active", "next_payment_date": ["<", today]},
			"repeat",
		),
		mh.attention(_("Pledges promised but not yet giving"), PLEDGE, {"status": "Promised"}, "hourglass"),
		mh.attention(_("Paused pledges"), PLEDGE, {"status": "Paused"}, "circle-pause"),
		mh.attention(
			_("Reimbursement claims sent and not yet paid"),
			REIMBURSEMENT,
			{"status": "Sent"},
			"receipt-text",
		),
		mh.attention(
			_("Reimbursement claims still in draft"), REIMBURSEMENT, {"status": "Draft"}, "file-pen"
		),
		mh.attention(_("Giving statements to send"), GIVING_STATEMENT, {"status": "Draft"}, "file-text"),
		mh.attention(_("Agency statements to check"), AGENCY_STATEMENT, {"status": "Received"}, "file-check"),
		mh.attention(
			_("Agency statements in question"),
			AGENCY_STATEMENT,
			{"status": "Questioned"},
			"circle-question-mark",
		),
	]


def _spent_this_month(since) -> dict:
	"""What the expenses recorded since *since* add up to."""
	expenses = mh.rows(EXPENSE, {"expense_date": [">=", since]}, ["name", "amount", "currency"])
	return mh.stat(
		_("Spent this month"),
		sum(e.amount or 0 for e in expenses),
		EXPENSE,
		{"expense_date": [">=", since]},
		money=True,
		currency=mh.one_currency(expenses),
		hint=mh.plural(len(expenses), _("1 expense"), _("{0} expenses")),
	)


def _on_hand() -> dict:
	"""What the active accounts hold between them."""
	accounts = mh.rows(ACCOUNT, {"is_active": 1}, ["name", "current_balance", "currency"])
	return mh.stat(
		_("Money on hand"),
		sum(a.current_balance or 0 for a in accounts),
		ACCOUNT,
		{"is_active": 1},
		money=True,
		currency=mh.one_currency(accounts),
		hint=mh.plural(len(accounts), _("in 1 account"), _("across {0} accounts"))
		if accounts
		else _("no accounts yet"),
	)


def _money(amount, currency) -> str:
	"""*amount* as money, in *currency* when there is one."""
	if currency:
		return frappe.utils.fmt_money(amount, precision=0, currency=currency)
	return f"{round(amount):,}"


def _committed() -> tuple[float, str | None]:
	"""Pledges that are giving and active recurring gifts, each turned into a monthly amount."""
	found = mh.rows(PLEDGE, {"status": "Giving"}, ["name", "amount", "frequency", "currency"]) + mh.rows(
		RECURRING, {"status": "Active"}, ["name", "amount", "frequency", "currency"]
	)
	total = sum((r.amount or 0) * mh.PER_MONTH.get(r.frequency, 0) for r in found)
	return round(total, 2), mh.one_currency(found)


def _trend(gifts, months, currency) -> dict:
	return mh.section(
		"chart",
		"trend",
		_("Given each month"),
		area="full",
		reads=DONATION,
		labels=mh.month_labels(months),
		values=mh.by_month(gifts, "donation_date", months, lambda g: g.amount or 0),
		type="line",
		money=True,
		currency=currency,
		total_label=_("given in the last 12 months"),
		empty=_("No gifts recorded in the last 12 months."),
	)


def _recent() -> dict:
	found = mh.rows(
		DONATION,
		{},
		[
			"name",
			"supporter",
			"fund",
			"amount",
			"currency",
			"donation_date",
			"payment_method",
			"is_first_gift",
			"receipt_sent",
		],
		order_by="donation_date desc, creation desc",
		limit=8,
	)
	mh.with_names(found, "supporter")
	return mh.section(
		"list",
		"recent",
		_("Latest gifts"),
		rows=[
			mh.row(
				g.supporter or _("Anonymous"),
				DONATION,
				g.name,
				meta=mh.join(g.fund, _(g.payment_method) if g.payment_method else ""),
				date=mh.iso(g.donation_date),
				badge=_("First gift") if g.is_first_gift else None,
				tone="green" if g.is_first_gift else None,
				amount=g.amount or 0,
				currency=g.currency,
			)
			for g in found
		],
		empty=_("No gifts recorded yet."),
		more=mh.more(_("All donations"), DONATION),
	)


def _by_fund(since) -> dict:
	bars, currency = mh.sum_rows(DONATION, "fund", "amount", {"donation_date": [">=", since]}, limit=8)
	return mh.section(
		"bars",
		"funds",
		_("Where the gifts went"),
		area="side",
		reads=DONATION,
		rows=bars,
		money=True,
		currency=currency,
		total_label=_("by fund, the last 12 months"),
		empty=_("No gifts in the last 12 months."),
		card=True,
	)


def _budget() -> dict:
	"""Budget lines for the open period that covers today, against what was spent in it."""
	today = mh.today()
	periods = mh.rows(
		PERIOD,
		{"is_closed": 0, "start_date": ["<=", today], "end_date": [">=", today]},
		["name", "period_name", "start_date", "end_date"],
		order_by="start_date desc",
		limit=1,
	)
	if not periods:
		return mh.section(
			"progress",
			"budget",
			_("Budget"),
			reads=BUDGET,
			rows=[],
			empty=_("No open financial period covers today. Add one to track spending against a budget."),
		)
	period = periods[0]
	lines = mh.rows(BUDGET, {"period": period.name}, ["name", "category", "missionary", "amount", "currency"])
	spent = {}
	for e in mh.rows(
		EXPENSE,
		{"expense_date": ["between", [period.start_date, period.end_date]]},
		["name", "category", "missionary", "amount"],
	):
		key = (e.category, e.missionary)
		spent[key] = spent.get(key, 0) + (e.amount or 0)
	lines.sort(
		key=lambda b: (spent.get((b.category, b.missionary), 0) / b.amount) if b.amount else 0, reverse=True
	)
	names = mh.titles(*mh.PERSON_LINKS["missionary"], [b.missionary for b in lines])
	return mh.section(
		"progress",
		"budget",
		_("Budget: {0}").format(period.period_name or period.name),
		money=True,
		over="bad",
		note=_("Spent against each line, the fullest first."),
		rows=[
			{
				"title": _(b.category) if b.category else b.name,
				"doctype": BUDGET,
				"name": b.name,
				"meta": names.get(b.missionary, b.missionary),
				"value": round(spent.get((b.category, b.missionary), 0), 2),
				"target": b.amount or 0,
				"currency": b.currency,
			}
			for b in lines[:8]
		],
		empty=_("No budget lines for this period yet."),
		more=mh.more(_("All budget lines"), BUDGET, {"period": period.name}),
	)


def _accounts() -> dict:
	"""Each active account's balance, the largest first."""
	found = mh.rows(
		ACCOUNT,
		{"is_active": 1},
		["name", "account_name", "current_balance", "currency"],
		order_by="current_balance desc",
		limit=8,
	)
	return mh.section(
		"bars",
		"accounts",
		_("Money in each account"),
		area="side",
		reads=ACCOUNT,
		rows=[
			{
				"label": a.account_name or a.name,
				"value": round(a.current_balance or 0, 2),
				"doctype": ACCOUNT,
				"filters": {"name": a.name},
			}
			for a in found
		],
		money=True,
		currency=mh.one_currency(found),
		total_label=_("on hand in active accounts"),
		empty=_("No accounts yet. Add the bank, cash or agency accounts the money sits in."),
		card=True,
	)


def _claims() -> dict:
	"""Reimbursement claims not yet settled, the oldest first."""
	found = mh.rows(
		REIMBURSEMENT,
		{"status": ["in", ["Draft", "Sent"]]},
		["name", "claim_title", "status", "paid_by", "total", "currency", "sent_on", "creation"],
		order_by="creation asc",
		limit=8,
	)
	return mh.section(
		"list",
		"claims",
		_("Claims waiting"),
		rows=[
			mh.row(
				c.claim_title or c.name,
				REIMBURSEMENT,
				c.name,
				meta=_(c.paid_by) if c.paid_by else "",
				date=mh.iso(c.sent_on),
				badge=c.status,
				tone="orange" if c.status == "Sent" else "gray",
				amount=c.total or 0,
				currency=c.currency,
			)
			for c in found
		],
		empty=_("No reimbursement claims waiting."),
		more=mh.more(_("All reimbursements"), REIMBURSEMENT),
	)


def _renewals() -> dict:
	"""Recurring gifts due in the next fortnight."""
	found = mh.rows(
		RECURRING,
		{
			"status": "Active",
			"next_payment_date": ["between", [mh.today(), mh.days_ahead(SETTINGS.renew_days - 1)]],
		},
		["name", "supporter", "amount", "currency", "frequency", "next_payment_date"],
		order_by="next_payment_date asc",
		limit=10,
	)
	mh.with_names(found, "supporter")
	return mh.section(
		"days",
		"renewals",
		_("Recurring gifts due"),
		area="side",
		reads=RECURRING,
		note=_("The next {0} days.").format(SETTINGS.renew_days),
		rows=[
			{
				"date": mh.iso(r.next_payment_date),
				"title": r.supporter or r.name,
				"meta": mh.join(
					frappe.utils.fmt_money(r.amount or 0, precision=0, currency=r.currency)
					if r.currency
					else r.amount,
					_(r.frequency) if r.frequency else "",
				),
				"icon": "repeat",
				"doctype": RECURRING,
				"name": r.name,
			}
			for r in found
		],
		empty=_("No recurring gifts due in the next {0} days.").format(SETTINGS.renew_days),
	)
