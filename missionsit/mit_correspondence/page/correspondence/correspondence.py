# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Correspondence home, read by the shared module home island.

Everything that goes out to supporters: the gifts to thank and how quickly they are thanked, what is going
out soon (emails, texts, greeting cards and the sending plan), the prayer letters, newsletters, print pieces and
postal mailings, the testimonies kept for them, the log of what was sent and received, the interactions logged
lately, and the supporters no one has heard from in a while. Ministry tasks are on the Overview home.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you import (
	get_thanked_within,
)

LETTER = "Mit Correspondence Prayer Letter"
NEWSLETTER = "Mit Correspondence Newsletter"
INSERT = "Mit Correspondence Bulletin Insert"
CARD = "Mit Correspondence Prayer Card"
CAMPAIGN = "Mit Correspondence Email Campaign"
LOG = "Mit Correspondence Log"
EMAIL = "Mit Correspondence Email"
INTERACTION = "Mit Correspondence Interaction"
SUPPORTER = "Mit Contacts Supporter"
THANKS = "Mit Correspondence Gift Thank You"
MAILING = "Mit Correspondence Postal Mailing"
GREETING = "Mit Correspondence Greeting Card"
TEXT = "Mit Correspondence Text Message"
TESTIMONY = "Mit Correspondence Testimonies"
PLAN = "Mit Correspondence Sending Plan"
GOING_OUT_ROWS = 10

SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	year_start = today.replace(month=1, day=1)
	to_thank = mh.count(THANKS, {"status": "To Thank"})
	drafts = sum(
		mh.count(doctype, {"status": "Draft"}) for doctype in (LETTER, NEWSLETTER, INSERT, CAMPAIGN, MAILING)
	)

	if to_thank:
		headline = mh.plural(
			to_thank, _("1 gift is waiting for thanks."), _("{0} gifts are waiting for thanks.")
		)
	elif drafts:
		headline = mh.plural(drafts, _("1 piece is in draft."), _("{0} pieces are in draft."))
	else:
		headline = _("Every gift is thanked. Write to someone who would be glad to hear from you.")

	return mh.home(
		module="correspondence",
		title=_("Correspondence"),
		icon="mail",
		sidebar="Correspondence",
		lede=_(
			"Thank-yous, letters, newsletters, print pieces, emails and post: "
			"everything you send to supporters."
		),
		headline=headline,
		headline_reads=THANKS,
		stats=[
			_to_thank_stat(to_thank),
			mh.stat(
				_("Letters sent this year"),
				mh.count(LETTER, {"status": "Sent", "letter_date": [">=", year_start]}),
				LETTER,
				{"status": "Sent", "letter_date": [">=", year_start]},
				hint=_("since 1 January"),
			),
			mh.stat(
				_("Newsletters sent this year"),
				mh.count(NEWSLETTER, {"status": "Sent", "issue_date": [">=", year_start]}),
				NEWSLETTER,
				{"status": "Sent", "issue_date": [">=", year_start]},
				hint=_("since 1 January"),
			),
			mh.stat(
				_("Emails scheduled"),
				mh.count(CAMPAIGN, {"status": "Scheduled"}),
				CAMPAIGN,
				{"status": "Scheduled"},
				hint=_("campaigns waiting to go out"),
			),
			mh.stat(
				_("Mailings sent this year"),
				mh.count(MAILING, {"status": "Sent", "mailing_date": [">=", year_start]}),
				MAILING,
				{"status": "Sent", "mailing_date": [">=", year_start]},
				hint=_("by post, since 1 January"),
			),
		],
		actions=[
			mh.action(_("New prayer letter"), LETTER, "mail-open", primary=True),
			mh.action(_("New email campaign"), CAMPAIGN, "megaphone"),
			mh.action(_("Log an interaction"), INTERACTION, "message-square"),
		],
		attention_rows=get_attention(),
		sections=[
			_gifts_to_thank(to_thank),
			_scheduled(),
			_letters(),
			_newsletters(),
			_print_pieces(),
			_testimonies(),
			_mailings(),
			_log(),
			_recent_interactions(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Correspondence, for this home and the Overview."""
	today = mh.today()
	return [
		mh.attention(
			_("Gifts not thanked within {0} days").format(SETTINGS.thank_days),
			THANKS,
			{"status": "To Thank", "due_date": ["<", today]},
			"heart-handshake",
		),
		_gone_quiet(),
		mh.attention(
			_("Follow-ups due"),
			LOG,
			{"follow_up_date": ["between", [mh.days_ago(SETTINGS.follow_up_window_days), today]]},
			"message-circle-reply",
		),
		mh.attention(_("Prayer letters in draft"), LETTER, {"status": "Draft"}, "mail"),
		mh.attention(_("Newsletters in draft"), NEWSLETTER, {"status": "Draft"}, "newspaper"),
		mh.attention(_("Bulletin inserts in draft"), INSERT, {"status": "Draft"}, "file-text"),
		mh.attention(_("Postal mailings in draft"), MAILING, {"status": "Draft"}, "mailbox"),
		mh.attention(_("Email campaigns in draft"), CAMPAIGN, {"status": "Draft"}, "megaphone"),
		mh.attention(
			_("Email campaigns past their send time"),
			CAMPAIGN,
			# They go out each hour, so one that is due for less than an hour is not late.
			{"status": "Scheduled", "scheduled_date": ["<", frappe.utils.add_to_date(None, hours=-1)]},
			"megaphone",
		),
		mh.attention(_("Emails that failed to send"), EMAIL, {"status": "Failed"}, "mail-x"),
		mh.attention(
			_("Greeting cards past their Send By Date"),
			GREETING,
			{"status": "To Send", "send_by": ["<", today]},
			"cake",
		),
		mh.attention(
			_("Text messages past their send time"),
			TEXT,
			{"status": "Scheduled", "send_on": ["<", frappe.utils.now_datetime()]},
			"smartphone",
		),
		mh.attention(
			_("Sending plans that are late"),
			PLAN,
			{"is_active": 1, "next_due_on": ["<", today]},
			"calendar-sync",
		),
	]


def _to_thank_stat(to_thank: int) -> dict:
	"""Gifts waiting for thanks, with how many of the gifts thanked lately were thanked within a week."""
	quick, thanked = (
		get_thanked_within(SETTINGS.thank_days, mh.days_ago(SETTINGS.thanked_since_days))
		if mh.can_read(THANKS)
		else (0, 0)
	)
	hint = (
		_("{0}% thanked within {1} days").format(round(100 * quick / thanked), SETTINGS.thank_days)
		if thanked
		else None
	)
	return mh.stat(_("Gifts to thank"), to_thank, THANKS, {"status": "To Thank"}, hint=hint)


def _gifts_to_thank(total: int) -> dict:
	"""Gifts waiting for thanks, the longest-waiting first."""
	found = mh.rows(
		THANKS,
		{"status": "To Thank"},
		[
			"name",
			"supporter_name",
			"missionary",
			"amount",
			"currency",
			"donation_date",
			"due_date",
			"is_first_gift",
		],
		order_by="due_date asc, creation asc",
		limit=8,
	)
	mh.with_names(found, "missionary")
	today = mh.today()
	return mh.section(
		"list",
		"to-thank",
		_("Gifts to thank"),
		reads=THANKS,
		count=total,
		rows=[
			mh.row(
				r.supporter_name,
				THANKS,
				r.name,
				meta=mh.join(r.missionary, _("First gift") if r.is_first_gift else ""),
				amount=r.amount,
				currency=r.currency,
				badge=_("Late") if r.due_date and r.due_date < today else None,
				tone="red" if r.due_date and r.due_date < today else "accent",
				date=mh.iso(r.donation_date),
			)
			for r in found
		],
		empty=_("Every gift is thanked."),
		more=mh.more(_("All gifts to thank"), THANKS, {"status": "To Thank"}) if total > len(found) else None,
	)


def _gone_quiet() -> dict | None:
	"""Active supporters no one has called, written or met in the last ninety days."""
	if not mh.can_read(SUPPORTER) or not mh.can_read(INTERACTION):
		return None
	active = {r.name for r in mh.rows(SUPPORTER, {"status": "Active"}, ["name"])}
	touched = {
		r.supporter
		for r in mh.rows(
			INTERACTION, {"date": [">=", mh.days_ago(SETTINGS.quiet_days)]}, ["name", "supporter"]
		)
		if r.supporter
	}
	quiet = sorted(active - touched)
	return {
		"label": _("Not heard from in {0} days").format(SETTINGS.quiet_days),
		"doctype": SUPPORTER,
		"filters": {"name": ["in", quiet]} if quiet else {},
		"icon": "message-circle-off",
		"count": len(quiet),
	}


def _recent_interactions() -> dict:
	found = mh.rows(
		INTERACTION,
		{},
		["name", "supporter", "interaction_type", "date", "outcome", "summary"],
		order_by="date desc, creation desc",
		limit=8,
	)
	mh.with_names(found, "supporter")
	return mh.section(
		"list",
		"interactions",
		_("Recent interactions"),
		rows=[
			mh.row(
				r.supporter or _("No supporter"),
				INTERACTION,
				r.name,
				meta=mh.join(
					_(r.interaction_type) if r.interaction_type else "",
					mh.excerpt(r.outcome or r.summary, 90),
				),
				date=mh.iso(r.date),
			)
			for r in found
		],
		empty=_("No interactions logged yet. Log a call, a visit or a letter to start the timeline."),
		more=mh.more(_("All interactions"), INTERACTION),
	)


def _scheduled() -> dict:
	"""What goes out in the next sixty days: email campaigns, text messages, greeting cards and the next piece
	each sending plan asks for. Soonest first."""
	window = ["between", [mh.today(), mh.days_ahead(SETTINGS.send_days)]]
	found = [
		*_campaigns_going_out(window),
		*_texts_going_out(),
		*_cards_going_out(window),
		*_plans_due(window),
	]
	found.sort(key=lambda r: r["date"])
	return mh.section(
		"days",
		"scheduled",
		_("Going out"),
		area="side",
		reads=(CAMPAIGN, TEXT, GREETING, PLAN),
		note=_("Emails, texts, greeting cards and planned pieces due in the next {0} days.").format(
			SETTINGS.send_days
		),
		rows=found[:GOING_OUT_ROWS],
		empty=_("Nothing scheduled to send."),
	)


def _going_out(date, title: str, meta: str, icon: str, doctype: str, name: str) -> dict:
	return {
		"date": mh.iso(date),
		"title": title,
		"meta": meta,
		"icon": icon,
		"doctype": doctype,
		"name": name,
	}


def _campaigns_going_out(window) -> list:
	found = mh.rows(
		CAMPAIGN,
		{"status": "Scheduled", "scheduled_date": window},
		["name", "title", "missionary", "scheduled_date"],
		order_by="scheduled_date asc",
		limit=GOING_OUT_ROWS,
	)
	mh.with_names(found, "missionary")
	return [
		_going_out(
			r.scheduled_date,
			r.title or r.name,
			_("To the supporters of {0}").format(r.missionary) if r.missionary else _("Email campaign"),
			"send",
			CAMPAIGN,
			r.name,
		)
		for r in found
	]


def _texts_going_out() -> list:
	"""Scheduled texts, from today on: one whose time has passed is in the work waiting."""
	found = mh.rows(
		TEXT,
		{
			"status": "Scheduled",
			"send_on": ["between", [frappe.utils.now_datetime(), mh.days_ahead(SETTINGS.send_days + 1)]],
		},
		["name", "message_title", "recipient_count", "send_on"],
		order_by="send_on asc",
		limit=GOING_OUT_ROWS,
	)
	return [
		_going_out(
			r.send_on,
			r.message_title,
			mh.plural(r.recipient_count, _("Text to 1 person"), _("Text to {0} people")),
			"smartphone",
			TEXT,
			r.name,
		)
		for r in found
	]


def _cards_going_out(window) -> list:
	found = mh.rows(
		GREETING,
		{"status": "To Send", "send_by": window},
		["name", "supporter_name", "occasion", "send_by"],
		order_by="send_by asc",
		limit=GOING_OUT_ROWS,
	)
	return [
		_going_out(
			r.send_by,
			r.supporter_name,
			_("Greeting card: {0}").format(_(r.occasion)),
			"cake",
			GREETING,
			r.name,
		)
		for r in found
	]


def _plans_due(window) -> list:
	found = mh.rows(
		PLAN,
		{"is_active": 1, "next_due_on": window},
		["name", "plan_title", "piece", "next_due_on"],
		order_by="next_due_on asc",
		limit=GOING_OUT_ROWS,
	)
	return [
		_going_out(r.next_due_on, r.plan_title, _("Due by the sending plan"), "calendar-sync", PLAN, r.name)
		for r in found
	]


def _testimonies() -> dict:
	"""The newest testimonies, with when each was last used."""
	found = mh.rows(
		TESTIMONY,
		{"can_share": ["!=", "Not to Share"]},
		["name", "testimony_title", "kind", "can_share", "last_used_on", "testimony_date"],
		order_by="creation desc",
		limit=5,
	)
	return mh.section(
		"list",
		"testimonies",
		_("Testimonies"),
		area="side",
		note=_("Testimonies kept for letters, newsletters and talks."),
		rows=[
			mh.row(
				r.testimony_title,
				TESTIMONY,
				r.name,
				meta=mh.join(_(r.kind) if r.kind else "", _(r.can_share) if r.can_share else ""),
				badge=None if r.last_used_on else _("Not used yet"),
				tone="accent",
				date=mh.iso(r.last_used_on or r.testimony_date),
			)
			for r in found
		],
		empty=_("No testimonies kept yet. Write down the next one you would tell a supporter."),
		more=mh.more(_("All testimonies"), TESTIMONY),
	)


def _letters() -> dict:
	found = mh.rows(
		LETTER,
		{},
		["name", "title", "missionary", "status", "letter_date"],
		order_by="letter_date desc, creation desc",
		limit=5,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"letters",
		_("Prayer letters"),
		area="side",
		rows=[
			mh.row(
				r.title,
				LETTER,
				r.name,
				meta=r.missionary,
				badge=r.status,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.letter_date),
			)
			for r in found
		],
		empty=_("No prayer letters yet."),
		more=mh.more(_("All prayer letters"), LETTER),
	)


def _newsletters() -> dict:
	found = mh.rows(
		NEWSLETTER,
		{},
		["name", "title", "missionary", "status", "issue_number", "issue_date"],
		order_by="issue_date desc, creation desc",
		limit=5,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"newsletters",
		_("Newsletters"),
		area="side",
		rows=[
			mh.row(
				r.title,
				NEWSLETTER,
				r.name,
				meta=mh.join(_("Issue {0}").format(r.issue_number) if r.issue_number else "", r.missionary),
				badge=_(r.status) if r.status else None,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.issue_date),
			)
			for r in found
		],
		empty=_("No newsletters yet."),
		more=mh.more(_("All newsletters"), NEWSLETTER),
	)


def _print_pieces() -> dict:
	"""The latest bulletin inserts and prayer cards, together because both are printed to hand out."""
	inserts = mh.rows(
		INSERT,
		{},
		["name", "title", "missionary", "status", "insert_date"],
		order_by="insert_date desc, creation desc",
		limit=4,
	)
	cards = mh.rows(CARD, {}, ["name", "title", "missionary", "card_size"], limit=4)
	mh.with_names(inserts + cards, "missionary")
	return mh.section(
		"list",
		"print",
		_("For print"),
		area="side",
		reads=(INSERT, CARD),
		note=_("Bulletin inserts and prayer cards."),
		rows=[
			mh.row(
				r.title,
				INSERT,
				r.name,
				meta=mh.join(_("Bulletin Insert"), r.missionary),
				badge=_(r.status) if r.status else None,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.insert_date),
			)
			for r in inserts
		]
		+ [
			mh.row(
				r.title,
				CARD,
				r.name,
				meta=mh.join(_("Prayer Card"), _(r.card_size) if r.card_size else "", r.missionary),
			)
			for r in cards
		],
		empty=_("No bulletin inserts or prayer cards yet."),
	)


def _mailings() -> dict:
	found = mh.rows(
		MAILING,
		{},
		["name", "mailing_title", "missionary", "piece", "piece_count", "status", "mailing_date"],
		order_by="mailing_date desc, creation desc",
		limit=5,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"mailings",
		_("Postal mailings"),
		rows=[
			mh.row(
				r.mailing_title,
				MAILING,
				r.name,
				meta=mh.join(
					_(r.piece) if r.piece else "",
					mh.plural(r.piece_count, _("1 piece"), _("{0} pieces")) if r.piece_count else "",
					r.missionary,
				),
				badge=_(r.status) if r.status else None,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.mailing_date),
			)
			for r in found
		],
		empty=_("No postal mailings yet."),
		more=mh.more(_("All postal mailings"), MAILING),
	)


def _log() -> dict:
	found = mh.rows(
		LOG,
		{},
		["name", "subject", "correspondence_type", "direction", "supporter", "church", "correspondence_date"],
		order_by="correspondence_date desc, creation desc",
		limit=6,
	)
	mh.with_names(found, "supporter")
	churches = mh.titles("Mit Directory Church", "church_name", [r.church for r in found])
	return mh.section(
		"list",
		"log",
		_("Correspondence log"),
		rows=[
			mh.row(
				r.subject or r.name,
				LOG,
				r.name,
				meta=mh.join(
					_(r.correspondence_type) if r.correspondence_type else "",
					(_("from {0}") if r.direction == "Incoming" else _("to {0}")).format(
						r.supporter or churches.get(r.church, r.church)
					)
					if r.supporter or r.church
					else "",
				),
				date=mh.iso(r.correspondence_date),
			)
			for r in found
		],
		empty=_("Nothing logged yet. Every letter, call and card you record shows here."),
		more=mh.more(_("The whole log"), LOG),
	)
