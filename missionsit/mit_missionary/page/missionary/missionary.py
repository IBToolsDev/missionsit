# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Missionary home, read by the shared module home island.

A missionary with a record of their own sees their own home: their record and next member care
check-in, the supporters and pledges behind them, how far their pledges reach toward full support, their
goals, their family, the bills to pay, and what of theirs expires or falls due soon. Anyone else sees
every missionary they may read, so a System Manager sees them all and an Organization Admin sees their
organization's. Every list is read with the reader's permissions. The family and member care parts are
in missionsit.mit_missionary.household_care.
"""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, today

from missionsit import module_home as mh
from missionsit.missionary_scope import ask_for_own_missionary, missionary_for
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_missionary import household_care
from missionsit.mit_missionary.ministry_goals import PERIOD_FIELDS, get_counted

MISSIONARY = "Mit Directory Missionaries"
SUPPORTER = "Mit Contacts Supporter"
PLEDGE = "Mit Stewardship Pledge"
DOCUMENT = "Mit Missionary Document"
FIELD_REPORT = "Mit Missionary Field Report"
RESIDENCE = "Mit Missionary Residence"
VEHICLE = "Mit Missionary Vehicle"
GOAL = "Mit Missionary Ministry Goal"
VACCINATION = "Mit Missionary Vaccination"
CHECK_IN = "Mit Missionary Member Care Check-in"
BILL = "Mit Missionary Household Bill"
MARK_SENT_API = "missionsit.mit_missionary.page.missionary.missionary.mark_report_sent"
VERIFY_API = "missionsit.mit_missionary.page.missionary.missionary.verify_missionary"
MARK_PAID_API = "missionsit.mit_missionary.page.missionary.missionary.mark_bill_paid"

SETTINGS = ModuleSettings("Mit Configs Missionary Settings")
# Before any real expiry date, so the warnings also count what has already expired.
EARLIEST = "2000-01-01"
# How many times a month each pledge frequency gives. One-time gifts are not monthly support.
PER_MONTH = {"Monthly": 1, "Quarterly": 1 / 3, "Annual": 1 / 12}
STATUS_ORDER = ["On Field", "Deputation", "Home Assignment", "Prospective", "Retired"]
DETAILS = (
	("organization", "Organization"),
	("sending_church", "Sending Church"),
	("field_country", "Field Country"),
	("home_country", "Home Country"),
	("support_model", "Support Model"),
	("email", "Email"),
	("phone", "Phone"),
)
TRANSLATED = ("field_country", "home_country", "support_model")
# What expires or falls due: the doctype, the date that says when, its title field (None to show the
# kind), its icon and its kind.
EXPIRING = (
	(DOCUMENT, "expiry_date", "document_type", "file-badge", "Document"),
	(RESIDENCE, "lease_end_date", "city", "house", "Lease"),
	(VEHICLE, "next_expiry_date", "vehicle_name", "car", "Vehicle papers"),
	(VACCINATION, "booster_due_date", "vaccine", "syringe", "Booster"),
	(CHECK_IN, "next_check_in_date", None, "heart-pulse", "Member care check-in"),
)
# Only what is still in use can expire on the missionary, and only a booster not given yet is due.
STILL_IN_USE = {
	DOCUMENT: {"is_replaced": 0},
	RESIDENCE: {"is_current": 1},
	VEHICLE: {"status": "In Use"},
	VACCINATION: {"is_booster_done": 0},
	CHECK_IN: {"has_later_check_in": 0},
}
# The titles that are a choice from a list, so they read in the reader's language.
TRANSLATED_TITLES = (DOCUMENT, VACCINATION)
# A bill the home warns about: still paid, and not paid by itself.
BILLS_TO_PAY = {"status": "Active", "is_autopay": 0}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	own = frappe.db.get_value(MISSIONARY, {"user": frappe.session.user}, "name")
	me = frappe.get_doc(MISSIONARY, own) if own else None
	must_start = missionary_for(frappe.session.user) == ""
	scope = {"missionary": own} if own else {}
	year = getdate(today()).year
	this_year = {**scope, "report_date": ["between", [f"{year}-01-01", f"{year}-12-31"]]}

	return mh.home(
		module="missionary",
		title=_("Missionary"),
		icon="user-round",
		sidebar="Missionary",
		lede=_(
			"Where missionaries serve, who sends them, the support behind them, their family and care, their papers, and the bills to pay."
		),
		headline=ask_for_own_missionary() if must_start else _headline(me) if me else _all_headline(),
		headline_reads=MISSIONARY,
		stats=_own_stats(me, this_year) if me else _all_stats(this_year),
		actions=[mh.action(_("Create your record"), MISSIONARY, "user-round", primary=True)]
		if must_start
		else [
			mh.action(_("New field report"), FIELD_REPORT, "file-text", primary=True),
			mh.action(_("New document"), DOCUMENT, "file-badge"),
			mh.action(_("New ministry goal"), GOAL, "target"),
		],
		attention_rows=get_attention(),
		sections=[
			*([_details(me), _support(me)] if me else [_unverified(), _by_status()]),
			_coming_up(scope, show_missionary=not me),
			_drafts(scope, show_missionary=not me),
			_bills(scope, show_missionary=not me),
			household_care.get_family_section(scope, show_missionary=not me),
			_goals(scope, year, show_missionary=not me),
			_trend(scope),
		],
	)


@frappe.whitelist(methods=["POST"])
def mark_report_sent(name: str) -> dict:
	"""Mark a field report sent, as the reader."""
	doc = frappe.get_doc(FIELD_REPORT, name)
	doc.check_permission("write")
	if doc.status != "Sent":
		doc.status = "Sent"
		doc.save()
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def mark_bill_paid(name: str) -> dict:
	"""Record a household bill paid today, as the reader, and move it on to its next due date."""
	doc = frappe.get_doc(BILL, name)
	doc.check_permission("write")
	doc.mark_paid()
	return {"name": doc.name, "next_due_date": str(doc.next_due_date), "status": doc.status}


@frappe.whitelist(methods=["POST"])
def verify_missionary(name: str) -> dict:
	"""Mark a missionary verified. Only a System Manager may change Verified."""
	frappe.only_for("System Manager")
	doc = frappe.get_doc(MISSIONARY, name)
	doc.check_permission("write")
	if not doc.is_verified:
		doc.is_verified = 1
		doc.save()
	return {"name": doc.name, "is_verified": doc.is_verified}


# --- Header ---------------------------------------------------------------------------------


def _headline(me) -> str:
	status = _(me.status) if me.status else None
	if status and me.field_country:
		return _("{0}: {1} in {2}.").format(me.missionary_name, status, _(me.field_country))
	if status:
		return _("{0}: {1}.").format(me.missionary_name, status)
	return me.missionary_name


def _all_headline() -> str:
	total = mh.count(MISSIONARY)
	if not total:
		return _("No missionaries yet. Add them under Missionaries in the Directory.")
	on_field = mh.count(MISSIONARY, {"status": "On Field"})
	if total == 1:
		return _("1 missionary, {0} on the field.").format(on_field)
	return _("{0} missionaries, {1} on the field.").format(total, on_field)


def _own_stats(me, this_year: dict) -> list:
	mine = {"missionary": me.name}
	giving = {**mine, "status": "Giving"}
	return [
		mh.stat(_("Supporters"), mh.count(SUPPORTER, mine), SUPPORTER, mine, hint=_("yours")),
		mh.stat(_("Giving pledges"), mh.count(PLEDGE, giving), PLEDGE, giving, hint=_("giving now")),
		mh.money_stat(
			_("Pledged a month"), _pledged_monthly(me), PLEDGE, giving, hint=_("from giving pledges")
		),
		mh.stat(
			_("Field reports this year"),
			mh.count(FIELD_REPORT, this_year),
			FIELD_REPORT,
			this_year,
			hint=_("since 1 January"),
		),
		_goals_stat(mine),
	]


def _all_stats(this_year: dict) -> list:
	reports = mh.rows(FIELD_REPORT, this_year, ["name", "salvations", *PERIOD_FIELDS])
	on_field = {"status": "On Field"}
	return [
		mh.stat(_("Missionaries"), mh.count(MISSIONARY), MISSIONARY, hint=_("in the directory")),
		mh.stat(
			_("On the field"), mh.count(MISSIONARY, on_field), MISSIONARY, on_field, hint=_("serving now")
		),
		mh.stat(
			_("Field reports this year"), len(reports), FIELD_REPORT, this_year, hint=_("since 1 January")
		),
		mh.stat(
			_("Salvations this year"),
			sum(r.salvations or 0 for r in get_counted(reports)),
			FIELD_REPORT,
			this_year,
			hint=_("from field reports"),
		),
		_goals_stat({}),
	]


def _goals_stat(scope: dict) -> dict:
	"""This year's ministry goals in *scope*, and how many are met."""
	filters = {**scope, "year": mh.today().year}
	goals = mh.rows(GOAL, filters, ["name", "target", "achieved"])
	met = sum(1 for g in goals if g.target and (g.achieved or 0) >= g.target)
	return mh.stat(
		_("Ministry goals"),
		len(goals),
		GOAL,
		filters,
		hint=_("{0} met this year").format(met),
	)


def _pledged_monthly(me) -> list[tuple[float, str | None]]:
	"""What each giving pledge of *me* brings a month, with its currency."""
	pledges = mh.rows(
		PLEDGE, {"missionary": me.name, "status": "Giving"}, ["name", "amount", "frequency", "currency"]
	)
	monthly = [((p.amount or 0) * PER_MONTH.get(p.frequency, 0), p.currency) for p in pledges]
	return [(amount, currency) for amount, currency in monthly if amount]


# --- Waiting on you -------------------------------------------------------------------------


def _own_attention(me) -> list:
	return [
		mh.attention(
			_("Your record is not verified yet"),
			MISSIONARY,
			{"name": me.name, "is_verified": 0},
			"badge-check",
		),
		mh.attention(
			_("Your record has no field country"),
			MISSIONARY,
			{"name": me.name, "field_country": ["is", "not set"]},
			"map-pin",
		),
		mh.attention(
			_("Pledges paused or lapsed"),
			PLEDGE,
			{"missionary": me.name, "status": ["in", ["Paused", "Lapsed"]]},
			"circle-pause",
		),
	]


def _all_attention() -> list:
	return [
		mh.attention(_("Missionaries not verified"), MISSIONARY, {"is_verified": 0}, "badge-check"),
		mh.attention(
			_("Missionaries with no field country"),
			MISSIONARY,
			{"field_country": ["is", "not set"]},
			"map-pin",
		),
	]


def _expiring_by(days: int) -> list:
	"""A date filter for what ends within *days* or already has. A range, not "<=": Frappe reads a
	missing date as the earliest date, so "<=" would count it."""
	return ["between", [EARLIEST, add_days(today(), days)]]


def get_attention() -> list:
	"""The work waiting on the reader in Missionary, for this home and the Overview: a missionary's own
	record, or every missionary's for those who see them all, then the papers that run out."""
	own = frappe.db.get_value(MISSIONARY, {"user": frappe.session.user}, "name")
	rows = _own_attention(frappe.get_doc(MISSIONARY, own)) if own else _all_attention()
	return rows + _papers_attention({"missionary": own} if own else {})


def _papers_attention(scope: dict) -> list:
	days = SETTINGS.expiry_warning_days
	soon = _expiring_by(days)
	return [
		mh.attention(
			_("Documents that expire within {0} days").format(days),
			DOCUMENT,
			{**scope, **STILL_IN_USE[DOCUMENT], "expiry_date": soon},
			"file-badge",
		),
		mh.attention(
			_("Field reports not sent yet"), FIELD_REPORT, {**scope, "status": "Draft"}, "file-text"
		),
		mh.attention(
			_("Leases that end within {0} days").format(days),
			RESIDENCE,
			{**scope, **STILL_IN_USE[RESIDENCE], "lease_end_date": soon},
			"house",
		),
		mh.attention(
			_("Vehicle papers that expire within {0} days").format(days),
			VEHICLE,
			{**scope, **STILL_IN_USE[VEHICLE], "next_expiry_date": soon},
			"car",
		),
		mh.attention(
			_("Boosters due within {0} days").format(days),
			VACCINATION,
			{**scope, **STILL_IN_USE[VACCINATION], "booster_due_date": soon},
			"syringe",
		),
		mh.attention(
			_("Household bills due within {0} days").format(SETTINGS.bill_warning_days),
			BILL,
			{**scope, **BILLS_TO_PAY, "next_due_date": _expiring_by(SETTINGS.bill_warning_days)},
			"receipt",
		),
		*household_care.get_care_attention(scope),
	]


# --- Sections -------------------------------------------------------------------------------


def _details(me) -> dict:
	churches = mh.titles("Mit Directory Church", "church_name", [me.sending_church])
	values = {**me.as_dict(), "sending_church": churches.get(me.sending_church, me.sending_church)}
	return mh.section(
		"list",
		"details",
		_("Your record"),
		rows=[
			mh.row(
				(_(values[field]) if field in TRANSLATED else values[field])
				if values[field]
				else _("Not set"),
				MISSIONARY,
				me.name,
				meta=_(label),
			)
			for field, label in DETAILS
		]
		+ [row for row in [household_care.get_next_check_in_row(me.name)] if row],
		more=mh.more(_("Open your record"), MISSIONARY, {"name": me.name}),
	)


def _support(me) -> dict:
	"""The monthly pledges in the currency of the target, against the target."""
	currency = me.currency or frappe.db.get_default("currency")
	pledged, left_out = mh.sum_in_currency(_pledged_monthly(me), currency)
	return mh.section(
		"progress",
		"support",
		_("Toward full support"),
		area="side",
		money=True,
		rows=[
			{
				"title": _(me.support_model) if me.support_model else _("Support"),
				"doctype": MISSIONARY,
				"name": me.name,
				"meta": mh.join(_("a month"), mh.left_out_text(left_out)),
				"value": round(pledged, 2),
				"target": me.full_support_target or 0,
				"currency": currency,
			}
		]
		if me.full_support_target
		else [],
		empty=_("No full support target yet. Set it on your record to follow your progress here."),
		card=True,
	)


def _by_status() -> dict:
	return mh.section(
		"bars",
		"status",
		_("Missionaries by status"),
		area="side",
		reads=MISSIONARY,
		rows=mh.bar_rows(MISSIONARY, "status", order=STATUS_ORDER),
		empty=_("No missionaries yet."),
	)


def _unverified() -> dict | None:
	"""Missionaries not verified yet. A System Manager can verify each one here."""
	found = mh.rows(
		MISSIONARY,
		{"is_verified": 0},
		["name", "missionary_name", "status", "organization"],
		order_by="creation asc",
		limit=8,
	)
	if not found:
		return None
	can_verify = "System Manager" in frappe.get_roles()
	return mh.section(
		"list",
		"unverified",
		_("Waiting to be verified"),
		note=_("Verify a missionary once their agency or sending church confirms them."),
		rows=[
			mh.row(
				r.missionary_name,
				MISSIONARY,
				r.name,
				meta=mh.join(_(r.status) if r.status else None, r.organization),
				action=mh.row_action(_("Verify"), VERIFY_API, {"name": r.name}, _("Verified"), "badge-check")
				if can_verify
				else None,
			)
			for r in found
		],
		more=mh.more(_("All missionaries not verified"), MISSIONARY, {"is_verified": 0}),
	)


def _coming_up(scope: dict, show_missionary: bool) -> dict:
	"""Documents, leases, vehicle papers, boosters and member care check-ins that end or fall due within the
	warning days or already have, soonest first."""
	soon = _expiring_by(SETTINGS.expiry_warning_days)
	found = []
	for doctype, field, title_field, icon, kind in EXPIRING:
		filters = {**scope, **STILL_IN_USE.get(doctype, {}), field: soon}
		fields = ["name", field, "missionary", *([title_field] if title_field else [])]
		for r in mh.rows(doctype, filters, fields):
			if not title_field:
				title = _(kind)
			else:
				title = _(r[title_field]) if doctype in TRANSLATED_TITLES else r[title_field]
			found.append((getdate(r[field]), doctype, r, title, icon, kind))
	found.sort(key=lambda f: (f[0], f[1]))
	names = mh.titles(MISSIONARY, "missionary_name", [f[2].missionary for f in found])
	return mh.section(
		"days",
		"coming_up",
		_("Coming up"),
		reads=tuple(kind[0] for kind in EXPIRING),
		note=_(
			"Papers, leases, boosters and check-ins due in the next {0} days, and any already past."
		).format(SETTINGS.expiry_warning_days),
		rows=[
			{
				"date": mh.iso(date),
				"title": title,
				"meta": names.get(r.missionary)
				if show_missionary
				else (None if title == _(kind) else _(kind)),
				"icon": icon,
				"doctype": doctype,
				"name": r.name,
			}
			for date, doctype, r, title, icon, kind in found[:12]
		],
		empty=_("Nothing ends in the next {0} days.").format(SETTINGS.expiry_warning_days),
	)


def _drafts(scope: dict, show_missionary: bool) -> dict:
	"""Field reports not sent yet, each with a button to mark it sent."""
	found = mh.rows(
		FIELD_REPORT,
		{**scope, "status": "Draft"},
		["name", "title", "report_date", "period", "missionary", "sent_to"],
		order_by="report_date asc",
		limit=8,
	)
	names = mh.titles(MISSIONARY, "missionary_name", [r.missionary for r in found])
	can_send = frappe.has_permission(FIELD_REPORT, "write")
	return mh.section(
		"list",
		"drafts",
		_("Field reports to send"),
		area="side",
		rows=[
			mh.row(
				r.title,
				FIELD_REPORT,
				r.name,
				meta=mh.join(
					names.get(r.missionary) if show_missionary else None,
					_(r.period) if r.period else None,
					r.sent_to,
				),
				action=mh.row_action(_("Mark sent"), MARK_SENT_API, {"name": r.name}, _("Sent"), "send")
				if can_send
				else None,
			)
			for r in found
		],
		empty=_("Every field report has been sent."),
		more=mh.more(_("All field reports"), FIELD_REPORT, scope),
	)


def _bills(scope: dict, show_missionary: bool) -> dict:
	"""Household bills due within the bill warning days or already past, each with a button to mark it paid."""
	days = SETTINGS.bill_warning_days
	found = mh.rows(
		BILL,
		{**scope, **BILLS_TO_PAY, "next_due_date": _expiring_by(days)},
		["name", "bill_name", "next_due_date", "amount", "currency", "missionary"],
		order_by="next_due_date asc",
		limit=8,
	)
	names = mh.titles(MISSIONARY, "missionary_name", [r.missionary for r in found])
	can_pay = frappe.has_permission(BILL, "write")
	return mh.section(
		"list",
		"bills",
		_("Bills to pay"),
		area="side",
		rows=[
			mh.row(
				r.bill_name,
				BILL,
				r.name,
				meta=mh.join(
					names.get(r.missionary) if show_missionary else None,
					_("due {0}").format(frappe.format(r.next_due_date, {"fieldtype": "Date"})),
					frappe.utils.fmt_money(r.amount, currency=r.currency) if r.amount else None,
				),
				action=mh.row_action(_("Mark paid"), MARK_PAID_API, {"name": r.name}, _("Paid"), "check")
				if can_pay
				else None,
			)
			for r in found
		],
		empty=_("No household bills due in the next {0} days.").format(days),
		more=mh.more(_("All household bills"), BILL, {**scope, "status": "Active"}),
	)


def _goals(scope: dict, year: int, show_missionary: bool) -> dict:
	goals = mh.rows(
		GOAL,
		{**scope, "year": year},
		["name", "goal_name", "measure", "target", "achieved", "missionary"],
		order_by="goal_name asc",
	)
	names = mh.titles(MISSIONARY, "missionary_name", [g.missionary for g in goals])
	return mh.section(
		"progress",
		"goals",
		_("Ministry goals for {0}").format(year),
		area="side",
		rows=[
			{
				"title": goal.goal_name,
				"doctype": GOAL,
				"name": goal.name,
				"meta": mh.join(names.get(goal.missionary) if show_missionary else None, _(goal.measure)),
				"value": goal.achieved or 0,
				"target": goal.target or 0,
			}
			for goal in goals
		],
		empty=_("No ministry goals for this year yet. Add one, and the field reports count toward it."),
		more=mh.more(_("See all goals"), GOAL, scope),
	)


def _trend(scope: dict) -> dict:
	months = mh.month_keys()
	# From 1 January of the first month's year, because a shorter report there replaces an annual one.
	reports = mh.rows(
		FIELD_REPORT,
		{**scope, "report_date": [">=", months[0].replace(month=1)]},
		["name", "salvations", *PERIOD_FIELDS],
	)
	return mh.section(
		"chart",
		"trend",
		_("Salvations reported each month"),
		area="full",
		reads=FIELD_REPORT,
		labels=mh.month_labels(months),
		values=mh.by_month(get_counted(reports), "report_date", months, lambda r: r.salvations or 0),
		type="bar",
		total_label=_("salvations in field reports over the last 12 months"),
		empty=_("No field reports in the last 12 months."),
	)
