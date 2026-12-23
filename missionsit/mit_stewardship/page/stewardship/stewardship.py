# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Stewardship home, read by the shared module home island.

What came in and when, what it went to, what is on hand in each account, what is committed
each month, how the budget is holding, and the receipts, claims, statements and renewals that
need a hand.
"""

import frappe
from frappe import _
from frappe.utils import get_first_day, get_quarter_start, get_year_start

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
	this_month = [g for g in gifts if g.donation_date and frappe.utils.getdate(g.donation_date) >= months[-1]]
	givers = len({g.supporter for g in gifts if g.supporter})

	if gifts:
		headline = _("{0} given in the last 12 months, from {1} givers.").format(
			mh.amounts_text(_amounts(gifts), precision=0), givers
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
			mh.money_stat(
				_("Given this month"),
				_amounts(this_month),
				DONATION,
				{"donation_date": [">=", months[-1]]},
				hint=_("since the 1st"),
			),
			mh.money_stat(
				_("Last 12 months"),
				_amounts(gifts),
				DONATION,
				{"donation_date": [">=", months[0]]},
				hint=_("all gifts"),
			),
			mh.money_stat(
				_("Committed a month"),
				_committed(),
				PLEDGE,
				{"status": "Giving"},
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
			_trend(gifts, months),
			_recent(),
			_by_fund(months[0]),
			_pledged(),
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
	return mh.money_stat(
		_("Spent this month"),
		_amounts(expenses),
		EXPENSE,
		{"expense_date": [">=", since]},
		hint=mh.plural(len(expenses), _("1 expense"), _("{0} expenses")),
	)


def _on_hand() -> dict:
	"""What the active accounts hold between them."""
	accounts = mh.rows(ACCOUNT, {"is_active": 1}, ["name", "current_balance", "currency"])
	return mh.money_stat(
		_("Money on hand"),
		_amounts(accounts, "current_balance"),
		ACCOUNT,
		{"is_active": 1},
		hint=mh.plural(len(accounts), _("in 1 account"), _("across {0} accounts"))
		if accounts
		else _("no accounts yet"),
	)


def _amounts(records, field: str = "amount") -> list[tuple]:
	return [(r.get(field), r.currency) for r in records]


def _committed() -> list[tuple]:
	"""Pledges that are giving and active recurring gifts, each turned into a monthly amount. A recurring gift
	that pays one of those pledges counts once, with the pledge."""
	monthly = {"frequency": ["in", list(mh.PER_MONTH)]}
	fields = ["name", "amount", "frequency", "currency"]
	pledges = mh.rows(PLEDGE, {"status": "Giving", **monthly}, fields)
	counted = {pledge.name for pledge in pledges}
	recurring = mh.rows(RECURRING, {"status": "Active", **monthly}, [*fields, "pledge"])
	found = pledges + [gift for gift in recurring if gift.pledge not in counted]
	return [((r.amount or 0) * mh.PER_MONTH[r.frequency], r.currency) for r in found]


def _pledged() -> dict | None:
	"""What the giving pledges have brought in this month, quarter or year, against what was pledged for it. A
	one-time pledge has no such period, so it counts every gift."""
	if not (mh.can_read(PLEDGE) and mh.can_read(DONATION)):
		return None
	giving = {"status": "Giving"}
	pledges, currency, left_out = mh.in_one_currency(
		mh.rows(PLEDGE, giving, ["name", "amount", "currency", "frequency", "received"])
	)
	today = mh.today()
	year_start = get_year_start(today)
	gifts = mh.rows(
		DONATION,
		{"pledge": ["is", "set"], "donation_date": [">=", year_start]},
		["name", "pledge", "amount", "currency", "donation_date"],
	)
	return mh.section(
		"progress",
		"pledged",
		_("Pledged and received"),
		area="side",
		money=True,
		currency=currency,
		note=mh.join(_("The gifts recorded with a giving pledge."), mh.left_out_text(left_out)),
		rows=[
			{
				"title": label,
				"doctype": PLEDGE,
				"name": frequency,
				"filters": {**giving, "frequency": frequency},
				"meta": period,
				"value": _came_in(own, gifts, since, currency),
				"target": sum(p.amount or 0 for p in own),
			}
			for frequency, label, period, since in (
				("Monthly", _("Monthly pledges"), _("This month"), get_first_day(today)),
				("Quarterly", _("Quarterly pledges"), _("This quarter"), get_quarter_start(today)),
				("Annual", _("Annual pledges"), _("This year"), year_start),
				("One-time", _("One-time pledges"), _("So far"), None),
			)
			if (own := [p for p in pledges if p.frequency == frequency])
		],
		empty=_("No pledges are giving yet."),
		card=True,
	)


def _came_in(pledges, gifts, since, currency) -> float:
	"""What the *gifts* since *since* add up to for *pledges*, or without a date all that they received."""
	if not since:
		return sum(p.received for p in pledges)
	names = {p.name for p in pledges}
	return mh.sum_in_currency(
		[(g.amount, g.currency) for g in gifts if g.pledge in names and g.donation_date >= since], currency
	)[0]


def _trend(gifts, months) -> dict:
	gifts, currency, left_out = mh.in_one_currency(gifts)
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
		note=mh.left_out_text(left_out),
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
	funds = mh.titles(FUND, "fund_name", [g.fund for g in found])
	return mh.section(
		"list",
		"recent",
		_("Latest gifts"),
		rows=[
			mh.row(
				g.supporter or _("Anonymous"),
				DONATION,
				g.name,
				meta=mh.join(funds.get(g.fund), _(g.payment_method) if g.payment_method else ""),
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
		reads=DONATION,
		rows=bars,
		money=True,
		currency=currency,
		total_label=_("by fund, the last 12 months"),
		note=mh.left_out_text(left_out),
		empty=_("No gifts in the last 12 months."),
		card=True,
	)


def _budget() -> dict:
	"""The budget lines of the open periods that cover today, each against what was spent in its period."""
	today = mh.today()
	periods = {
		period.name: period
		for period in mh.rows(
			PERIOD,
			{"is_closed": 0, "start_date": ["<=", today], "end_date": [">=", today]},
			["name", "period_name", "start_date", "end_date"],
		)
	}
	if not periods:
		return mh.section(
			"progress",
			"budget",
			_("Budget"),
			reads=BUDGET,
			rows=[],
			empty=_("No open financial period covers today. Add one to track spending against a budget."),
		)
	in_periods = {"period": ["in", list(periods)]}
	lines = mh.rows(
		BUDGET, in_periods, ["name", "category", "missionary", "fund", "period", "amount", "currency"]
	)
	expenses = mh.rows(
		EXPENSE,
		{
			"expense_date": [
				"between",
				[min(p.start_date for p in periods.values()), max(p.end_date for p in periods.values())],
			]
		},
		["name", "category", "missionary", "fund", "expense_date", "amount", "currency"],
	)
	for line in lines:
		line.spent, line.left_out = _spent(line, periods[line.period], expenses)
	lines.sort(key=lambda line: line.spent / line.amount if line.amount else 0, reverse=True)
	names = mh.titles(*mh.PERSON_LINKS["missionary"], [line.missionary for line in lines])
	funds = mh.titles(FUND, "fund_name", [line.fund for line in lines])
	# One period is named in the title; with more, each line names its own.
	shown = {line.period for line in lines} or set(periods)
	only = periods[shown.pop()] if len(shown) == 1 else None
	return mh.section(
		"progress",
		"budget",
		_("Budget: {0}").format(only.period_name) if only else _("Budget"),
		money=True,
		over="bad",
		note=_("Spent against each line, the fullest first."),
		rows=[
			{
				"title": _(line.category) if line.category else line.name,
				"doctype": BUDGET,
				"name": line.name,
				"meta": mh.join(
					names.get(line.missionary, line.missionary),
					funds.get(line.fund),
					None if only else periods[line.period].period_name,
					mh.left_out_text(line.left_out),
				),
				"value": line.spent,
				"target": line.amount or 0,
				"currency": line.currency,
			}
			for line in lines[:8]
		],
		empty=_("No budget lines for this period yet."),
		more=mh.more(_("All budget lines"), BUDGET, in_periods),
	)


def _spent(line, period, expenses) -> tuple[float, int]:
	"""What *expenses* took from the budget *line* in its *period*, and how many are in another currency. A
	line with a fund counts only the expenses paid from that fund."""
	return mh.sum_in_currency(
		[
			(expense.amount, expense.currency)
			for expense in expenses
			if (expense.category, expense.missionary) == (line.category, line.missionary)
			and (not line.fund or expense.fund == line.fund)
			and period.start_date <= expense.expense_date <= period.end_date
		],
		line.currency,
	)


def _accounts() -> dict:
	"""Each active account's balance, the largest first, and their total when they share a currency."""
	found = mh.rows(
		ACCOUNT,
		{"is_active": 1},
		["name", "account_name", "current_balance", "currency"],
		order_by="current_balance desc",
		limit=8,
	)
	_same, currency, others = mh.in_one_currency(found)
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
				"currency": a.currency,
				"doctype": ACCOUNT,
				"filters": {"name": a.name},
			}
			for a in found
		],
		money=True,
		currency=currency,
		total_label=None if others else _("on hand in active accounts"),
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
