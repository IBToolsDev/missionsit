# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Stewardship home, read by the shared module home island.

What came in and when, what it went to and was spent on, what is on hand in each account, what is committed
each month, how the budget is holding, whether each account matches its statement, and the receipts,
claims, statements and renewals that need a hand.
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
RECONCILIATION = "Mit Stewardship Reconciliation"
ONLINE_GIFT = "Mit Stewardship Online Gift"

SETTINGS = ModuleSettings("Mit Configs Stewardship Settings")
CHECK_TONE = {"Matched": "green", "Does Not Match": "orange", "Explained": "accent"}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	months = mh.month_keys()
	every_gift = mh.rows(
		DONATION,
		{"donation_date": [">=", months[0]]},
		["name", "donation_date", "amount", "currency", "supporter", "fund"],
	)
	gifts, currency, left_out = mh.in_currency(every_gift)
	this_month = [g for g in gifts if g.donation_date and frappe.utils.getdate(g.donation_date) >= months[-1]]
	given_month = sum(g.amount or 0 for g in this_month)
	given_year = sum(g.amount or 0 for g in gifts)
	monthly, monthly_currency, monthly_left_out = _committed()
	givers = len({g.supporter for g in every_gift if g.supporter})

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
		stats=[
			mh.stat(
				_("Given this month"),
				given_month,
				DONATION,
				{"donation_date": [">=", months[-1]]},
				money=True,
				currency=currency,
				hint=_("since the 1st"),
			),
			mh.stat(
				_("Last 12 months"),
				given_year,
				DONATION,
				{"donation_date": [">=", months[0]]},
				money=True,
				currency=currency,
				hint=mh.left_out_text(left_out) or _("all gifts"),
			),
			mh.stat(
				_("Committed a month"),
				monthly,
				PLEDGE,
				{"status": "Giving"},
				money=True,
				currency=monthly_currency,
				hint=mh.left_out_text(monthly_left_out) or _("giving pledges and active recurring gifts"),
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
			_trend(gifts, months, currency, left_out),
			_recent(),
			_by_fund(months[0]),
			_spending(months[0]),
			_budget(),
			_accounts(),
			_checks(),
			_claims(),
			_renewals(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Stewardship, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(_("Online gifts to check"), ONLINE_GIFT, {"status": "Needs Review"}, "circle-alert"),
		mh.attention(
			_("Receipts to send"),
			DONATION,
			{"receipt_sent": 0, "donation_date": [">=", mh.days_ago(SETTINGS.receipt_window_days)]},
			"receipt",
		),
		mh.attention(
			_("Recurring gifts past their payment date"),
			RECURRING,
			{"status": "Active", "next_payment_date": mh.before(today)},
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
		mh.attention(
			_("Accounts that do not match their statement"),
			RECONCILIATION,
			{"status": "Does Not Match"},
			"scale",
		),
		_unchecked_accounts(),
	]


def _unchecked_accounts() -> dict | None:
	"""Active accounts with no reconciliation lately. An agency account has its Agency Statements, and one
	opened since then is not due yet."""
	if not mh.can_read(ACCOUNT) or not mh.can_read(RECONCILIATION):
		return None
	since = mh.days_ago(SETTINGS.check_account_days)
	checked = {
		r.account for r in mh.rows(RECONCILIATION, {"statement_date": [">=", since]}, ["name", "account"])
	}
	due = [
		a.name
		for a in mh.rows(ACCOUNT, {"is_active": 1}, ["name", "account_type", "opening_date"])
		if a.account_type != "Agency"
		and a.name not in checked
		and not (a.opening_date and frappe.utils.getdate(a.opening_date) > frappe.utils.getdate(since))
	]
	return {
		"label": _("Accounts not checked in {0} days").format(SETTINGS.check_account_days),
		"doctype": ACCOUNT,
		"filters": {"name": ["in", due]} if due else {},
		"icon": "landmark",
		"count": len(due),
	}


def _spent_this_month(since) -> dict:
	"""What the expenses recorded since *since* add up to."""
	expenses, currency, left_out = mh.in_currency(
		mh.rows(EXPENSE, {"expense_date": [">=", since]}, ["name", "amount", "currency"])
	)
	return mh.stat(
		_("Spent this month"),
		sum(e.amount or 0 for e in expenses),
		EXPENSE,
		{"expense_date": [">=", since]},
		money=True,
		currency=currency,
		hint=mh.left_out_text(left_out) or mh.plural(len(expenses), _("1 expense"), _("{0} expenses")),
	)


def _on_hand() -> dict:
	"""What the active accounts hold between them."""
	accounts, currency, left_out = mh.in_currency(
		mh.rows(ACCOUNT, {"is_active": 1}, ["name", "current_balance", "currency"])
	)
	return mh.stat(
		_("Money on hand"),
		sum(a.current_balance or 0 for a in accounts),
		ACCOUNT,
		{"is_active": 1},
		money=True,
		currency=currency,
		hint=mh.left_out_text(left_out)
		or (
			mh.plural(len(accounts), _("in 1 account"), _("across {0} accounts"))
			if accounts
			else _("no accounts yet")
		),
	)


def _money(amount, currency) -> str:
	"""*amount* as money, in *currency* when there is one."""
	if currency:
		return frappe.utils.fmt_money(amount, precision=0, currency=currency)
	return f"{round(amount):,}"


def _committed() -> tuple[float, str | None, int]:
	"""Pledges that are giving and active recurring gifts, each turned into a monthly amount; their currency;
	and how many in other currencies are left out."""
	found = mh.rows(PLEDGE, {"status": "Giving"}, ["name", "amount", "frequency", "currency"]) + mh.rows(
		RECURRING, {"status": "Active"}, ["name", "amount", "frequency", "currency"]
	)
	found, currency, left_out = mh.in_currency([r for r in found if mh.PER_MONTH.get(r.frequency)])
	total = sum((r.amount or 0) * mh.PER_MONTH[r.frequency] for r in found)
	return round(total, 2), currency, left_out


def _trend(gifts, months, currency, left_out) -> dict:
	return mh.section(
		"chart",
		"trend",
		_("Given each month"),
		area="full",
		labels=mh.month_labels(months),
		values=mh.by_month(gifts, "donation_date", months, lambda g: g.amount or 0),
		type="line",
		money=True,
		currency=currency,
		note=mh.left_out_text(left_out),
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
	mh.with_names(found, "supporter", "fund")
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
	bars, currency, left_out = mh.sum_rows(
		DONATION, "fund", "amount", {"donation_date": [">=", since]}, limit=8
	)
	return mh.section(
		"bars",
		"funds",
		_("Where the gifts went"),
		area="side",
		rows=bars,
		money=True,
		currency=currency,
		note=mh.left_out_text(left_out),
		total_label=_("by fund, the last 12 months"),
		empty=_("No gifts in the last 12 months."),
		card=True,
	)


def _spending(since) -> dict:
	bars, currency, left_out = mh.sum_rows(
		EXPENSE, "category", "amount", {"expense_date": [">=", since]}, limit=8
	)
	return mh.section(
		"bars",
		"spending",
		_("Where the money went"),
		area="side",
		rows=bars,
		money=True,
		currency=currency,
		note=mh.left_out_text(left_out),
		total_label=_("by category, the last 12 months"),
		empty=_("No expenses recorded in the last 12 months."),
		card=True,
	)


def _budget() -> dict:
	"""Budget lines for an open period that covers today, against what was spent in it: the latest to start
	period that has any lines, so a month with none does not hide the year's budget."""
	today = mh.today()
	periods = mh.rows(
		PERIOD,
		{"is_closed": 0, "start_date": ["<=", today], "end_date": [">=", today]},
		["name", "period_name", "start_date", "end_date"],
		order_by="start_date desc",
	)
	if not periods:
		return mh.section(
			"progress",
			"budget",
			_("Budget"),
			rows=[],
			empty=_("No open financial period covers today. Add one to track spending against a budget."),
		)
	budgeted = mh.rows(
		BUDGET,
		{"period": ["in", [p.name for p in periods]]},
		["name", "period", "category", "missionary", "fund", "amount", "currency"],
	)
	with_lines = {b.period for b in budgeted}
	period = next((p for p in periods if p.name in with_lines), periods[0])
	lines = [b for b in budgeted if b.period == period.name]
	spent = _spent_on_lines(
		lines,
		mh.rows(
			EXPENSE,
			{"expense_date": ["between", [period.start_date, period.end_date]]},
			["name", "category", "missionary", "fund", "amount", "currency"],
		),
	)
	lines.sort(key=lambda b: (spent[b.name] / b.amount) if b.amount else 0, reverse=True)
	names = mh.titles(*mh.NAME_LINKS["missionary"], [b.missionary for b in lines])
	funds = mh.titles(*mh.NAME_LINKS["fund"], [b.fund for b in lines])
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
				"meta": mh.join(names.get(b.missionary, b.missionary), funds.get(b.fund, b.fund)),
				"value": round(spent[b.name], 2),
				"target": b.amount or 0,
				"currency": b.currency,
			}
			for b in lines[:8]
		],
		empty=_("No budget lines for this period yet."),
		more=mh.more(_("All budget lines"), BUDGET, {"period": period.name}),
	)


def _spent_on_lines(lines, expenses) -> dict[str, float]:
	"""What was spent on each budget line, in its own currency. An expense counts for the line that names its
	fund, or else for the line of its category that names no fund."""
	site = frappe.db.get_default("currency")
	by_key = {}
	for line in lines:
		key = (line.missionary, line.category, line.currency or site, line.fund or "")
		by_key.setdefault(key, []).append(line.name)
	spent = dict.fromkeys((line.name for line in lines), 0)
	for e in expenses:
		key = (e.missionary, e.category, e.currency or site)
		for name in by_key.get((*key, e.fund or "")) or by_key.get((*key, "")) or []:
			spent[name] += e.amount or 0
	return spent


def _accounts() -> dict:
	"""Each active account's balance, the largest first."""
	found, currency, left_out = mh.in_currency(
		mh.rows(
			ACCOUNT,
			{"is_active": 1},
			["name", "account_name", "current_balance", "currency"],
			order_by="current_balance desc",
		)
	)
	return mh.section(
		"bars",
		"accounts",
		_("Money in each account"),
		area="side",
		rows=[
			{
				"label": a.account_name or a.name,
				"value": round(a.current_balance or 0, 2),
				"doctype": ACCOUNT,
				"filters": {"name": a.name},
			}
			for a in found[:8]
		],
		money=True,
		currency=currency,
		note=mh.left_out_text(left_out),
		total_label=_("on hand in active accounts"),
		empty=_("No accounts yet. Add the bank, cash or agency accounts the money sits in."),
		card=True,
	)


def _checks() -> dict:
	"""The latest reconciliations, each with what the statement and the books differ by."""
	found = mh.rows(
		RECONCILIATION,
		{},
		["name", "account_name", "statement_date", "status", "difference", "currency"],
		order_by="statement_date desc, creation desc",
		limit=5,
	)
	return mh.section(
		"list",
		"checks",
		_("Accounts checked"),
		area="side",
		rows=[
			mh.row(
				r.account_name or r.name,
				RECONCILIATION,
				r.name,
				date=mh.iso(r.statement_date),
				badge=r.status,
				tone=CHECK_TONE.get(r.status),
				**({"amount": r.difference, "currency": r.currency} if r.difference else {}),
			)
			for r in found
		],
		empty=_("No account checked yet. Compare one with its statement or count the cash."),
		more=mh.more(_("All reconciliations"), RECONCILIATION),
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
		area="side",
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
