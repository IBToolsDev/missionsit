# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Correspondence home, read by the shared module home island.

Everything that goes out to supporters: the gifts to thank and how quickly they are thanked, the tasks
to do (with a button to tick each off), the emails scheduled to send, the prayer letters, newsletters,
print pieces and postal mailings, the log of what was sent and received, the interactions logged
lately, and the supporters no one has heard from in a while.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you import (
	THANK_DAYS,
	get_thanked_within,
)

TASK = "Mit Correspondence Ministry Task"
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
COMPLETE_API = "missionsit.mit_correspondence.page.correspondence.correspondence.complete_task"

FOLLOW_UP_WINDOW_DAYS = 14
SEND_DAYS = 60
QUIET_DAYS = 90
THANKED_SINCE_DAYS = 90


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	today = mh.today()
	open_tasks = mh.count(TASK, {"status": "Open"})
	overdue = mh.count(TASK, {"status": "Open", "due_date": ["<", today]})
	year_start = today.replace(month=1, day=1)
	to_thank = mh.count(THANKS, {"status": "To Thank"})

	if to_thank:
		headline = mh.plural(
			to_thank, _("1 gift is waiting for thanks."), _("{0} gifts are waiting for thanks.")
		)
	elif overdue:
		headline = mh.plural(overdue, _("1 task is overdue."), _("{0} tasks are overdue."))
	elif open_tasks:
		headline = mh.plural(
			open_tasks, _("1 task is open, and none is late."), _("{0} tasks are open, and none is late.")
		)
	else:
		headline = _("Every task is done. Write to someone who would be glad to hear from you.")

	return mh.home(
		module="correspondence",
		title=_("Correspondence"),
		icon="mail",
		sidebar="Correspondence",
		lede=_(
			"Thank-yous, follow-up tasks, letters, newsletters, print pieces, emails and post: "
			"everything you send to supporters."
		),
		headline=headline,
		stats=[
			_to_thank_stat(to_thank),
			mh.stat(_("Open tasks"), open_tasks, TASK, {"status": "Open"}),
			mh.stat(_("Overdue"), overdue, TASK, {"status": "Open", "due_date": ["<", today]}),
			mh.stat(
				_("Letters sent this year"),
				mh.count(LETTER, {"status": "Sent", "letter_date": [">=", year_start]}),
				LETTER,
				{"status": "Sent", "letter_date": [">=", year_start]},
			),
			mh.stat(
				_("Emails scheduled"),
				mh.count(CAMPAIGN, {"status": "Scheduled"}),
				CAMPAIGN,
				{"status": "Scheduled"},
			),
		],
		actions=[
			mh.action(_("New task"), TASK, "plus", primary=True),
			mh.action(_("New prayer letter"), LETTER, "mail-open"),
			mh.action(_("New newsletter"), NEWSLETTER, "newspaper"),
			mh.action(_("New email campaign"), CAMPAIGN, "megaphone"),
			mh.action(_("New postal mailing"), MAILING, "mailbox"),
			mh.action(_("Log an interaction"), INTERACTION, "message-square"),
		],
		attention_rows=[
			mh.attention(
				_("Gifts not thanked within {0} days").format(THANK_DAYS),
				THANKS,
				{"status": "To Thank", "due_date": ["<", today]},
				"heart-handshake",
			),
			_gone_quiet(),
			mh.attention(
				_("Follow-ups due"),
				LOG,
				{"follow_up_date": ["between", [mh.days_ago(FOLLOW_UP_WINDOW_DAYS), today]]},
				"message-circle-reply",
			),
			mh.attention(_("Prayer letters in draft"), LETTER, {"status": "Draft"}, "mail"),
			mh.attention(_("Newsletters in draft"), NEWSLETTER, {"status": "Draft"}, "newspaper"),
			mh.attention(_("Bulletin inserts in draft"), INSERT, {"status": "Draft"}, "file-text"),
			mh.attention(_("Postal mailings in draft"), MAILING, {"status": "Draft"}, "mailbox"),
			mh.attention(_("Email campaigns in draft"), CAMPAIGN, {"status": "Draft"}, "megaphone"),
			mh.attention(_("Emails that failed to send"), EMAIL, {"status": "Failed"}, "mail-x"),
		],
		sections=[
			_gifts_to_thank(to_thank),
			_tasks(open_tasks),
			_by_type(),
			_scheduled(),
			_letters(),
			_newsletters(),
			_print_pieces(),
			_mailings(),
			_log(),
			_recent_interactions(),
		],
	)


def _to_thank_stat(to_thank: int) -> dict:
	"""Gifts waiting for thanks, with how many of the gifts thanked lately were thanked within a week."""
	quick, thanked = (
		get_thanked_within(THANK_DAYS, mh.days_ago(THANKED_SINCE_DAYS)) if mh.can_read(THANKS) else (0, 0)
	)
	hint = (
		_("{0}% thanked within {1} days").format(round(100 * quick / thanked), THANK_DAYS)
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
		for r in mh.rows(INTERACTION, {"date": [">=", mh.days_ago(QUIET_DAYS)]}, ["name", "supporter"])
		if r.supporter
	}
	quiet = sorted(active - touched)
	return {
		"label": _("Not heard from in {0} days").format(QUIET_DAYS),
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


@frappe.whitelist(methods=["POST"])
def complete_task(name: str) -> dict:
	"""Mark a ministry task completed now, as the reader."""
	doc = frappe.get_doc(TASK, name)
	doc.check_permission("write")
	if doc.status != "Completed":
		doc.status = "Completed"
		doc.completed_on = frappe.utils.now_datetime()
		doc.save()
	return {"name": doc.name, "status": doc.status}


def _tasks(total: int) -> dict:
	"""Open tasks, the most overdue first, each with a button to mark it done."""
	today = mh.today()
	found = mh.rows(
		TASK,
		{"status": "Open"},
		["name", "title", "task_type", "priority", "supporter", "due_date"],
		order_by="due_date asc, creation asc",
		limit=10,
	)

	def tone(r):
		if r.due_date and frappe.utils.getdate(r.due_date) < today:
			return "red"
		if r.priority == "High":
			return "orange"
		return None

	mh.with_names(found, "supporter")
	return mh.section(
		"list",
		"tasks",
		_("To do"),
		count=total,
		note=_("Overdue first, then by due date."),
		rows=[
			mh.row(
				r.title,
				TASK,
				r.name,
				meta=mh.join(_(r.task_type) if r.task_type else "", r.supporter),
				badge=_("High") if r.priority == "High" else None,
				tone=tone(r),
				date=mh.iso(r.due_date),
				action=mh.row_action(_("Done"), COMPLETE_API, {"name": r.name}, _("Completed")),
			)
			for r in found
		],
		empty=_("No open tasks."),
		more=mh.more(_("All open tasks"), TASK, {"status": "Open"}) if total > len(found) else None,
	)


def _by_type() -> dict:
	return mh.section(
		"bars",
		"types",
		_("Open tasks by kind"),
		area="side",
		rows=mh.bar_rows(TASK, "task_type", {"status": "Open"}),
		empty=_("No open tasks."),
		card=True,
	)


def _scheduled() -> dict:
	"""Email campaigns due to send in the next sixty days."""
	found = mh.rows(
		CAMPAIGN,
		{"status": "Scheduled", "scheduled_date": ["between", [mh.today(), mh.days_ahead(SEND_DAYS)]]},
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
		note=_("Email campaigns scheduled in the next {0} days.").format(SEND_DAYS),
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
