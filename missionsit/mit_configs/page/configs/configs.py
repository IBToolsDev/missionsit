# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Configs home, read by the shared module home island.

A first-run checklist that ticks itself off as the site is set up, and the daily jobs that the module
settings pages switch on and off. Then the shared lists a missions office keeps: partnership stages, funds
and gift pages. Last, the help for everyone using MissionsIT: what they asked the office, the common
questions, answered and searchable, and the longer how-to articles.
"""

import frappe
from frappe import _
from frappe.utils import strip_html

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

MISSIONARY = "Mit Directory Missionaries"
SUPPORTER = "Mit Contacts Supporter"
STAGE = "Mit Deputation Partnership Stage"
FUND = "Mit Stewardship Fund"
PAGE = "Mit Stewardship Donation Page"
SETTINGS = "Mit Configs Web App Settings"
STEWARDSHIP = "Mit Configs Stewardship Settings"
FAQ = "Mit Configs Faq"
ARTICLE = "Help Article"
HELP_REQUEST = "Mit Configs Help Request"
HELP_TONE = {"New": "accent", "Answered": "green", "Closed": "gray"}
JOB_API = "missionsit.mit_configs.page.configs.configs.set_daily_job"
# key: (settings page, switch, label, hint)
DAILY_JOBS = {
	"trip_reminders": (
		"Mit Configs Trips Settings",
		"send_reminders",
		"Trip reminders",
		"Requirements, payments due and feedback, emailed to trip teams.",
	),
	"prayer_reminders": (
		"Mit Configs Prayer Wall Settings",
		"send_reminders",
		"Prayer reminders",
		"An email to each person on the day they pray.",
	),
	"email_campaigns": (
		"Mit Configs Correspondence Settings",
		"send_campaigns",
		"Email campaigns",
		"Scheduled campaigns go out when their time comes.",
	),
	"recurring_gifts": (
		"Mit Configs Stewardship Settings",
		"advance_recurring",
		"Recurring gifts",
		"Each recurring gift moves on to its next date.",
	),
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	steps = _checklist()
	done = sum(1 for s in steps if s["done"])
	left = len(steps) - done

	if not left:
		headline = _("MissionsIT is set up. Everything on the checklist is done.")
	else:
		headline = mh.plural(
			left, _("1 step left to finish setting up."), _("{0} steps left to finish setting up.")
		)

	return mh.home(
		module="configs",
		title=_("Configs"),
		icon="settings",
		sidebar="Configs",
		lede=_(
			"A settings page for every module, a checklist that ticks itself off as you set up, "
			"and answers to the questions people ask."
		),
		headline=headline,
		stats=[
			mh.stat(_("Setup steps done"), f"{done}/{len(steps)}", hint=_("to get started")),
			mh.stat(_("Missionaries"), mh.count(MISSIONARY), MISSIONARY, hint=_("in the directory")),
			mh.stat(
				_("Partnership stages"),
				mh.count(STAGE, {"is_active": 1}),
				STAGE,
				{"is_active": 1},
				hint=_("for following up supporters"),
			),
			mh.stat(
				_("Active funds"),
				mh.count(FUND, {"status": "Active"}),
				FUND,
				{"status": "Active"},
				hint=_("that gifts can go to"),
			),
			mh.stat(
				_("Live gift pages"),
				mh.count(PAGE, {"is_active": 1, "slug": ["is", "set"]}),
				PAGE,
				{"is_active": 1},
				hint=_("taking gifts online"),
			),
		],
		actions=[
			mh.action(_("Ask for help"), HELP_REQUEST, "life-buoy"),
			mh.action(_("New gift page"), PAGE, "globe"),
			mh.action(_("New question"), FAQ, "message-circle-question-mark"),
		],
		attention_rows=get_attention(),
		sections=[
			mh.section("checklist", "setup", _("First-run checklist"), rows=steps),
			_daily_jobs(),
			_stages(),
			_funds(),
			_pages(),
			_help_requests(),
			_faq(),
			_articles(),
		],
	)


def _exists(doctype: str, filters: dict | None = None) -> bool:
	"""Whether any record matches. A setup step is about the site, not about what the reader may
	open, so this reads past permissions and gives only yes or no."""
	if not frappe.db.exists("DocType", doctype):
		return False
	return bool(frappe.db.exists(doctype, filters or {}))


def _checklist() -> list[dict]:
	portal_on = False
	if frappe.db.exists("DocType", SETTINGS):
		portal = frappe.get_cached_doc(SETTINGS)
		portal_on = bool(portal.enable_signups or portal.enable_donations or portal.enable_trip_applications)

	return [
		{
			"label": _("Set up an email account for outgoing mail"),
			"hint": _("Receipts, prayer letters and email campaigns go out through it."),
			"done": _exists("Email Account", {"enable_outgoing": 1}),
			"doctype": "Email Account",
		},
		{
			"label": _("Create your first missionary"),
			"hint": _("Supporters, gifts and visits all belong to a missionary."),
			"done": _exists(MISSIONARY),
			"doctype": MISSIONARY,
		},
		{
			"label": _("Give a missionary a full support target"),
			"hint": _("The Overview measures monthly support against it."),
			"done": _exists(MISSIONARY, {"full_support_target": [">", 0]}),
			"doctype": MISSIONARY,
		},
		{
			"label": _("Check the partnership stages"),
			"hint": _("Supporters move through these stages, from first contact to partner."),
			"done": _exists(STAGE, {"is_active": 1}),
			"doctype": STAGE,
		},
		{
			"label": _("Add a fund for gifts"),
			"hint": _("Every donation is given to a fund. General Support is made for you."),
			"done": _exists(FUND, {"status": "Active"}),
			"doctype": FUND,
		},
		{
			"label": _("Publish a gift page"),
			"hint": _(
				"An active page with a link shares <code>/donate/&lt;link&gt;</code>, which says how to give."
			),
			"done": _exists(PAGE, {"is_active": 1, "slug": ["is", "set"]}),
			"doctype": PAGE,
		},
		{
			"label": _("Say how people can give"),
			"hint": _("Gift pages show your Ways to Give, such as where to mail a check."),
			"done": bool(
				frappe.db.exists("DocType", STEWARDSHIP)
				and strip_html(frappe.get_cached_doc(STEWARDSHIP).ways_to_give or "").strip()
			),
			"doctype": STEWARDSHIP,
			"single": True,
		},
		{
			"label": _("Take gifts by card or PayPal"),
			"hint": _(
				"Install the Payments app, add your keys in Stripe Settings or PayPal Settings, and choose the gateway."
			),
			"done": bool(
				frappe.db.exists("DocType", STEWARDSHIP)
				and frappe.get_cached_doc(STEWARDSHIP).take_gifts_online
			),
			"doctype": STEWARDSHIP,
			"single": True,
		},
		{
			"label": _("Switch on the web app"),
			"hint": _("Turn on signups, online giving or trip applications from the Web App home."),
			"done": portal_on,
			"doctype": SETTINGS,
			"single": True,
		},
		{
			"label": _("Add your supporters"),
			"hint": _("Bring them in one by one, or import a list from Supporters."),
			"done": _exists(SUPPORTER),
			"doctype": SUPPORTER,
		},
	]


def _daily_jobs() -> dict | None:
	"""The daily jobs, each switched on or off on its module's settings page."""
	jobs = {key: job for key, job in DAILY_JOBS.items() if mh.can_read(job[0])}
	if not jobs:
		return None
	can_edit = all(frappe.has_permission(job[0], "write") for job in jobs.values())
	return mh.section(
		"switches",
		"daily_jobs",
		_("Daily jobs"),
		area="side",
		rows=[
			{"field": key, "label": _(label), "hint": _(hint), "on": getattr(ModuleSettings(doctype), field)}
			for key, (doctype, field, label, hint) in jobs.items()
		],
		method=JOB_API,
		can_edit=can_edit,
		note=None if can_edit else _("Only people who can edit the settings pages can change these."),
		card=True,
	)


@frappe.whitelist(methods=["POST"])
def set_daily_job(field: str, on: int | str | bool) -> dict:
	"""Turn one daily job on or off on its module's settings page, as the reader."""
	if field not in DAILY_JOBS:
		frappe.throw(_("{0} is not a daily job.").format(field))
	doctype, fieldname = DAILY_JOBS[field][:2]
	settings = frappe.get_doc(doctype)
	settings.check_permission("write")
	settings.set(fieldname, 1 if frappe.utils.cint(on) else 0)
	settings.save()
	return {"field": field, "on": bool(settings.get(fieldname))}


def _stages() -> dict:
	found = mh.rows(
		STAGE,
		{},
		["name", "stage_name", "stage_order", "probability", "is_active"],
		order_by="stage_order asc",
	)
	return mh.section(
		"list",
		"stages",
		_("Partnership stages"),
		area="side",
		note=_("In the order a supporter moves through them."),
		rows=[
			mh.row(
				f"{s.stage_order or i + 1}. {s.stage_name or s.name}",
				STAGE,
				s.name,
				meta=_("{0}% likely to give").format(s.probability or 0),
				badge=None if s.is_active else "Inactive",
				tone=None if s.is_active else "gray",
			)
			for i, s in enumerate(found)
		],
		empty=_("No partnership stages yet."),
	)


def _funds() -> dict:
	found = mh.rows(
		FUND,
		{},
		["name", "fund_name", "missionary", "is_default", "status"],
		order_by="is_default desc, fund_name asc",
		limit=8,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"funds",
		_("Funds"),
		area="side",
		rows=[
			mh.row(
				f.fund_name or f.name,
				FUND,
				f.name,
				meta=f.missionary,
				badge=_("Default") if f.is_default else (f.status if f.status != "Active" else None),
				tone="accent" if f.is_default else "gray" if f.status != "Active" else None,
			)
			for f in found
		],
		empty=_("No funds yet."),
		more=mh.more(_("All funds"), FUND),
	)


def _pages() -> dict:
	found = mh.rows(
		PAGE,
		{},
		["name", "title", "slug", "is_active", "missionary"],
		order_by="is_active desc, modified desc",
		limit=5,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"pages",
		_("Gift pages"),
		rows=[
			mh.row(
				p.title or p.name,
				PAGE,
				p.name,
				meta=mh.join(f"/donate/{p.slug}" if p.slug else _("No link yet"), p.missionary),
				badge=_("Live") if p.is_active and p.slug else _("Off"),
				tone="green" if p.is_active and p.slug else "gray",
			)
			for p in found
		],
		empty=_("No gift pages yet."),
		more=mh.more(_("All gift pages"), PAGE),
	)


def get_attention() -> list:
	"""Requests, questions and articles still to answer or publish, for the people who write them."""
	rows = []
	if frappe.has_permission(FAQ, "write"):
		rows += [
			mh.attention(_("Help requests to answer"), HELP_REQUEST, {"status": "New"}, "life-buoy"),
			mh.attention(_("Questions not yet published"), FAQ, {"is_published": 0}, "eye-off"),
			mh.attention(
				_("Published questions with no answer"),
				FAQ,
				{"is_published": 1, "answer": ["is", "not set"]},
				"message-circle-question-mark",
			),
		]
	if mh.can_read(ARTICLE) and frappe.has_permission(ARTICLE, "write"):
		rows.append(mh.attention(_("Articles not yet published"), ARTICLE, {"published": 0}, "file-pen"))
	return rows


def _help_requests() -> dict:
	"""What people asked the office, newest first: a missionary's own requests, or everyone's for admins."""
	found = mh.rows(
		HELP_REQUEST,
		{"status": ["!=", "Closed"]},
		["name", "question", "about", "status", "asked_by", "asked_on"],
		order_by="asked_on desc",
		limit=5,
	)
	names = mh.titles("User", "full_name", [r.asked_by for r in found])
	return mh.section(
		"list",
		"help_requests",
		_("Help requests"),
		area="full",
		rows=[
			mh.row(
				r.question,
				HELP_REQUEST,
				r.name,
				meta=mh.join(names.get(r.asked_by, r.asked_by), _(r.about) if r.about else ""),
				badge=r.status,
				tone=HELP_TONE.get(r.status),
				date=mh.iso(r.asked_on),
			)
			for r in found
		],
		empty=_("No open help requests. Ask the office when the questions below do not cover it."),
		more=mh.more(_("All help requests"), HELP_REQUEST),
	)


def _faq() -> dict:
	faqs = mh.rows(
		FAQ,
		{"is_published": 1},
		["name", "question", "answer", "category", "sort_order"],
		order_by="sort_order asc, creation asc",
	)
	return mh.section(
		"faq",
		"faq",
		_("Questions and answers"),
		area="full",
		rows=[
			{
				"name": f.name,
				"doctype": FAQ,
				"question": f.question,
				"answer": f.answer or "",
				"text": mh.excerpt(f.answer, 2000),
				"category": f.category,
			}
			for f in faqs
			if f.question
		],
		empty=_("No questions are published yet."),
	)


def _articles() -> dict:
	found = mh.rows(
		ARTICLE,
		{"published": 1},
		["name", "title", "category", "level", "modified"],
		order_by="modified desc",
		limit=8,
	)
	return mh.section(
		"list",
		"articles",
		_("How-to articles"),
		area="full",
		rows=[
			mh.row(
				a.title,
				ARTICLE,
				a.name,
				meta=mh.join(a.category, _(a.level) if a.level else ""),
				date=mh.iso(a.modified),
			)
			for a in found
		],
		empty=_("No how-to articles are published yet."),
		more=mh.more(_("All articles"), ARTICLE),
	)
