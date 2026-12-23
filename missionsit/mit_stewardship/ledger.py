# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The General Ledger lines that gifts, expenses, fund transfers and paid reimbursements post, and the
balance of each account.

Each of those records posts its own lines when it is saved, marked with the record they come from, and
takes them away when it is deleted. A posted line is changed only through its record. A line added by hand
in the General Ledger has no record behind it. An account's balance is its opening balance plus its
ledger lines: income adds, an expense takes away, and a transfer line carries its own sign.
"""

import frappe
from frappe import _
from frappe.desk.search import get_link_title
from frappe.utils import date_diff, flt

from missionsit.module_home import sum_in_currency

LEDGER = "Mit Stewardship General Ledger"
ACCOUNT = "Mit Stewardship Account"
FUND = "Mit Stewardship Fund"
PERIOD = "Mit Stewardship Financial Period"
EXPENSE = "Mit Stewardship Expense"
CLAIM = "Mit Stewardship Reimbursement"
# The fields of a ledger line that a record sets; a line is posted again only when one of them changes.
LINE_FIELDS = (
	"missionary",
	"entry_type",
	"entry_date",
	"period",
	"fund",
	"stewardship_account",
	"account",
	"amount",
	"currency",
	"description",
)


def post(doc, lines: list[dict]) -> None:
	"""Replace the ledger lines that *doc* posted with *lines*, and refresh the balances they touch."""
	old = frappe.get_all(
		LEDGER,
		filters={"source_doctype": doc.doctype, "source_name": doc.name},
		fields=["name", *LINE_FIELDS],
		order_by="creation asc",
	)
	new = [
		{field: line.get(field) for field in LINE_FIELDS}
		| {"missionary": doc.missionary, "period": get_period(line["entry_date"])}
		for line in lines
	]
	if [_comparable(line) for line in old] == [_comparable(line) for line in new]:
		return
	if old:
		frappe.db.delete(LEDGER, {"name": ["in", [line.name for line in old]]})
	for line in new:
		entry = frappe.get_doc(
			{
				"doctype": LEDGER,
				**line,
				"reference": doc.name,
				"source_doctype": doc.doctype,
				"source_name": doc.name,
			}
		)
		entry.flags.from_source = True
		entry.insert(ignore_permissions=True)
	refresh_balances(
		{line.stewardship_account for line in old} | {line["stewardship_account"] for line in new}
	)


def unpost(doc, method=None) -> None:
	"""Take away the ledger lines that *doc* posted: on_trash, or when it no longer posts any."""
	post(doc, [])


def _comparable(line) -> tuple:
	return tuple(round(flt(line.get(f)), 2) if f == "amount" else str(line.get(f) or "") for f in LINE_FIELDS)


def get_periods(start, end, without: str | None = None) -> list:
	"""The financial periods that cover a day from *start* to *end*, the longest first."""
	found = frappe.get_all(
		PERIOD,
		filters={"start_date": ["<=", end], "end_date": [">=", start], "name": ["!=", without or ""]},
		fields=["name", "start_date", "end_date"],
		order_by="name asc",
	)
	return sorted(found, key=lambda period: date_diff(period.end_date, period.start_date), reverse=True)


def get_period(date) -> str | None:
	"""The financial period of a line dated *date*: the month and not its year when both are periods, because
	a line holds only one."""
	periods = get_periods(date, date)
	return periods[-1].name if periods else None


def set_periods(start, end, without: str | None = None) -> None:
	"""Give the posted lines dated from *start* to *end* their financial period again: a period there was
	added, moved or, with *without*, is being deleted. A line added by hand keeps its own."""
	line = frappe.qb.DocType(LEDGER)
	posted = line.source_name.isnotnull() & line.entry_date[start:end]
	frappe.qb.update(line).set(line.period, None).where(posted).run()
	for period in get_periods(start, end, without):
		covered = line.entry_date[period.start_date : period.end_date]
		frappe.qb.update(line).set(line.period, period.name).where(posted & covered).run()


def get_balance(account) -> tuple[float, int]:
	"""What *account*, a document or its row, holds: its opening balance and its ledger lines. Also how
	many lines are in another currency, and so left out."""
	lines = frappe.get_all(
		LEDGER, filters={"stewardship_account": account.name}, fields=["entry_type", "amount", "currency"]
	)
	moved, left_out = sum_in_currency(
		((-line.amount if line.entry_type == "Expense" else line.amount, line.currency) for line in lines),
		account.currency,
	)
	return flt(account.opening_balance) + moved, left_out


def refresh_balances(accounts) -> None:
	"""Work out again the balance of each of *accounts*."""
	for name in {a for a in accounts if a}:
		account = frappe.db.get_value(ACCOUNT, name, ["name", "opening_balance", "currency"], as_dict=True)
		if account:
			frappe.db.set_value(
				ACCOUNT, name, "current_balance", get_balance(account)[0], update_modified=False
			)


def check_accounts(doc, method=None) -> None:
	"""validate: refuse an account or fund of another missionary. A link field checks only that the
	record exists. A fund with no missionary is shared by every missionary."""
	for df in doc.meta.get_link_fields():
		value = doc.get(df.fieldname)
		if not value or df.options not in (ACCOUNT, FUND):
			continue
		owner = frappe.db.get_value(df.options, value, "missionary")
		if owner and owner != doc.get("missionary"):
			frappe.throw(
				_("{0} {1} belongs to another missionary.").format(
					_(df.label), get_link_title(df.options, value)
				),
				frappe.PermissionError,
			)
	check_currency(doc)


def check_currency(doc) -> None:
	"""Refuse an amount in another currency than its account's, because the balance would leave it out. An
	empty currency is the site's own. A record that has both already can still be saved."""
	fields = [df.fieldname for df in doc.meta.get_link_fields() if df.options == ACCOUNT]
	if doc.flags.from_source or not any(doc.has_value_changed(field) for field in (*fields, "currency")):
		return
	site_currency = frappe.db.get_default("currency")
	currencies = {
		frappe.db.get_value(ACCOUNT, doc.get(field), "currency") or site_currency
		for field in fields
		if doc.get(field)
	}
	if len(currencies) > 1:
		text = _("These accounts are in two currencies. Add a General Ledger line for each account instead.")
	elif not currencies or (doc.currency or site_currency) in currencies:
		return
	elif doc.doctype == CLAIM:
		text = _(
			"The account is in {0}. Leave Paid Into empty, and add what it received as a General Ledger line."
		)
	elif doc.doctype == EXPENSE or doc.get("entry_type") == "Expense":
		text = _("Enter the amount the account paid, in the account's currency ({0}).")
	else:
		text = _("Enter the amount the account received, in the account's currency ({0}).")
	frappe.throw(text.format(currencies.pop()))


# --- What each record posts ---------------------------------------------------------------------


def post_donation(doc, method=None) -> None:
	"""on_update of a gift: one income line."""
	post(
		doc,
		[
			{
				"entry_type": "Income",
				"entry_date": doc.donation_date,
				"fund": doc.fund,
				"stewardship_account": doc.deposited_to,
				"account": "Donation",
				"amount": doc.amount,
				"currency": doc.currency,
				"description": frappe.db.get_value("Mit Contacts Supporter", doc.supporter, "full_name"),
			}
		],
	)


def post_expense(doc, method=None) -> None:
	"""on_update of an expense: one expense line, under the expense's category."""
	post(
		doc,
		[
			{
				"entry_type": "Expense",
				"entry_date": doc.expense_date,
				"fund": doc.fund,
				"stewardship_account": doc.paid_from,
				"account": doc.category,
				"amount": doc.amount,
				"currency": doc.currency,
				"description": doc.description,
			}
		],
	)
