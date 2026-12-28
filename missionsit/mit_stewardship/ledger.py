# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The General Ledger lines that gifts, expenses, fund transfers and paid reimbursements post, and the
balance of each account.

Each of those records posts its own lines when it is saved, marked with the record they come from, and
takes them away when it is deleted. A posted line is changed only through its record. A line added by hand
in the General Ledger has no record behind it. An account's balance is its opening balance plus its
ledger lines: income adds, an expense takes away, and a transfer line carries its own sign. When a balance
changes, the reconciliations of that account are worked out again.
"""

import frappe
from frappe import _
from frappe.utils import flt

LEDGER = "Mit Stewardship General Ledger"
ACCOUNT = "Mit Stewardship Account"
FUND = "Mit Stewardship Fund"
RECONCILIATION = "Mit Stewardship Reconciliation"
# The fields of a ledger line that a record sets; a line is posted again only when one of them changes.
LINE_FIELDS = (
	"entry_type",
	"entry_date",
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
	new = [{field: line.get(field) for field in LINE_FIELDS} for line in lines]
	if [_comparable(line) for line in old] == [_comparable(line) for line in new]:
		return
	if old:
		frappe.db.delete(LEDGER, {"name": ["in", [line.name for line in old]]})
	for line in new:
		entry = frappe.get_doc(
			{
				"doctype": LEDGER,
				**line,
				"missionary": doc.missionary,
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


def get_balance(account: str, on=None) -> float:
	"""The balance of *account*: its opening balance and its ledger lines, up to the day *on* if given."""
	opening = flt(frappe.db.get_value(ACCOUNT, account, "opening_balance"))
	until = "and entry_date <= %(on)s" if on else ""
	moved = frappe.db.sql(
		f"""select sum(case entry_type when 'Expense' then -amount else amount end)
		from `tab{LEDGER}` where stewardship_account = %(account)s {until}""",
		{"account": account, "on": on},
	)[0][0]
	return opening + flt(moved)


def refresh_balances(accounts) -> None:
	"""Set the balance of each of *accounts*, and work out its reconciliations again."""
	for account in {a for a in accounts if a}:
		frappe.db.set_value(ACCOUNT, account, "current_balance", get_balance(account), update_modified=False)
		_refresh_reconciliations(account)


def _refresh_reconciliations(account: str) -> None:
	for row in frappe.get_all(
		RECONCILIATION,
		filters={"account": account},
		fields=["name", "statement_date", "statement_balance", "balance_here", "explanation"],
	):
		balance = get_balance(account, row.statement_date)
		if round(balance - flt(row.balance_here), 2):
			values = compare(row.statement_balance, balance, row.explanation)
			frappe.db.set_value(
				RECONCILIATION, row.name, {"balance_here": balance, **values}, update_modified=False
			)


def compare(statement_balance: float, balance: float, explanation: str | None = None) -> dict:
	"""The difference between a statement's balance and the one here, and the status it gives."""
	difference = round(flt(statement_balance) - flt(balance), 2)
	if not difference:
		status = "Matched"
	else:
		status = "Explained" if (explanation or "").strip() else "Does Not Match"
	return {"difference": difference, "status": status}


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
				_("{0} {1} belongs to another missionary.").format(_(df.label), value),
				frappe.PermissionError,
			)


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
