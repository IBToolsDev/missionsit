# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Correspondence home, read by the shared module home island.

Everything that goes out to supporters: the gifts to thank and how quickly they are thanked, the emails
scheduled to send, the prayer letters, newsletters, print pieces and postal mailings, the log of what was
sent and received, the interactions logged lately, and the supporters no one has heard from in a while.
Ministry tasks are on the Overview home.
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
		mh.attention(_("Emails that failed to send"), EMAIL, {"status": "Failed"}, "mail-x"),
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
	"""Email campaigns due to send in the next sixty days."""
	found = mh.rows(
		CAMPAIGN,
		{
			"status": "Scheduled",
			"scheduled_date": ["between", [mh.today(), mh.days_ahead(SETTINGS.send_days)]],
		},
		["name", "title", "missionary", "scheduled_date"],
		order_by="scheduled_date asc",
		limit=8,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"days",
		"scheduled",
		_("Going out"),
		area="side",
		note=_("Email campaigns scheduled in the next {0} days.").format(SETTINGS.send_days),
		rows=[
			{
				"date": mh.iso(r.scheduled_date),
				"title": r.title or r.name,
				"meta": _("To the supporters of {0}").format(r.missionary)
				if r.missionary
				else _("Email campaign"),
				"icon": "send",
				"doctype": CAMPAIGN,
				"name": r.name,
			}
			for r in found
		],
		empty=_("Nothing scheduled to send."),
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
						r.supporter or r.church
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
