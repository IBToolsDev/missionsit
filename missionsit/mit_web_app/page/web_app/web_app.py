# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Web App home, read by the shared module home island.

It answers three questions for whoever runs the public site at /missions: what visitors can do
there (the switches in Web App Settings), what is published on it, and what is missing before it looks
complete. Then what comes in through it: gifts, applications, messages and subscribers, and which short
links people follow.
"""

import frappe
from frappe import _
from frappe.email.doctype.email_account.email_account import EmailAccount

from missionsit import module_home as mh
from missionsit.api.web import _active_campaigns, _donation_pages
from missionsit.missionary_scope import missionary_for, reach_filters
from missionsit.mit_marketplace.permissions import is_member_only
from missionsit.mit_stewardship.online_giving import get_stripe_account
from missionsit.mit_web_app.doctype.mit_web_app_campaign.mit_web_app_campaign import get_path

SETTINGS = "Mit Configs Web App Settings"
PROFILE = "Mit Web App Missionary Profile Page"
CAMPAIGN = "Mit Web App Campaign"
MISSIONARY = "Mit Directory Missionaries"
DONATION = "Mit Stewardship Donation"
GIFT_PAGE = "Mit Stewardship Donation Page"
TRIP = "Mit Trips"
APPLICATION = "Mit Trips Application"
PRAYER = "Mit Prayer Request"
LISTING = "Mit Marketplace Listing"
MESSAGE = "Mit Web App Contact Message"
ENDORSEMENT = "Mit Web App Endorsement"
MATCH = "Mit Web App Campaign Match"
SUBSCRIPTION = "Mit Web App Subscription"
STORY = "Mit Web App Story"
GALLERY = "Mit Web App Gallery"
PAGE = "Mit Web App Page"
SHORT_LINK = "Mit Web App Short Link"
MESSAGE_TONE = {"New": "accent", "Replied": "green", "Closed": "gray"}
SWITCH_API = "missionsit.mit_web_app.page.web_app.web_app.set_switch"

URL = "/missions"

# Web App Settings field: (label, what switching it on lets visitors do)
SWITCHES = {
	"enable_signups": ("Member signups", "Visitors can make an account and use the member portal."),
	"enable_donations": ("Online giving", "Gift pages and campaigns take gifts by card."),
	"enable_trip_applications": ("Trip applications", "Open trips take applications from the web app."),
	"enable_prayer_requests": (
		"Prayer requests",
		"Visitors can ask for prayer on the Prayer Wall. Each request waits for review.",
	),
	"enable_marketplace_posts": (
		"Marketplace posts",
		"Visitors can post a free resource for missionaries. Each post waits for review.",
	),
	"enable_contact_form": ("Contact form", "Visitors can send a message to the mission or to a missionary."),
	"enable_subscriptions": (
		"Update signups",
		"Visitors can ask for a missionary's updates. Each signup is confirmed by email.",
	),
}

APPLICATION_TONE = {
	"Submitted": "accent",
	"Under Review": "orange",
	"Accepted": "green",
	"Rejected": "gray",
	"Waitlist": "gray",
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	portal = frappe.get_doc(SETTINGS)
	missing = get_missing_setup()
	on = [label for field, (label, _hint) in SWITCHES.items() if portal.get(field) and field not in missing]
	address = frappe.utils.get_url(URL)
	today = frappe.utils.today()
	upcoming = {"status": ["in", ["Planning", "Open", "Full"]], "start_date": [">=", today]}
	missionaries = mh.count(MISSIONARY, reach_filters())

	if on:
		headline = _("The web app is live, with {0} on.").format(_join([_(label).lower() for label in on]))
	else:
		headline = _("The web app is up, but visitors can only look. Switch on what they can do.")

	return mh.home(
		module="web-app",
		title=_("Web App"),
		icon="globe",
		sidebar="Web App",
		lede=_(
			"{0} is where people meet the missions: missionaries, stories, trips and giving, at {1}."
		).format(
			frappe.utils.escape_html(portal.portal_title or _("The web app")),
			f'<a href="{URL}" target="_blank" rel="noopener">{frappe.utils.escape_html(address)}</a>',
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Missionary profiles"),
				mh.count(PROFILE, _published_profiles()),
				PROFILE,
				_published_profiles(),
				hint=mh.plural(missionaries, _("of 1 missionary"), _("of {0} missionaries"))
				if missionaries
				else None,
			),
			mh.stat(
				_("Active campaigns"),
				mh.count(CAMPAIGN, {"status": "Active"}),
				CAMPAIGN,
				{"status": "Active"},
				hint=_("raising toward a goal"),
			),
			mh.stat(
				_("Upcoming trips"), mh.count(TRIP, upcoming), TRIP, upcoming, hint=_("shown in the web app")
			),
			mh.stat(
				_("Subscribers"),
				mh.count(SUBSCRIPTION, {"status": "Confirmed"}),
				SUBSCRIPTION,
				{"status": "Confirmed"},
				hint=_("confirmed, getting updates"),
			),
			mh.stat(
				_("Published stories"),
				mh.count(STORY, {"is_published": 1}),
				STORY,
				{"is_published": 1},
				hint=_("shown on missionary profiles"),
			),
		],
		actions=[
			mh.link_action(_("Open the web app"), URL, "external-link", primary=True),
			mh.copy_action(_("Copy link"), address),
			mh.action(_("New campaign"), CAMPAIGN, "megaphone"),
		],
		attention_rows=get_attention(),
		sections=[
			_switches(portal, missing),
			_giving(),
			_applications(),
			_published(),
			_messages(),
			_gifts(),
			_short_links(),
			_trend(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Web App, for this home and the Overview."""
	return [
		_without_profile(),
		mh.attention(
			_("Published profiles without a photo"),
			PROFILE,
			{**_published_profiles(), "profile_image": ["is", "not set"]},
			"image-off",
		)
		if frappe.has_permission(PROFILE, "write")
		else None,
		mh.attention(
			_("Active gift pages without a link"),
			GIFT_PAGE,
			{"is_active": 1, "slug": ["is", "not set"]},
			"link-2-off",
		),
		mh.attention(
			_("Open trips without a description"),
			TRIP,
			{"status": "Open", "description": ["is", "not set"]},
			"file-pen",
		),
		mh.attention(
			_("Trip applications to review"),
			APPLICATION,
			{"status": ["in", ["Submitted", "Under Review"]]},
			"file-check",
		),
		mh.attention(
			_("Prayer requests to review for the wall"),
			PRAYER,
			{"wall_status": "Waiting for review"},
			"hand-heart",
		),
		# A member reads their own post that waits, and only an admin reviews it.
		None
		if is_member_only(frappe.session.user)
		else mh.attention(
			_("Marketplace posts to review"),
			LISTING,
			{"status": "Pending Review"},
			"store",
		),
		mh.attention(_("Contact messages to answer"), MESSAGE, {"status": "New", "is_spam": 0}, "mail"),
		mh.attention(_("Endorsements to approve"), ENDORSEMENT, {"status": "Received"}, "quote"),
		mh.attention(
			_("Stories waiting for the people in them to agree"),
			STORY,
			{"is_published": 0, "has_consent": 0},
			"book-open",
		),
		mh.attention(
			_("Active campaigns past their end date"),
			CAMPAIGN,
			{"status": "Active", "end_date": mh.before(mh.today())},
			"calendar-x",
		),
		mh.attention(_("Campaign matches met and not yet paid"), MATCH, {"status": "Met"}, "badge-check"),
	]


@frappe.whitelist(methods=["POST"])
def set_switch(field: str, on: int | str | bool) -> dict:
	"""Turn one of the Web App Settings switches on or off, as the reader."""
	if field not in SWITCHES:
		frappe.throw(_("{0} is not a web app switch.").format(field))
	portal = frappe.get_doc(SETTINGS)
	portal.check_permission("write")
	portal.set(field, 1 if frappe.utils.cint(on) else 0)
	portal.save()
	return {"field": field, "on": bool(portal.get(field))}


def _join(labels: list[str]) -> str:
	"""The labels as a phrase: one, "one and two", or "one, two and three"."""
	if len(labels) < 2:
		return "".join(labels)
	return _("{0} and {1}").format(", ".join(labels[:-1]), labels[-1])


def _published_profiles() -> dict:
	"""The filter for published profile pages. Everyone lists them all, but a Missionary looks after one."""
	own = missionary_for(frappe.session.user)
	return {"is_published": 1} if own is None else {"is_published": 1, "missionary": own}


def _without_profile() -> dict | None:
	"""Missionaries with no published profile page, so they do not show on the web app."""
	if not mh.can_read(MISSIONARY) or not mh.can_read(PROFILE):
		return None
	profiled = {r.missionary for r in mh.rows(PROFILE, {"is_published": 1}, ["name", "missionary"])}
	missing = [r.name for r in mh.rows(MISSIONARY, reach_filters(), ["name"]) if r.name not in profiled]
	return {
		"label": _("Missionaries without a published profile"),
		"doctype": MISSIONARY,
		"filters": {"name": ["in", missing]} if missing else {},
		"icon": "user-round-x",
		"count": len(missing),
	}


def get_missing_setup() -> dict[str, str]:
	"""What to set up first, for each switch that does nothing until then."""
	missing = {}
	if not EmailAccount.find_default_outgoing():
		missing["enable_subscriptions"] = _(
			"Set up an outgoing Email Account first. Each signup is confirmed by email."
		)
	if not get_stripe_account():
		missing["enable_donations"] = _(
			"Set up Stripe first, in Web App Settings. Until then nobody can give online."
		)
	return missing


def _switches(portal, missing: dict[str, str]) -> dict:
	can_edit = bool(frappe.has_permission(SETTINGS, "write"))
	hints = {field: _(hint) for field, (_label, hint) in SWITCHES.items()} | missing
	return mh.section(
		"switches",
		"switches",
		_("What visitors can do"),
		rows=[
			{"field": field, "label": _(label), "hint": hints[field], "on": bool(portal.get(field))}
			for field, (label, _hint) in SWITCHES.items()
		],
		method=SWITCH_API,
		can_edit=can_edit,
		note=None if can_edit else _("Only people who can edit Web App Settings can change these."),
		card=True,
	)


def _giving() -> dict:
	"""Each live gift page and active campaign, with what has come in against its goal. The web API
	helpers return plain dicts, so their fields are read with get. A campaign carries no currency
	of its own, because its amounts are in the site's currency."""
	site_currency = frappe.db.get_default("currency")
	rows = [
		{
			"title": p.get("title"),
			"doctype": GIFT_PAGE,
			"name": p.get("name"),
			"meta": mh.join(
				_("Gift page for {0}").format(p.get("missionary_name"))
				if p.get("missionary_name")
				else _("Gift page"),
				f"/donate/{p.get('slug')}",
			),
			"value": p.get("raised") or 0,
			"target": p.get("goal_amount") or 0,
			"currency": p.get("currency") or site_currency,
		}
		for p in _donation_pages(limit=4)
	] + [
		{
			"title": c.get("campaign_name"),
			"doctype": CAMPAIGN,
			"name": c.get("name"),
			"meta": mh.join(
				_("{0} campaign").format(_(c.get("campaign_type")))
				if c.get("campaign_type")
				else _("Campaign"),
				c.get("missionary_name"),
				_("ends {0}").format(frappe.utils.formatdate(c.get("end_date"), "d MMM"))
				if c.get("end_date")
				else "",
				get_path(c.get("name")),
			),
			"value": c.get("amount_raised") or 0,
			"target": c.get("goal_amount") or 0,
			"currency": site_currency,
		}
		for c in _active_campaigns(limit=4)
	]
	return mh.section(
		"progress",
		"giving",
		_("Giving on the web app"),
		money=True,
		rows=rows,
		empty=_("No gift pages or campaigns are live. Make a gift page active to show it on the web app."),
		more=mh.more(_("All gift pages"), GIFT_PAGE, {"is_active": 1}),
	)


def _applications() -> dict:
	found = mh.rows(
		APPLICATION,
		{},
		["name", "applicant_name", "trip", "status", "application_date"],
		order_by="application_date desc, creation desc",
		limit=5,
	)
	return mh.section(
		"list",
		"applications",
		_("Trip applications"),
		area="side",
		rows=[
			mh.row(
				r.applicant_name,
				APPLICATION,
				r.name,
				meta=r.trip,
				badge=r.status,
				tone=APPLICATION_TONE.get(r.status),
				date=mh.iso(r.application_date),
			)
			for r in found
		],
		empty=_("No applications yet."),
		more=mh.more(_("All applications"), APPLICATION),
	)


def _published() -> dict:
	"""The stories, galleries and pages published lately, newest first, each with its web address. A story or a
	gallery has none until its missionary has a published profile."""
	shown = {r.missionary for r in mh.rows(PROFILE, {"is_published": 1}, ["missionary"])}
	waiting = _("waits for a published profile")

	def address(record, path: str) -> str:
		return f"{path}/{record.name}" if record.missionary in shown else waiting

	found = [
		mh.row(
			r.story_title,
			STORY,
			r.name,
			meta=mh.join(_("Story"), address(r, "/missions/stories")),
			date=mh.iso(r.story_date),
		)
		for r in mh.rows(
			STORY, {"is_published": 1}, ["name", "story_title", "story_date", "missionary"], limit=5
		)
	]
	found += [
		mh.row(
			r.gallery_title,
			GALLERY,
			r.name,
			meta=mh.join(
				mh.plural(r.photo_count or 0, _("1 photo"), _("{0} photos")),
				address(r, "/missions/galleries"),
			),
			date=mh.iso(r.gallery_date),
		)
		for r in mh.rows(
			GALLERY,
			{"is_published": 1},
			["name", "gallery_title", "gallery_date", "photo_count", "missionary"],
			limit=5,
		)
	]
	found += [
		mh.row(r.page_title, PAGE, r.name, meta=f"/missions/{r.route}", date=mh.iso(r.published_on))
		for r in mh.rows(PAGE, {"is_published": 1}, ["name", "page_title", "route", "published_on"], limit=5)
	]
	found.sort(key=lambda r: r.get("date") or "", reverse=True)
	return mh.section(
		"list",
		"published",
		_("Published lately"),
		reads=(STORY, GALLERY, PAGE),
		rows=found[:6],
		empty=_("Nothing published yet. Add a story, a gallery or a page."),
		more=mh.more(_("All stories"), STORY, {"is_published": 1}),
	)


def _messages() -> dict:
	found = mh.rows(
		MESSAGE,
		{"is_spam": 0},
		["name", "sender_name", "subject", "status", "received_on", "missionary"],
		order_by="received_on desc",
		limit=5,
	)
	names = mh.titles(*mh.PERSON_LINKS["missionary"], [m.missionary for m in found])
	return mh.section(
		"list",
		"messages",
		_("Contact messages"),
		area="side",
		rows=[
			mh.row(
				m.sender_name,
				MESSAGE,
				m.name,
				meta=mh.join(m.subject, names.get(m.missionary, "") if m.missionary else _("To the mission")),
				badge=m.status,
				tone=MESSAGE_TONE.get(m.status),
				date=mh.iso(m.received_on),
			)
			for m in found
		],
		empty=_("No messages yet."),
		more=mh.more(_("All messages"), MESSAGE, {"is_spam": 0}),
	)


def _short_links() -> dict:
	"""The short links followed most, for prayer cards and slides."""
	found = mh.rows(
		SHORT_LINK, {"is_active": 1}, ["name", "clicks", "target"], order_by="clicks desc", limit=6
	)
	return mh.section(
		"bars",
		"short-links",
		_("Short links followed"),
		area="side",
		reads=SHORT_LINK,
		rows=[
			{
				"label": f"/go/{r.name}",
				"value": r.clicks or 0,
				"doctype": SHORT_LINK,
				"filters": {"name": r.name},
			}
			for r in found
		],
		total_label=_("clicks on active short links"),
		empty=_("No short links yet. Make one for a prayer card or a slide."),
		card=True,
	)


def _gifts() -> dict:
	found = mh.rows(
		DONATION,
		{"donation_page": ["is", "set"]},
		["name", "supporter", "amount", "currency", "donation_date", "donation_page"],
		order_by="donation_date desc, creation desc",
		limit=5,
	)
	mh.with_names(found, "supporter")
	pages = mh.titles(GIFT_PAGE, "title", [g.donation_page for g in found])
	return mh.section(
		"list",
		"gifts",
		_("Online gifts"),
		area="side",
		rows=[
			mh.row(
				g.supporter or _("Anonymous"),
				DONATION,
				g.name,
				meta=pages.get(g.donation_page),
				amount=g.amount or 0,
				currency=g.currency,
				date=mh.iso(g.donation_date),
			)
			for g in found
		],
		empty=_("No gifts through the web app yet."),
		more=mh.more(_("All online gifts"), DONATION, {"donation_page": ["is", "set"]}),
	)


def _trend() -> dict:
	months = mh.month_keys()
	gifts = mh.rows(
		DONATION,
		{"donation_page": ["is", "set"], "donation_date": [">=", months[0]]},
		["name", "donation_date", "amount", "currency"],
	)
	counted, currency, left_out = mh.in_one_currency(gifts)
	return mh.section(
		"chart",
		"trend",
		_("Given online each month"),
		area="full",
		reads=DONATION,
		labels=mh.month_labels(months),
		values=mh.by_month(counted, "donation_date", months, lambda g: g.amount or 0),
		type="bar",
		money=True,
		currency=currency,
		note=mh.left_out_text(left_out),
		total_label=_("given through the web app in the last 12 months"),
		empty=_("No gifts through the web app in the last 12 months."),
	)
