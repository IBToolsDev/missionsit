# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Overview desk page, read by its frappe-ui island.

Sections, in order: support level, work waiting on the reader (grouped by module on the page), the support
ledger (number cards and web app counts), the prayer wall, what is coming up in the next fortnight, trends,
module links.
"""

import frappe
from frappe.desk.doctype.number_card.number_card import get_result as get_card_result
from frappe.utils import flt

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_prayer_wall.doctype.mit_prayer_meeting.mit_prayer_meeting import get_next_meeting
from missionsit.module_home import in_currency, left_out_text, link_titles

INTRO_VERSE = '"And whatsoever ye do, do it heartily, as to the Lord, and not unto men" (Colossians 3:23)'

CARDS = [
	"Supporters",
	"Donations",
	"Active Trips",
	"Open Tasks",
	"Pending Applications",
	"Active Recurring Donations",
	"Pledges Committed",
	"Prayer Letters Sent",
	"Churches in Rolodex",
	"Missionary",
]


COMING_UP_DAYS = 14
CARD_LEAD_DAYS = 3
FOLLOW_UP_AFTER_DAYS = 2
LATER_DAYS = 180
# The window that the Prayer Wall home uses too.
PRAYER_WALL = ModuleSettings("Mit Configs Prayer Wall Settings")
# Each module home's get_attention, in dock order. The Overview lists them all, so a row added to a home
# shows here and in the Overview menu without a second copy.
ATTENTION_SOURCES = (
	("Missionary", "missionsit.mit_missionary.page.missionary.missionary"),
	("Contacts", "missionsit.mit_contacts.page.contacts.contacts"),
	("Directory", "missionsit.mit_directory.page.directory.directory"),
	("Prayer Wall", "missionsit.mit_prayer_wall.page.prayer_wall.prayer_wall"),
	("Correspondence", "missionsit.mit_correspondence.page.correspondence.correspondence"),
	("Trips", "missionsit.mit_trips.page.trips.trips"),
	("Deputation", "missionsit.mit_deputation.page.deputation.deputation"),
	("Furlough", "missionsit.mit_furlough.page.furlough.furlough"),
	("Tentmaker", "missionsit.mit_tentmaker.page.tentmaker.tentmaker"),
	("Marketplace", "missionsit.mit_marketplace.page.marketplace.marketplace"),
	("Outreach", "missionsit.mit_outreach.page.outreach.outreach"),
	("Stewardship", "missionsit.mit_stewardship.page.stewardship.stewardship"),
	("Web App", "missionsit.mit_web_app.page.web_app.web_app"),
	("Configs", "missionsit.mit_configs.page.configs.configs"),
)
# The homes mark what cannot wait with this icon; the Overview puts those rows first.
URGENT_ICON = "siren"

# How many of each frequency fall in a month, for turning commitments into a monthly figure.
# A one-time pledge is not ongoing support, so it does not count.
PER_MONTH = {"Monthly": 1, "Quarterly": 1 / 3, "Annual": 1 / 12}


def get_own_attention(user: str) -> list[dict]:
	"""The reader's own assignments and ministry tasks, which no module home lists."""
	today = frappe.utils.today()
	return [
		mh.attention(
			frappe._("My assignments"), "ToDo", {"allocated_to": user, "status": "Open"}, "list-todo"
		),
		mh.attention(
			frappe._("Overdue tasks"),
			"Mit Correspondence Ministry Task",
			{"status": "Open", "due_date": mh.before(today)},
			"alarm-clock",
		),
		mh.attention(
			frappe._("Tasks due this week"),
			"Mit Correspondence Ministry Task",
			{"status": "Open", "due_date": ["between", [today, frappe.utils.add_days(today, 6)]]},
			"clipboard-list",
		),
	]


@frappe.whitelist(methods=["GET"])
def get_dashboard() -> dict:
	"""The Overview dashboard, every section at once. Reads only, and counts only what the reader
	is allowed to see."""
	coming_up = get_coming_up()
	return {
		"verse": INTRO_VERSE,
		"support": get_support(),
		"coming_up": coming_up,
		# Only looked for when the fortnight is empty, so the page still says what is next.
		"coming_later": [] if coming_up else get_coming_up(days=LATER_DAYS, limit=3),
		"prayers": get_prayers(),
		"shortcuts": get_shortcuts(),
		"attention": get_attention(),
		"cards": [card_payload(name) for name in CARDS if frappe.db.exists("Number Card", name)],
		"trends": TRENDS_MENU,
		"web_app": get_web_app(),
	}


PRAYERS_SHOWN = 3


def get_prayers() -> dict:
	"""Active prayer requests, newest first, and those answered in the last ninety days, most
	recent first. Each carries how long it has been, or was, in prayer."""
	today = frappe.utils.getdate()
	fields = [
		"name",
		"request_title",
		"missionary",
		"category",
		"request_text",
		"date_requested",
		"date_answered",
		"creation",
	]
	active = _list(
		"Mit Prayer Request", {"status": "Active"}, fields, order_by="date_requested desc, creation desc"
	)
	answered = _list(
		"Mit Prayer Request",
		{
			"status": "Answered",
			"date_answered": [">=", frappe.utils.add_days(today, -PRAYER_WALL.answered_days)],
		},
		fields,
		order_by="date_answered desc, creation desc",
	)
	names = _titles(
		"Mit Directory Missionaries", "missionary_name", [r.missionary for r in active + answered]
	)

	def card(row) -> dict:
		asked = frappe.utils.getdate(row.date_requested or row.creation)
		until = frappe.utils.getdate(row.date_answered) if row.date_answered else today
		return {
			"name": row.name,
			"title": row.request_title or row.name,
			"missionary": names.get(row.missionary, row.missionary),
			"category": row.category,
			"text": mh.excerpt(row.request_text, 180),
			"days": max((until - asked).days, 0),
			"date_answered": str(row.date_answered) if row.date_answered else None,
		}

	return {
		"active": [card(r) for r in active[:PRAYERS_SHOWN]],
		"active_count": len(active),
		"answered": [card(r) for r in answered[:PRAYERS_SHOWN]],
		"answered_count": len(answered),
	}


@frappe.whitelist(methods=["POST"])
def mark_prayer_answered(name: str) -> dict:
	"""Mark a prayer request answered today, as the reader."""
	doc = frappe.get_doc("Mit Prayer Request", name)
	doc.check_permission("write")
	if doc.status != "Answered":
		doc.status = "Answered"
		doc.date_answered = frappe.utils.today()
		doc.save()
	return {"name": doc.name, "date_answered": str(doc.date_answered)}


def get_shortcuts() -> list[dict]:
	"""One shortcut per visible dock entry (other than Overview itself), so the home
	reaches every module in one click."""
	if not frappe.db.exists("Dock", "missionsit"):
		return []
	dock = frappe.get_doc("Dock", "missionsit")
	tiles = []
	for item in dock.items:
		if item.link_type != "Sidebar" or item.hidden:
			continue
		if item.link_to == "Overview":
			continue
		tiles.append(
			{
				"title": item.title,
				"sidebar": item.link_to,
				"icon": item.icon or "square",
			}
		)
	return tiles


@frappe.whitelist(methods=["GET"])
def get_attention() -> list[dict]:
	"""Everything waiting on the reader: their own tasks, then every module home's rows, urgent ones first.

	Each row has its count, the filters that open it as a list, its module, and that module's sidebar and
	page. A row two homes share, such as trip applications on the Trips and Web App homes, is listed once.
	Only the reader's own records count, as on each home. Rows with nothing waiting are kept, so the page
	can say what is clear.
	"""
	rows = [
		dict(row, module=frappe._("Overview"), sidebar="Overview", page="overview")
		for row in get_own_attention(frappe.session.user)
		if row
	]
	for module, path in ATTENTION_SOURCES:
		try:
			found = frappe.get_attr(f"{path}.get_attention")()
		except Exception:
			frappe.log_error(title=f"Overview attention {module}")
			continue
		page = frappe.scrub(module).replace("_", "-")
		rows += [dict(row, module=frappe._(module), sidebar=module, page=page) for row in found if row]
	seen, unique = set(), []
	for row in rows:
		key = (row["doctype"], frappe.as_json(row.get("filters") or {}))
		if key not in seen:
			seen.add(key)
			unique.append(row)
	return sorted(unique, key=lambda row: row.get("icon") != URGENT_ICON)


def get_support() -> dict | None:
	"""Monthly support committed against the target, for the missionaries the reader can see.

	A Missionary user sees their own record. An Organization Admin sees the organization's
	missionaries, added together. Committed support is pledges that are giving plus active
	recurring gifts, each turned into a monthly amount. Promised pledges are shown apart, since
	they are not coming in yet.

	A pledge and a recurring gift for the same commitment would both count. They are separate
	records with no link between them, so there is nothing to match them on.
	"""
	missionaries = frappe.get_list(
		"Mit Directory Missionaries",
		fields=["name", "missionary_name", "full_support_target", "currency"],
		limit_page_length=0,
	)
	targeted = [m for m in missionaries if m.full_support_target]
	if not targeted:
		return None

	# Amounts in different currencies cannot be added, so this counts the one that most targets are in.
	targeted, currency, skipped = in_currency(targeted)

	names = [m.name for m in targeted]
	left_out = [skipped]

	def monthly(doctype: str, status: str) -> float:
		rows = frappe.get_list(
			doctype,
			filters={"missionary": ["in", names], "status": status},
			fields=["amount", "frequency", "currency"],
			limit_page_length=0,
		)
		rows, _currency, count = in_currency([r for r in rows if PER_MONTH.get(r.frequency)], currency)
		left_out.append(count)
		return sum((r.amount or 0) * PER_MONTH.get(r.frequency, 0) for r in rows)

	committed = monthly("Mit Stewardship Pledge", "Giving") + monthly(
		"Mit Stewardship Recurring Donation", "Active"
	)
	promised = monthly("Mit Stewardship Pledge", "Promised")
	target = sum(m.full_support_target for m in targeted)

	return {
		"who": targeted[0].missionary_name if len(targeted) == 1 else None,
		"missionaries": len(targeted),
		"target": target,
		"committed": committed,
		"promised": promised,
		"percent": round(committed / target * 100) if target else 0,
		"currency": currency,
		"note": left_out_text(sum(left_out)),
	}


CALENDAR_RANGES = (14, 30, 90)

# What each kind of date is grouped under in the filter, and the action a person can take on it.
CALENDAR_GROUPS = {
	"Church visit": "visits",
	"Conference starts": "conferences",
	"Trip starts": "trips",
	"Trip meeting": "meetings",
	"Prayer meeting": "meetings",
	"Outreach follow-up": "follow_ups",
	"Furlough starts": "furlough",
	"Email goes out": "emails",
	"Birthday": "occasions",
	"Anniversary": "occasions",
}


@frappe.whitelist(methods=["GET"])
def get_calendar(days: int = COMING_UP_DAYS) -> list[dict]:
	"""Coming up over one of the ranges the page offers."""
	days = int(days)
	if days not in CALENDAR_RANGES:
		frappe.throw(frappe._("Coming up covers {0} days.").format(", ".join(map(str, CALENDAR_RANGES))))
	return get_coming_up(days=days, limit=60)


def get_coming_up(days: int = COMING_UP_DAYS, limit: int = 12) -> list[dict]:
	"""Dated things in the next *days* days: church visits, missions conferences, trips and their meetings,
	prayer meetings, outreach follow-ups, furlough, scheduled emails, and supporters' birthdays and
	anniversaries. Soonest first, at most *limit*. A meeting that repeats shows its next time only.

	Birthdays, anniversaries and church visits carry an action: plan a card, or plan the follow-up
	after the visit. `planned` says whether that task already exists.
	"""
	today = frappe.utils.getdate()
	until = frappe.utils.add_days(today, days - 1)
	window = ["between", [today, until]]
	items = []

	def add(date, kind, title, doctype, name, icon, action=None, planned=False):
		items.append(
			{
				# Scheduled emails carry a time; the calendar groups by day.
				"date": str(frappe.utils.getdate(date)),
				"kind": kind,
				"group": CALENDAR_GROUPS[kind],
				"title": title,
				"doctype": doctype,
				"name": name,
				"icon": icon,
				"action": action,
				"planned": planned,
			}
		)

	visits = _list(
		"Mit Deputation Church Visit",
		{"status": "Planned", "visit_date": window},
		["name", "visit_date", "church", "follow_up_task"],
	)
	churches = _titles("Mit Directory Church", "church_name", [v.church for v in visits])
	for v in visits:
		add(
			v.visit_date,
			"Church visit",
			churches.get(v.church, v.church),
			v.doctype,
			v.name,
			"church",
			action="follow_up",
			planned=bool(v.follow_up_task),
		)

	for t in _list(
		"Mit Trips",
		{"status": ["not in", ["Cancelled", "Completed"]], "start_date": window},
		["name", "start_date", "trip_name"],
	):
		add(t.start_date, "Trip starts", t.trip_name, t.doctype, t.name, "plane")

	for c in _list(
		"Mit Deputation Missions Conference",
		{"status": ["in", ["Considering", "Applied", "Invited", "Confirmed"]], "start_date": window},
		["name", "start_date", "conference_name"],
	):
		add(c.start_date, "Conference starts", c.conference_name, c.doctype, c.name, "megaphone")

	for m in _list(
		"Mit Trips Meeting", {"status": "Planned", "starts_on": window}, ["name", "starts_on", "title"]
	):
		add(m.starts_on, "Trip meeting", m.title, m.doctype, m.name, "users")

	for m in _list(
		"Mit Prayer Meeting", {"status": "Planned"}, ["name", "starts_on", "repeats", "meeting_title"]
	):
		meets = get_next_meeting(m.starts_on, m.repeats, after=today)
		if meets and frappe.utils.getdate(meets) <= until:
			add(meets, "Prayer meeting", m.meeting_title, m.doctype, m.name, "hand-heart")

	for d in _list(
		"Mit Outreach Decision",
		{"status": ["in", ["Not Yet", "Following Up"]], "next_follow_up_on": window},
		["name", "next_follow_up_on", "person_name"],
	):
		add(d.next_follow_up_on, "Outreach follow-up", d.person_name, d.doctype, d.name, "phone-call")

	furloughs = _list(
		"Mit Furlough", {"status": "Planned", "start_date": window}, ["name", "start_date", "missionary"]
	)
	names = _titles("Mit Directory Missionaries", "missionary_name", [f.missionary for f in furloughs])
	for f in furloughs:
		add(
			f.start_date, "Furlough starts", names.get(f.missionary, f.missionary), f.doctype, f.name, "house"
		)

	for c in _list(
		"Mit Correspondence Email Campaign",
		{"status": "Scheduled", "scheduled_date": window},
		["name", "scheduled_date", "title"],
	):
		add(c.scheduled_date, "Email goes out", c.title, c.doctype, c.name, "send")

	occasions = []
	for s in _list(
		"Mit Contacts Supporter",
		{"status": "Active"},
		["name", "full_name", "birthday", "anniversary"],
		or_filters={"birthday": ["is", "set"], "anniversary": ["is", "set"]},
	):
		for field, kind, icon in (("birthday", "Birthday", "cake"), ("anniversary", "Anniversary", "heart")):
			date = _next_occurrence(s.get(field), today)
			if date and date <= until:
				occasions.append((date, kind, s, icon))
	planned = _planned_cards([s.name for _, _, s, _ in occasions], today, until)
	for date, kind, s, icon in occasions:
		add(
			date,
			kind,
			s.full_name or s.name,
			s.doctype,
			s.name,
			icon,
			action="card",
			planned=(s.name, kind) in planned,
		)

	items.sort(key=lambda i: (i["date"], i["kind"], i["title"]))
	return items[:limit]


def _card_title(kind: str, name: str) -> str:
	return (
		frappe._("Send {0} a birthday card").format(name)
		if kind == "Birthday"
		else frappe._("Send {0} an anniversary card").format(name)
	)


def _planned_cards(supporters: list[str], today, until) -> set[tuple[str, str]]:
	"""(supporter, kind) pairs that already have an open card task due before the occasion."""
	if not supporters:
		return set()
	tasks = _list(
		"Mit Correspondence Ministry Task",
		{
			"supporter": ["in", supporters],
			"status": "Open",
			"due_date": ["between", [frappe.utils.add_days(today, -CARD_LEAD_DAYS), until]],
		},
		["supporter", "tag", "title"],
	)
	planned = set()
	for task in tasks:
		if task.tag == "Birthday":
			planned.add((task.supporter, "Birthday"))
		elif "anniversary" in (task.title or "").lower():
			planned.add((task.supporter, "Anniversary"))
	return planned


@frappe.whitelist(methods=["POST"])
def plan_action(doctype: str, name: str, kind: str, date: str) -> dict:
	"""Create the task behind a Coming up action and say what was made.

	A card for a birthday or anniversary is a Letter task, due a few days before so it arrives
	in time. A church visit's follow-up is a Call task due two days after the visit, linked back
	to the visit. Both are inserted as the reader, so their own permissions apply.
	"""
	date = frappe.utils.getdate(date)
	today = frappe.utils.getdate()

	if doctype == "Mit Contacts Supporter" and kind in ("Birthday", "Anniversary"):
		supporter = frappe.get_doc(doctype, name)
		supporter.check_permission("read")
		task = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": _card_title(kind, supporter.full_name or supporter.name),
				"task_type": "Letter",
				"tag": "Birthday" if kind == "Birthday" else "Other",
				"supporter": supporter.name,
				"missionary": supporter.missionary,
				"due_date": max(today, frappe.utils.add_days(date, -CARD_LEAD_DAYS)),
				"status": "Open",
				"priority": "Medium",
			}
		).insert()
		return {"task": task.name, "label": frappe._("Card planned")}

	if doctype == "Mit Deputation Church Visit" and kind == "Church visit":
		visit = frappe.get_doc(doctype, name)
		visit.check_permission("write")
		if visit.follow_up_task:
			return {"task": visit.follow_up_task, "label": frappe._("Follow-up planned")}
		church = frappe.db.get_value("Mit Directory Church", visit.church, "church_name") or visit.church
		task = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": frappe._("Follow up after visiting {0}").format(church),
				"task_type": "Call",
				"tag": "Follow-up",
				"missionary": visit.missionary,
				"due_date": frappe.utils.add_days(visit.visit_date, FOLLOW_UP_AFTER_DAYS),
				"status": "Open",
				"priority": "Medium",
			}
		).insert()
		visit.db_set("follow_up_task", task.name)
		return {"task": task.name, "label": frappe._("Follow-up planned")}

	frappe.throw(frappe._("There is nothing to plan for this item."))


def get_web_app() -> dict:
	"""Rough state of the public front: donation pages, campaigns and missionary profiles."""
	return {
		"donation_pages": _safe_count("Mit Stewardship Donation Page"),
		"campaigns": _safe_count("Mit Web App Campaign"),
		"missionary_profiles": _safe_count("Mit Web App Missionary Profile Page"),
	}


def card_payload(name: str) -> dict:
	"""*name*'s label, value and document type, and the filters that open the records it counted, for a card
	in the island. A sum of money counts the currency that most of the records are in, and its note says how
	many it leaves out."""
	doc = frappe.get_doc("Number Card", name)
	filters = {
		field: value if operator == "=" else [operator, value]
		for _doctype, field, operator, value, *_ in frappe.parse_json(doc.filters_json or "[]")
	}
	currency, note = None, ""
	if doc.function == "Sum" and frappe.get_meta(doc.document_type).has_field("currency"):
		amount = doc.aggregate_function_based_on
		found, currency, left_out = in_currency(mh.rows(doc.document_type, filters, [amount, "currency"]))
		value, note = flt(sum(flt(row.get(amount)) for row in found), 2), left_out_text(left_out)
	else:
		value = get_card_result(doc, doc.filters_json or [])
	return {
		"name": doc.name,
		"label": doc.label or doc.name,
		"value": value,
		"function": doc.function,
		"document_type": doc.document_type,
		"filters": filters,
		"currency": currency,
		"note": note,
	}


# The trends the page can draw: subject, then the ways to slice it. The first view of the first
# subject is what the page opens on. The page translates each label and total as it draws them.
TRENDS_MENU = [
	{
		"key": "donations",
		"label": frappe.N_("Donations"),
		"views": [
			{
				"key": "month",
				"label": frappe.N_("Given each month"),
				"total": frappe.N_("given in the last 12 months"),
			},
			{
				"key": "fund",
				"label": frappe.N_("Given by fund"),
				"total": frappe.N_("given in the last 12 months"),
			},
			{
				"key": "method",
				"label": frappe.N_("Given by payment method"),
				"total": frappe.N_("given in the last 12 months"),
			},
			{
				"key": "givers",
				"label": frappe.N_("Givers each month"),
				"total": frappe.N_("people gave in the last 12 months"),
			},
		],
	},
	{
		"key": "pledges",
		"label": frappe.N_("Pledges"),
		"views": [
			{
				"key": "monthly",
				"label": frappe.N_("Monthly value by status"),
				"total": frappe.N_("a month across all pledges"),
			},
			{"key": "status", "label": frappe.N_("Pledges by status"), "total": frappe.N_("pledges")},
			{"key": "frequency", "label": frappe.N_("Pledges by frequency"), "total": frappe.N_("pledges")},
		],
	},
	{
		"key": "trips",
		"label": frappe.N_("Trips"),
		"views": [
			{"key": "status", "label": frappe.N_("Trips by status"), "total": frappe.N_("trips")},
			{
				"key": "month",
				"label": frappe.N_("Trips starting each month"),
				"total": frappe.N_("trips starting in these 12 months"),
			},
			{
				"key": "applications",
				"label": frappe.N_("Applications by status"),
				"total": frappe.N_("trip applications"),
			},
		],
	},
	{
		"key": "outreach",
		"label": frappe.N_("Outreach"),
		"views": [
			{
				"key": "decisions",
				"label": frappe.N_("Decisions each month"),
				"total": frappe.N_("decisions in the last 12 months"),
			},
			{
				"key": "types",
				"label": frappe.N_("Decisions by type"),
				"total": frappe.N_("decisions in the last 12 months"),
			},
			{
				"key": "baptisms",
				"label": frappe.N_("Baptisms each month"),
				"total": frappe.N_("baptisms in the last 12 months"),
			},
		],
	},
]

TREND_MONTHS = 12


@frappe.whitelist(methods=["GET"])
def get_trend(subject: str, view: str) -> dict:
	"""One trend for the chart panel: labels, one series of values, how to draw it, and whether
	the values are money. Counts only what the reader is allowed to see."""
	builders = {
		("donations", "month"): _donations_by_month,
		("donations", "fund"): lambda: _group(
			"Mit Stewardship Donation", "fund", "amount", money=True, filters=_last_year("donation_date")
		),
		("donations", "method"): lambda: _group(
			"Mit Stewardship Donation",
			"payment_method",
			"amount",
			money=True,
			filters=_last_year("donation_date"),
		),
		("donations", "givers"): _givers_by_month,
		("pledges", "monthly"): _pledges_monthly_by_status,
		("pledges", "status"): lambda: _group("Mit Stewardship Pledge", "status"),
		("pledges", "frequency"): lambda: _group("Mit Stewardship Pledge", "frequency"),
		("trips", "status"): lambda: _group("Mit Trips", "status"),
		("trips", "month"): _trips_by_month,
		("trips", "applications"): lambda: _group("Mit Trips Application", "status"),
		("outreach", "decisions"): lambda: _count_by_month("Mit Outreach Decision", "decision_date"),
		("outreach", "types"): lambda: _group(
			"Mit Outreach Decision", "decision_type", filters=_last_year("decision_date")
		),
		("outreach", "baptisms"): lambda: _count_by_month("Mit Outreach Baptism", "baptism_date"),
	}
	build = builders.get((subject, view))
	if not build:
		frappe.throw(frappe._("There is no {0} trend called {1}.").format(subject, view))
	return build()


def _trend(labels, values, kind="bar", money=False, currency=None, total=None, left_out=0) -> dict:
	return {
		"labels": labels,
		"values": values,
		"type": kind,
		"money": money,
		"currency": currency,
		"total": sum(values) if total is None else total,
		"note": left_out_text(left_out),
	}


def _group(
	doctype: str, field: str, amount: str | None = None, money: bool = False, filters: dict | None = None
) -> dict:
	"""Count (or sum *amount*) of *doctype* grouped by *field*, largest first."""
	fields = ["name", field] + ([amount] if amount else []) + (["currency"] if money else [])
	totals = {}
	rows, currency, left_out = _list(doctype, filters or {}, fields), None, 0
	if money:
		rows, currency, left_out = in_currency(rows)
	for row in rows:
		key = row.get(field) or frappe._("Not set")
		totals[key] = totals.get(key, 0) + ((row.get(amount) or 0) if amount else 1)
	ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
	labels = link_titles(doctype, field, totals)
	return _trend(
		[labels.get(k, k) for k, _ in ordered],
		[round(v, 2) for _, v in ordered],
		money=money,
		currency=currency,
		left_out=left_out,
	)


def _month_keys(start, months: int) -> list:
	"""The first day of each of *months* months from *start*."""
	keys = []
	date = start.replace(day=1)
	for _ in range(months):
		keys.append(date)
		date = frappe.utils.add_months(date, 1)
	return keys


def _month_labels(months: list) -> list[str]:
	"""Short month names, with the year on the first month and on each January."""
	return [m.strftime("%b %Y") if i == 0 or m.month == 1 else m.strftime("%b") for i, m in enumerate(months)]


def _last_year(field: str) -> dict:
	return {field: [">=", _last_months()[0]]}


def _last_months() -> list:
	today = frappe.utils.getdate()
	return _month_keys(frappe.utils.add_months(today, -(TREND_MONTHS - 1)), TREND_MONTHS)


def _by_month(rows, date_field: str, months: list, value=lambda row: 1) -> list:
	index = {(m.year, m.month): i for i, m in enumerate(months)}
	values = [0] * len(months)
	for row in rows:
		date = row.get(date_field)
		if not date:
			continue
		date = frappe.utils.getdate(date)
		i = index.get((date.year, date.month))
		if i is not None:
			values[i] += value(row)
	return values


def _donations_by_month() -> dict:
	months = _last_months()
	rows, currency, left_out = in_currency(
		_list(
			"Mit Stewardship Donation",
			{"donation_date": [">=", months[0]]},
			["name", "donation_date", "amount", "currency"],
		)
	)
	values = [round(v, 2) for v in _by_month(rows, "donation_date", months, lambda r: r.amount or 0)]
	return _trend(
		_month_labels(months),
		values,
		kind="line",
		money=True,
		currency=currency,
		left_out=left_out,
	)


def _givers_by_month() -> dict:
	"""Distinct supporters who gave in each of the last twelve months."""
	months = _last_months()
	rows = _list(
		"Mit Stewardship Donation",
		{"donation_date": [">=", months[0]]},
		["name", "donation_date", "supporter"],
	)
	seen = [set() for _ in months]
	index = {(m.year, m.month): i for i, m in enumerate(months)}
	for row in rows:
		date = frappe.utils.getdate(row.donation_date) if row.donation_date else None
		i = index.get((date.year, date.month)) if date else None
		if i is not None and row.supporter:
			seen[i].add(row.supporter)
	givers = {s for month in seen for s in month}
	return _trend(_month_labels(months), [len(s) for s in seen], total=len(givers))


def _pledges_monthly_by_status() -> dict:
	"""What each pledge status is worth a month, so promised and paused support can be weighed
	against what is giving."""
	totals = {}
	pledges = _list("Mit Stewardship Pledge", {}, ["name", "status", "amount", "frequency", "currency"])
	rows, currency, left_out = in_currency([row for row in pledges if PER_MONTH.get(row.frequency)])
	for row in rows:
		monthly = (row.amount or 0) * PER_MONTH.get(row.frequency, 0)
		if not monthly:
			continue
		totals[row.status] = totals.get(row.status, 0) + monthly
	order = ["Giving", "Promised", "Paused", "Lapsed", "Ended"]
	labels = [s for s in order if s in totals] + [s for s in totals if s not in order]
	return _trend(
		labels,
		[round(totals[s], 2) for s in labels],
		money=True,
		currency=currency,
		left_out=left_out,
	)


def _trips_by_month() -> dict:
	"""Trips starting in each month, from six months back to five ahead."""
	today = frappe.utils.getdate()
	months = _month_keys(frappe.utils.add_months(today, -6), TREND_MONTHS)
	rows = _list(
		"Mit Trips",
		{
			"start_date": ["between", [months[0], frappe.utils.add_months(months[-1], 1)]],
			"status": ["!=", "Cancelled"],
		},
		["name", "start_date"],
	)
	return _trend(_month_labels(months), _by_month(rows, "start_date", months))


def _count_by_month(doctype: str, date_field: str) -> dict:
	"""How many *doctype* records fall in each of the last twelve months, by *date_field*."""
	months = _last_months()
	rows = _list(doctype, _last_year(date_field), ["name", date_field])
	return _trend(_month_labels(months), _by_month(rows, date_field, months))


def _count(doctype: str, filters: dict, title: str) -> int:
	"""How many *doctype* records match *filters* that the reader may see."""
	try:
		return len(frappe.get_list(doctype, filters=filters, pluck="name", limit_page_length=0))
	except Exception:
		frappe.log_error(title=title)
		return 0


def _list(
	doctype: str,
	filters: dict,
	fields: list[str],
	or_filters: dict | None = None,
	order_by: str | None = None,
) -> list:
	"""The matching records the reader may see, each tagged with its doctype. Empty when the
	doctype is missing or the read fails, so one broken source does not blank the page."""
	if not frappe.db.exists("DocType", doctype):
		return []
	try:
		extra = {"order_by": order_by} if order_by else {}
		rows = frappe.get_list(
			doctype, filters=filters, or_filters=or_filters, fields=fields, limit_page_length=0, **extra
		)
	except Exception:
		frappe.log_error(title=f"Overview list {doctype}")
		return []
	for row in rows:
		row.doctype = doctype
	return rows


def _titles(doctype: str, field: str, names: list[str]) -> dict[str, str]:
	"""*field* for each of *names*, read in one query."""
	names = [n for n in set(names) if n]
	if not names:
		return {}
	rows = frappe.get_all(doctype, filters={"name": ["in", names]}, fields=["name", field])
	return {r.name: r.get(field) for r in rows if r.get(field)}


def _next_occurrence(date, today):
	"""The next time the day and month of *date* come round, from *today* on. A 29 February
	falls on 28 February in other years."""
	if not date:
		return None
	date = frappe.utils.getdate(date)
	for year in (today.year, today.year + 1):
		try:
			candidate = date.replace(year=year)
		except ValueError:
			candidate = date.replace(year=year, day=28)
		if candidate >= today:
			return candidate
	return None


def _safe_count(doctype: str) -> int:
	if not frappe.db.exists("DocType", doctype):
		return 0
	return _count(doctype, {}, title=f"Overview web app {doctype}")
