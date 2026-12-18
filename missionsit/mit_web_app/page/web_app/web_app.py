# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Web App home, read by the shared module home island.

It answers three questions for whoever runs the public site at /missions: what visitors can do
there (the portal's switches), what is published on it, and what is missing before it looks
complete. Then the giving, applications and gifts that come in through it.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.api.web import _active_campaigns, _donation_pages

PORTAL = "Mit Web App Portal"
PROFILE = "Mit Web App Missionary Profile Page"
CAMPAIGN = "Mit Web App Campaign"
MISSIONARY = "Mit Directory Missionaries"
DONATION = "Mit Stewardship Donation"
GIFT_PAGE = "Mit Stewardship Donation Page"
TRIP = "Mit Trips"
APPLICATION = "Mit Trips Application"
PRAYER = "Mit Prayer Request"
LISTING = "Mit Marketplace Listing"
SWITCH_API = "missionsit.mit_web_app.page.web_app.web_app.set_switch"

URL = "/missions"

# Portal field: (label, what switching it on lets visitors do)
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
	portal = frappe.get_cached_doc(PORTAL)
	on = [label for field, (label, _hint) in SWITCHES.items() if portal.get(field)]
	address = frappe.utils.get_url(URL)
	today = frappe.utils.today()
	upcoming = {"status": ["in", ["Planning", "Open", "Full"]], "start_date": [">=", today]}
	profiles = mh.count(PROFILE, {"is_published": 1})
	missionaries = mh.count(MISSIONARY)

	if on:
		headline = _("The web app is live, with {0} on.").format(_join([_(label).lower() for label in on]))
	else:
		headline = _("The web app is up, but visitors can only look. Switch on what they can do.")

	return mh.home(
		module="web-app",
		title=_("Web App"),
		icon="globe",
		sidebar="Web App",
		lede=_("{0} is where people meet the missions: missionaries, trips and giving, at {1}.").format(
			frappe.utils.escape_html(portal.portal_title or _("The web app")),
			f'<a href="{URL}" target="_blank" rel="noopener">{frappe.utils.escape_html(address)}</a>',
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Missionary profiles"),
				profiles,
				PROFILE,
				{"is_published": 1},
				hint=_("of {0} missionaries").format(missionaries) if missionaries else None,
			),
			mh.stat(
				_("Live gift pages"),
				mh.count(GIFT_PAGE, {"is_active": 1, "slug": ["is", "set"]}),
				GIFT_PAGE,
				{"is_active": 1, "slug": ["is", "set"]},
				hint=_("taking gifts online"),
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
				_("Trip applications"),
				mh.count(APPLICATION, {"status": "Submitted"}),
				APPLICATION,
				{"status": "Submitted"},
				hint=_("waiting for an answer"),
			),
		],
		actions=[
			mh.link_action(_("Open the web app"), URL, "external-link", primary=True),
			mh.copy_action(_("Copy link"), address),
			mh.action(_("New campaign"), CAMPAIGN, "megaphone"),
		],
		attention_rows=[
			_without_profile(),
			mh.attention(
				_("Published profiles without a photo"),
				PROFILE,
				{"is_published": 1, "profile_image": ["is", "not set"]},
				"image-off",
			),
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
			mh.attention(
				_("Marketplace posts to review"),
				LISTING,
				{"status": "Pending Review"},
				"store",
			),
		],
		sections=[
			_switches(portal),
			_giving(),
			_applications(),
			_gifts(),
			_trend(),
		],
	)


@frappe.whitelist(methods=["POST"])
def set_switch(field: str, on: int | str | bool) -> dict:
	"""Turn one of the portal's switches on or off, as the reader."""
	if field not in SWITCHES:
		frappe.throw(_("{0} is not a web app switch.").format(field))
	portal = frappe.get_doc(PORTAL)
	portal.check_permission("write")
	portal.set(field, 1 if frappe.utils.cint(on) else 0)
	portal.save()
	return {"field": field, "on": bool(portal.get(field))}


def _join(labels: list[str]) -> str:
	"""The labels as a phrase: one, "one and two", or "one, two and three"."""
	if len(labels) < 2:
		return "".join(labels)
	return _("{0} and {1}").format(", ".join(labels[:-1]), labels[-1])


def _without_profile() -> dict | None:
	"""Missionaries with no published profile page, so they do not show on the web app."""
	if not mh.can_read(MISSIONARY) or not mh.can_read(PROFILE):
		return None
	profiled = {r.missionary for r in mh.rows(PROFILE, {"is_published": 1}, ["name", "missionary"])}
	missing = [r.name for r in mh.rows(MISSIONARY, {}, ["name"]) if r.name not in profiled]
	return {
		"label": _("Missionaries without a published profile"),
		"doctype": MISSIONARY,
		"filters": {"name": ["in", missing]} if missing else {},
		"icon": "user-round-x",
		"count": len(missing),
	}


def _switches(portal) -> dict:
	can_edit = bool(frappe.has_permission(PORTAL, "write"))
	return mh.section(
		"switches",
		"switches",
		_("What visitors can do"),
		rows=[
			{"field": field, "label": _(label), "hint": _(hint), "on": bool(portal.get(field))}
			for field, (label, hint) in SWITCHES.items()
		],
		method=SWITCH_API,
		can_edit=can_edit,
		note=None if can_edit else _("Only people who can edit the portal settings can change these."),
		card=True,
	)


def _giving() -> dict:
	"""Each live gift page and active campaign, with what has come in against its goal. The web API
	helpers return plain dicts, so their fields are read with get. A campaign carries no currency
	of its own, so its amounts take the gift pages' currency when they share one."""
	pages = _donation_pages(limit=4)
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
			"currency": p.get("currency"),
		}
		for p in pages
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
			),
			"value": c.get("amount_raised") or 0,
			"target": c.get("goal_amount") or 0,
		}
		for c in _active_campaigns(limit=4)
	]
	return mh.section(
		"progress",
		"giving",
		_("Giving on the web app"),
		money=True,
		currency=mh.one_currency(pages),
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


def _gifts() -> dict:
	found = mh.rows(
		DONATION,
		{"donation_page": ["is", "set"]},
		["name", "supporter", "amount", "currency", "donation_date", "donation_page"],
		order_by="donation_date desc, creation desc",
		limit=5,
	)
	mh.with_names(found, "supporter")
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
				meta=g.donation_page,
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
	return mh.section(
		"chart",
		"trend",
		_("Given online each month"),
		area="full",
		labels=mh.month_labels(months),
		values=mh.by_month(gifts, "donation_date", months, lambda g: g.amount or 0),
		type="bar",
		money=True,
		currency=mh.one_currency(gifts),
		total_label=_("given through the web app in the last 12 months"),
		empty=_("No gifts through the web app in the last 12 months."),
	)
