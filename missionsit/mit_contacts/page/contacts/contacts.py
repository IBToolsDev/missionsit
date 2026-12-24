# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Contacts home, read by the shared module home island.

It answers: how many people stand behind the work and where each is in the partnership funnel,
who is new, and whose birthday or anniversary is coming. Then, following the menu's groups: gifts in
kind to thank and references still to come in, the home team at home, and the guests on their way.
What was said to them is on the Correspondence home.

A missionary sees their own records. Anyone who sees every missionary's also sees whose each one is.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_overview.page.overview.overview import _next_occurrence, _planned_cards

SUPPORTER = "Mit Contacts Supporter"
ALL = "Mit Contacts All"
STAGE = "Mit Deputation Partnership Stage"
MISSIONARY = "Mit Directory Missionaries"
REFERENCE = "Mit Contacts Reference"
GIFT = "Mit Contacts Gift in Kind"
GUEST = "Mit Contacts Guest"
HOME_TEAM = "Mit Contacts Home Team"
OPEN_REFERENCE = {"status": ["in", ["To Request", "Requested"]]}
# Guests listed on the home: on their way within this many days, or staying now.
GUESTS_AHEAD_DAYS = 60
SECTION_ROWS = 8
# How far ahead the home warns about a reference that is due, and about guests on their way.
REFERENCE_DAYS = 7
GUEST_DAYS = 14
PLAN_API = "missionsit.mit_overview.page.overview.overview.plan_action"
THANKED_API = "missionsit.mit_contacts.page.contacts.contacts.mark_gift_thanked"

SETTINGS = ModuleSettings("Mit Configs Contacts Settings")


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	active = mh.count(SUPPORTER, {"status": "Active"})
	partner_stages = _partner_stages()
	partners = (
		mh.count(SUPPORTER, {"status": "Active", "partnership_stage": ["in", partner_stages]})
		if partner_stages
		else 0
	)
	new = mh.count(SUPPORTER, {"creation": [">=", mh.days_ago(SETTINGS.new_days)]})
	show_missionary = not frappe.db.exists(MISSIONARY, {"user": frappe.session.user})

	if active:
		headline = mh.plural(
			active, _("1 supporter stands with the work."), _("{0} supporters stand with the work.")
		)
	else:
		headline = _("No supporters yet. Add the first person who said they would pray or give.")

	return mh.home(
		module="contacts",
		title=_("Contacts"),
		icon="users",
		sidebar="Contacts",
		lede=_(
			"The people around the work: supporters and partners, those you serve with, and your own household and guests."
		),
		headline=headline,
		headline_reads=SUPPORTER,
		stats=[
			mh.stat(
				_("Active supporters"),
				active,
				SUPPORTER,
				{"status": "Active"},
				hint=_("of {0} supporters").format(mh.count(SUPPORTER)),
			),
			mh.stat(
				_("Partners"),
				partners,
				SUPPORTER,
				{"status": "Active", "partnership_stage": ["in", partner_stages]} if partner_stages else {},
				hint=_("{0}% of active").format(round(partners / active * 100)) if active else None,
			),
			mh.stat(
				_("New this month"),
				new,
				SUPPORTER,
				{"creation": [">=", mh.days_ago(SETTINGS.new_days)]},
				hint=_("added in the last {0} days").format(SETTINGS.new_days),
			),
			mh.stat(
				_("Lapsed"),
				mh.count(SUPPORTER, {"status": "Lapsed"}),
				SUPPORTER,
				{"status": "Lapsed"},
				hint=_("worth a call or a letter"),
			),
			mh.stat(_("All contacts"), mh.count(ALL), ALL, hint=_("family, friends, businesses and more")),
		],
		actions=[
			mh.action(_("New supporter"), SUPPORTER, "user-plus", primary=True),
			mh.action(_("New contact"), ALL, "user-round-plus"),
			mh.action(_("Record a gift"), GIFT, "gift"),
		],
		attention_rows=get_attention(),
		sections=[
			_funnel(),
			_occasions(),
			_new_supporters(),
			_gifts_to_thank(show_missionary),
			_guests(show_missionary),
			_references(show_missionary),
			_home_team(show_missionary),
		],
	)


@frappe.whitelist(methods=["POST"])
def mark_gift_thanked(name: str) -> dict:
	"""Mark a gift in kind thanked today, as the reader."""
	doc = frappe.get_doc(GIFT, name)
	doc.check_permission("write")
	if not doc.is_thanked:
		doc.is_thanked = 1
		doc.save()
	return {"name": doc.name, "thanked_on": str(doc.thanked_on)}


def get_attention() -> list:
	"""The work waiting on the reader in Contacts, for this home and the Overview."""
	return [
		mh.attention(
			_("Active supporters with no partnership stage"),
			SUPPORTER,
			{"status": "Active", "partnership_stage": ["is", "not set"]},
			"layers",
		),
		mh.attention(
			_("Active supporters with no email or phone"),
			SUPPORTER,
			{
				"status": "Active",
				"email": ["is", "not set"],
				"phone": ["is", "not set"],
				"mobile_no": ["is", "not set"],
			},
			"phone-off",
		),
		mh.attention(
			_("References due within {0} days").format(REFERENCE_DAYS),
			REFERENCE,
			{
				"status": ["in", ["To Request", "Requested"]],
				"due_date": mh.on_or_before(mh.days_ahead(REFERENCE_DAYS)),
			},
			"file-check",
		),
		mh.attention(_("Gifts in kind not thanked yet"), GIFT, {"is_thanked": 0}, "gift"),
		mh.attention(
			_("Guests arriving within {0} days").format(GUEST_DAYS),
			GUEST,
			{"status": "Expected", "arrival_date": ["between", [mh.today(), mh.days_ahead(GUEST_DAYS)]]},
			"bed-double",
		),
	]


def _partner_stages() -> list[str]:
	"""Stages that mean a supporter is giving or praying: the ones counted as certain."""
	return [s.name for s in mh.rows(STAGE, {"is_active": 1, "probability": [">=", 100]}, ["name"])]


def _funnel() -> dict:
	"""Active supporters in each partnership stage, in the stage order, each in its colour."""
	stages = mh.rows(STAGE, {"is_active": 1}, ["name", "stage_order", "color"], order_by="stage_order asc")
	counts = {}
	for r in mh.rows(SUPPORTER, {"status": "Active"}, ["name", "partnership_stage"]):
		counts[r.partnership_stage or ""] = counts.get(r.partnership_stage or "", 0) + 1
	bars = [
		{
			"label": _(s.name),
			"value": counts.get(s.name, 0),
			"color": s.color or None,
			"doctype": SUPPORTER,
			"filters": {"status": "Active", "partnership_stage": s.name},
		}
		for s in stages
	]
	if counts.get(""):
		bars.append(
			{
				"label": _("No stage"),
				"value": counts[""],
				"doctype": SUPPORTER,
				"filters": {"status": "Active", "partnership_stage": ["is", "not set"]},
			}
		)
	return mh.section(
		"bars",
		"funnel",
		_("Partnership funnel"),
		reads=SUPPORTER,
		rows=bars,
		total_label=_("active supporters"),
		empty=_("No active supporters yet."),
		card=True,
	)


def _occasions() -> dict:
	"""Supporters' birthdays and anniversaries in the next thirty days, each with a card to plan."""
	today = mh.today()
	until = mh.days_ahead(SETTINGS.occasion_days - 1)
	found = []
	for s in mh.rows(
		SUPPORTER,
		{"status": "Active"},
		["name", "full_name", "birthday", "anniversary"],
		or_filters={"birthday": ["is", "set"], "anniversary": ["is", "set"]},
	):
		for field, kind, icon in (("birthday", "Birthday", "cake"), ("anniversary", "Anniversary", "heart")):
			date = _next_occurrence(s.get(field), today)
			if date and date <= until:
				found.append((date, kind, s, icon))
	found.sort(key=lambda f: (f[0], f[1]))
	planned = _planned_cards([s.name for _, _, s, _ in found], today, until)
	return mh.section(
		"days",
		"occasions",
		_("Birthdays and anniversaries"),
		area="side",
		reads=SUPPORTER,
		note=_("The next {0} days.").format(SETTINGS.occasion_days),
		rows=[
			{
				"date": str(date),
				"title": s.full_name or s.name,
				"kind": kind,
				"icon": icon,
				"doctype": SUPPORTER,
				"name": s.name,
				"action": {
					**mh.row_action(
						_("Plan a card"),
						PLAN_API,
						{"doctype": SUPPORTER, "name": s.name, "kind": kind, "date": str(date)},
						_("Card planned"),
						"mail-plus",
					),
					"already": (s.name, kind) in planned,
				},
			}
			for date, kind, s, icon in found[:12]
		],
		empty=_("No birthdays or anniversaries in the next {0} days.").format(SETTINGS.occasion_days),
	)


def _new_supporters() -> dict:
	found = mh.rows(
		SUPPORTER,
		{},
		["name", "full_name", "partnership_stage", "organization", "status", "creation"],
		order_by="creation desc",
		limit=6,
	)
	return mh.section(
		"list",
		"new",
		_("Newest supporters"),
		area="side",
		rows=[
			mh.row(
				r.full_name or r.name,
				SUPPORTER,
				r.name,
				meta=mh.join(_(r.partnership_stage) if r.partnership_stage else "", r.organization),
				badge=r.status if r.status != "Active" else None,
				tone="orange" if r.status == "Lapsed" else "red" if r.status == "Do Not Contact" else None,
				date=mh.iso(r.creation),
			)
			for r in found
		],
		empty=_("No supporters yet."),
		more=mh.more(_("All supporters"), SUPPORTER),
	)


def _whose(rows: list, show_missionary: bool) -> dict[str, str]:
	"""Each missionary's name in *rows*, when the reader sees every missionary's records."""
	return mh.titles(MISSIONARY, "missionary_name", [r.missionary for r in rows]) if show_missionary else {}


def _gifts_to_thank(show_missionary: bool) -> dict:
	"""Gifts in kind not thanked yet, oldest first, each with a button to mark it thanked."""
	found = mh.rows(
		GIFT,
		{"is_thanked": 0},
		["name", "gift", "giver_name", "received_on", "missionary"],
		order_by="received_on asc",
		limit=SECTION_ROWS,
	)
	whose = _whose(found, show_missionary)
	can_thank = frappe.has_permission(GIFT, "write")
	return mh.section(
		"list",
		"gifts",
		_("Gifts to thank"),
		area="side",
		rows=[
			mh.row(
				r.gift,
				GIFT,
				r.name,
				meta=mh.join(whose.get(r.missionary), r.giver_name),
				date=mh.iso(r.received_on),
				action=mh.row_action(_("Mark thanked"), THANKED_API, {"name": r.name}, _("Thanked"), "heart")
				if can_thank
				else None,
			)
			for r in found
		],
		empty=_("Every gift in kind has been thanked."),
		more=mh.more(_("All gifts in kind"), GIFT),
	)


def _references(show_missionary: bool) -> dict:
	"""References not in yet, soonest due first, with what each is for."""
	found = mh.rows(
		REFERENCE,
		OPEN_REFERENCE,
		["name", "contact_name", "reference_for", "status", "due_date", "missionary"],
		order_by="due_date asc",
		limit=SECTION_ROWS,
	)
	whose = _whose(found, show_missionary)
	today = mh.today()
	return mh.section(
		"list",
		"references",
		_("References in progress"),
		rows=[
			mh.row(
				r.contact_name,
				REFERENCE,
				r.name,
				meta=mh.join(whose.get(r.missionary), _(r.reference_for) if r.reference_for else None),
				badge=_(r.status),
				tone="red" if r.due_date and r.due_date < today else None,
				date=mh.iso(r.due_date) if r.due_date else None,
			)
			for r in found
		],
		empty=_("No references waiting to come in."),
		more=mh.more(_("All references"), REFERENCE),
	)


def _home_team(show_missionary: bool) -> dict:
	"""Who acts for the missionary at home, and what each one does."""
	found = mh.rows(
		HOME_TEAM,
		{"status": "Active"},
		["name", "contact_name", "role", "holds_power_of_attorney", "missionary"],
		order_by="contact_name asc",
		limit=SECTION_ROWS,
	)
	whose = _whose(found, show_missionary)
	return mh.section(
		"list",
		"home_team",
		_("Home team"),
		rows=[
			mh.row(
				r.contact_name,
				HOME_TEAM,
				r.name,
				meta=mh.join(
					whose.get(r.missionary),
					_(r.role) if r.role else None,
					_("Holds power of attorney") if r.holds_power_of_attorney else None,
				),
			)
			for r in found
		],
		empty=_("No home team yet. Add the people who act for you while you are on the field."),
		more=mh.more(_("All of the home team"), HOME_TEAM, {"status": "Active"}),
	)


def _guests(show_missionary: bool) -> dict:
	"""Guests staying now or on their way in the next GUESTS_AHEAD_DAYS days, soonest first."""
	found = mh.rows(
		GUEST,
		{"status": ["in", ["Expected", "Staying"]], "arrival_date": ["<=", mh.days_ahead(GUESTS_AHEAD_DAYS)]},
		[
			"name",
			"contact_name",
			"status",
			"arrival_date",
			"departure_date",
			"number_of_people",
			"room",
			"missionary",
		],
		order_by="arrival_date asc",
		limit=SECTION_ROWS,
	)
	whose = _whose(found, show_missionary)
	return mh.section(
		"days",
		"guests",
		_("Guests coming"),
		reads=GUEST,
		note=_("Staying now, or arriving in the next {0} days.").format(GUESTS_AHEAD_DAYS),
		rows=[
			{
				"date": mh.iso(r.arrival_date),
				"title": r.contact_name,
				"meta": mh.join(
					whose.get(r.missionary),
					_("{0} people").format(r.number_of_people) if (r.number_of_people or 1) > 1 else None,
					r.room,
					_("until {0}").format(frappe.format(r.departure_date, {"fieldtype": "Date"}))
					if r.departure_date
					else None,
				),
				"icon": "bed-double",
				"doctype": GUEST,
				"name": r.name,
			}
			for r in found
		],
		empty=_("No guests on their way."),
	)
