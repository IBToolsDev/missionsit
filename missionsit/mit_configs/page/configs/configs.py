# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Configs home, read by the shared module home island.

A first-run checklist that ticks itself off as the site is set up, then the shared settings a
missions office keeps: partnership stages, funds and gift pages.
"""

import frappe
from frappe import _

from missionsit import module_home as mh

MISSIONARY = "Mit Directory Missionaries"
SUPPORTER = "Mit Contacts Supporter"
STAGE = "Mit Deputation Partnership Stage"
FUND = "Mit Stewardship Fund"
PAGE = "Mit Stewardship Donation Page"
SETTINGS = "Mit Configs Web App Settings"
GATEWAY = "Payment Gateway Account"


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
		lede=_("The settings every module shares, and a checklist that ticks itself off as you set up."),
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
			mh.action(_("New partnership stage"), STAGE, "layers"),
			mh.action(_("New gift page"), PAGE, "globe"),
		],
		sections=[
			mh.section("checklist", "setup", _("First-run checklist"), rows=steps),
			_stages(),
			_funds(),
			_pages(),
		],
	)


def _exists(doctype: str, filters: dict | None = None) -> bool:
	"""Whether any record matches. A setup step is about the site, not about what the reader may
	open, so this reads past permissions and gives only yes or no."""
	if not frappe.db.exists("DocType", doctype):
		return False
	return bool(frappe.db.exists(doctype, filters or {}))


def _checklist() -> list[dict]:
	has_gateway_app = bool(frappe.db.exists("DocType", GATEWAY))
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
				"An active page with a link shares <code>/donate/&lt;link&gt;</code> for online giving."
			),
			"done": _exists(PAGE, {"is_active": 1, "slug": ["is", "set"]}),
			"doctype": PAGE,
		},
		{
			"label": _("Connect Stripe for online gifts"),
			"hint": _("Add a Payment Gateway Account for Stripe and make it the default.")
			if has_gateway_app
			else _("Install the <b>payments</b> app, then add a Payment Gateway Account for Stripe."),
			"done": _exists(GATEWAY, {"payment_gateway": ["like", "%Stripe%"]}) if has_gateway_app else False,
			"doctype": GATEWAY if has_gateway_app else None,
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
		limit=6,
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
