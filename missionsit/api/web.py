# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Read endpoints for the public web app at /missions.

Everything a guest can call returns only what is meant to be public: published missionary
profiles with their published stories, galleries and approved endorsements, active donation pages
and campaigns, trips that are planned or open, prayer requests set to show on the Prayer Wall, and
active Marketplace listings. Each reads with
`frappe.get_all` and an explicit field list, so a field added to a DocType later never leaks
by accident. A listing's contact details are the one thing a guest does not get: they go to
signed-in missionaries, churches, agencies and admins only. The member portal needs a signed-in user
and shows only that user's own records, matched by email.

Visitors can also send things in: churches for the directory, prayer requests, and free
resources for the Marketplace. Each waits for review before anyone else sees it.
"""

import html
import re

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils.html_utils import sanitize_html

from missionsit import module_home as mh
from missionsit.countries import find_country, get_countries
from missionsit.missionary_scope import PUBLIC_CHURCH
from missionsit.mit_configs.doctype.mit_configs_web_app_settings.mit_configs_web_app_settings import (
	is_signup_open,
)
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_stewardship.online_giving import get_closed_reason
from missionsit.mit_trips.doctype.mit_trips.mit_trips import takes_applications
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked
from missionsit.mit_web_app.doctype.mit_web_app_missionary_profile_page.mit_web_app_missionary_profile_page import (
	get_slug,
)
from missionsit.mit_web_app.doctype.mit_web_app_page.mit_web_app_page import is_safe_link
from missionsit.setup.church_directory import take_bad_contacts

UPCOMING_TRIP_STATUSES = ("Planning", "Open", "Full")

PRAYER = "Mit Prayer Request"
PRAYER_LOG = "Mit Prayer Log"
PRAISE = "Mit Prayer Praise Report"
# "Prayed this week" on the wall counts the prayers logged in this many days.
PRAYED_WEEK_DAYS = 7
LISTING = "Mit Marketplace Listing"
PAGE = "Mit Web App Page"
MENU_LINK = "Mit Web App Menu Link"
ANNOUNCEMENT = "Mit Web App Announcement"
STORY = "Mit Web App Story"
GALLERY = "Mit Web App Gallery"
GALLERY_PHOTO = "Mit Web App Gallery Photo"
ENDORSEMENT = "Mit Web App Endorsement"
CAMPAIGN = "Mit Web App Campaign"
CAMPAIGN_UPDATE = "Mit Web App Campaign Update"
CAMPAIGN_MATCH = "Mit Web App Campaign Match"
# A story is told only while the people in it agree.
TOLD = {"is_published": 1, "has_consent": 1}
# Answered prayer stays on the wall as long as these settings say, as a record of what God has done.
PRAYER_WALL = ModuleSettings("Mit Configs Prayer Wall Settings")
# Who sees how to reach the person offering a Marketplace listing.
CONTACT_ROLES = {"Missionary", "Missions Church User", "Agency User", "Organization Admin", "System Manager"}

# The church map's MapLibre style. OpenFreeMap needs no key; to use your own tile server, set
# "missions_map_style" in site_config.json to its style URL.
DEFAULT_MAP_STYLE = "https://tiles.openfreemap.org/styles/positron"


@frappe.whitelist(allow_guest=True)
def get_site() -> dict:
	"""Web App Settings, who is signed in, and a short count of the work."""
	portal = frappe.get_cached_doc("Mit Configs Web App Settings")
	profiles = _published_profiles()
	countries = {p["field_country"] for p in profiles if p.get("field_country")}
	giving_closed = get_closed_reason()
	return {
		"title": portal.portal_title or _("Missions"),
		"welcome": portal.welcome_message or "",
		"footer": portal.footer_text or "",
		"currency": frappe.db.get_default("currency") or "",
		"enable_signups": is_signup_open(),
		"enable_donations": not giving_closed,
		"giving_closed": giving_closed or "",
		"enable_trip_applications": bool(portal.enable_trip_applications),
		"enable_prayer_requests": _portal_on("enable_prayer_requests"),
		"enable_marketplace_posts": _portal_on("enable_marketplace_posts"),
		"enable_contact_form": _portal_on("enable_contact_form"),
		"enable_subscriptions": _portal_on("enable_subscriptions"),
		"success_message": portal.success_message or "",
		"user": _session_user(),
		"map_style": frappe.conf.get("missions_map_style") or DEFAULT_MAP_STYLE,
		"counts": {
			"missionaries": len(profiles),
			"countries": len(countries),
			"trips": len(_upcoming_trips()),
		},
		"menu": _menu(),
		"announcements": _announcements(),
	}


def _menu() -> dict[str, list[dict]]:
	"""The links an admin added to the header and the footer, in their order. A link to a page that is not
	published is left out."""
	menu = {"header": [], "footer": []}
	names = frappe.get_all(
		MENU_LINK, filters={"is_active": 1}, order_by="position asc, creation asc", pluck="name"
	)
	for name in names:
		link = frappe.get_doc(MENU_LINK, name)
		url = link.target
		if url and is_safe_link(url):
			menu["footer" if link.location == "Footer" else "header"].append(
				{"label": link.label, "url": url, "new_tab": bool(link.open_in_new_tab)}
			)
	return menu


def _announcements() -> list[dict]:
	"""The banners for today, the newest first."""
	today = frappe.utils.today()
	rows = frappe.get_all(
		ANNOUNCEMENT,
		filters={"is_active": 1, "starts_on": ["<=", today]},
		or_filters=[["ends_on", "is", "not set"], ["ends_on", ">=", today]],
		fields=["name", "message", "tone", "link_label", "link_url"],
		order_by="starts_on desc, creation desc",
	)
	for row in rows:
		if not (row.link_url and is_safe_link(row.link_url)):
			row.link_url = None
	return rows


@frappe.whitelist(allow_guest=True)
def get_page(route: str) -> dict:
	"""One published page of the mission's own, by its web address."""
	page = frappe.db.get_value(
		PAGE,
		{"route": route, "is_published": 1},
		["page_title", "summary", "cover_image", "content"],
		as_dict=True,
	)
	if not page:
		frappe.throw(_("That page is not published."), frappe.DoesNotExistError)
	return {
		"title": page.page_title,
		"summary": page.summary,
		"image": _public_file(page.cover_image),
		"content": sanitize_html(page.content or "", always_sanitize=True),
	}


@frappe.whitelist(allow_guest=True)
def get_home() -> dict:
	"""The home page in one call: upcoming departures, missionaries, prayer, free resources,
	and ways to give."""
	praying = [r for r in _wall_requests() if not r["answered"]]
	return {
		"departures": _upcoming_trips(limit=8),
		"missionaries": _published_profiles(limit=6),
		"campaigns": _active_campaigns(limit=3),
		"pages": _donation_pages(limit=3),
		"prayers": praying[:3],
		"praying_count": len(praying),
		"listings": _listings(limit=3),
		"listing_count": _count(LISTING, {"status": "Active"}),
	}


@frappe.whitelist(allow_guest=True)
def get_missionaries() -> list[dict]:
	return _published_profiles()


@frappe.whitelist(allow_guest=True)
def get_missionary(slug: str) -> dict:
	"""One published profile by its route (or record name), with ways to give to that
	missionary, their upcoming trips, and what they and others tell of the work."""
	profile = next(
		(p for p in _published_profiles(with_bio=True) if slug in (p["slug"], p["name"])),
		None,
	)
	if not profile:
		frappe.throw(_("That missionary profile is not published."), frappe.DoesNotExistError)
	missionary = profile["missionary"]
	return {
		"profile": {**profile, "bio": sanitize_html(profile["bio"] or "", always_sanitize=True)},
		"pages": [p for p in _donation_pages() if p["missionary"] == missionary],
		"trips": [t for t in _upcoming_trips() if t["missionary"] == missionary],
		"prayers": _wall_requests(missionary=missionary),
		"stories": _stories(missionary),
		"galleries": _galleries(missionary=missionary),
		"endorsements": _endorsements(missionary),
	}


@frappe.whitelist(allow_guest=True)
def get_story(name: str) -> dict:
	"""One published story, with the published profile of the missionary who tells it."""
	story = frappe.db.get_value(
		STORY,
		{"name": name, **TOLD},
		["missionary", "story_title", "story_date", "summary", "cover_image", "story"],
		as_dict=True,
	)
	profile = _profile_link(story.missionary) if story else None
	if not profile:
		frappe.throw(_("That story is not published."), frappe.DoesNotExistError)
	return {
		"title": story.story_title,
		"date": story.story_date,
		"summary": story.summary,
		"image": _public_file(story.cover_image),
		"content": sanitize_html(story.story or "", always_sanitize=True),
		"profile": profile,
	}


@frappe.whitelist(allow_guest=True)
def get_gallery(name: str) -> dict:
	"""The photos of one published gallery, with the published profile of its missionary."""
	gallery = frappe.db.get_value(
		GALLERY,
		{"name": name, "is_published": 1},
		["missionary", "gallery_title", "gallery_date", "description"],
		as_dict=True,
	)
	profile = _profile_link(gallery.missionary) if gallery else None
	if not profile:
		frappe.throw(_("Those photos are not published."), frappe.DoesNotExistError)
	return {
		"title": gallery.gallery_title,
		"date": gallery.gallery_date,
		"description": gallery.description,
		"photos": _gallery_photos([name]).get(name, []),
		"profile": profile,
	}


@frappe.whitelist(allow_guest=True)
def get_trips() -> list[dict]:
	"""The upcoming trips, each with the galleries that are shown with it."""
	trips = _upcoming_trips(with_description=True)
	trip_of = dict(
		frappe.get_all(
			GALLERY,
			filters={"trip": ["in", [t["name"] for t in trips]]},
			fields=["name", "trip"],
			as_list=True,
		)
	)
	galleries = _galleries(name=["in", list(trip_of)])
	for trip in trips:
		trip["galleries"] = [g for g in galleries if trip_of[g["name"]] == trip["name"]]
	return trips


@frappe.whitelist(allow_guest=True)
def get_give() -> dict:
	"""Gift pages and campaigns, each with the missionary's published profile when there is
	one, so the page can show their photo and link to them."""
	profiles = {p["missionary"]: p for p in _published_profiles()}
	pages, campaigns = _donation_pages(), _active_campaigns()
	for row in pages + campaigns:
		profile = profiles.get(row["missionary"])
		row["profile"] = {"slug": profile["slug"], "image": profile["image"]} if profile else None
	return {"pages": pages, "campaigns": campaigns}


@frappe.whitelist(allow_guest=True)
def get_campaign(name: str) -> dict:
	"""One campaign at its own address: what it is for, how far it is, its news and its matches. It stays
	there after it has ended. A draft is not shown."""
	campaign = frappe.db.get_value(
		CAMPAIGN,
		{"name": name, "status": ["in", ["Active", "Completed", "Cancelled"]]},
		[
			"name",
			"campaign_name",
			"campaign_type",
			"status",
			"description",
			"goal_amount",
			"amount_raised",
			"end_date",
			"missionary",
		],
		as_dict=True,
	)
	if not campaign:
		frappe.throw(_("That campaign is not published."), frappe.DoesNotExistError)
	missionary = campaign.pop("missionary")
	is_active = campaign.pop("status") == "Active"
	has_ended = not is_active or bool(campaign.end_date and campaign.end_date < frappe.utils.getdate())
	return {
		**campaign,
		"description": sanitize_html(campaign.description or "", always_sanitize=True),
		"has_ended": has_ended,
		"profile": _profile_link(missionary),
		"gift_page": None if has_ended else _get_gift_page(missionary),
		"updates": _campaign_updates(campaign.name),
		"matches": _campaign_matches(campaign.name),
		"galleries": _galleries(campaign=campaign.name),
	}


# --- Prayer Wall -----------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True)
def get_prayer_wall() -> dict:
	"""Every request on the wall, the ones still being prayed for first, and the categories a
	visitor can choose from when they send one."""
	return {
		"requests": _wall_requests(),
		"praise": _wall_praise(),
		"categories": _options(PRAYER, "category"),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def pray_for(name: str) -> dict:
	"""Count one more prayer for a request on the wall. The page remembers which requests a
	visitor has prayed for, so a tap is counted once per browser; the rate limit stops a script
	from running the count up. Each prayer is logged, so the missionary sees when people prayed."""
	if frappe.db.get_value(PRAYER, name, "wall_status") != "Shown":
		frappe.throw(_("That prayer request is not on the Prayer Wall."), frappe.DoesNotExistError)
	user = frappe.session.user
	frappe.get_doc(
		{
			"doctype": PRAYER_LOG,
			"prayer_request": name,
			"source": "Prayer Wall",
			"user": None if user == "Guest" else user,
		}
	).insert(ignore_permissions=True)
	return {"name": name, "prayed": frappe.db.get_value(PRAYER, name, "prayed_count") or 0}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def submit_prayer_request(
	request_title,
	request_text=None,
	category=None,
	submitter_name=None,
	submitter_email=None,
	show_name=0,
	website_url=None,
) -> dict:
	"""Send a prayer request to the wall. It waits for review, and is shown only once someone on
	the team sets it to Shown. `website_url` is a honeypot, as on the church form, and what a blocked
	sender sends is dropped in the same way."""
	if website_url:
		return {"received": 0}
	if not _portal_on("enable_prayer_requests"):
		frappe.throw(_("The Prayer Wall is not taking requests right now."))

	title = _clean(request_title)
	if not title:
		frappe.throw(_("Say what we can pray for."))
	email = _clean(submitter_email)
	if email and not frappe.utils.validate_email_address(email):
		frappe.throw(_("{0} is not an email address.").format(email))
	if is_blocked(email):
		return {"received": 0}
	name = _clean(submitter_name)

	prayer = frappe.get_doc(
		{
			"doctype": PRAYER,
			# Empty and not missing: a missing one gets the user default of a signed-in missionary.
			"missionary": "",
			"request_title": title,
			"request_text": _clean(request_text, 2000),
			"category": category if category in _options(PRAYER, "category") else None,
			"status": "Active",
			"date_requested": frappe.utils.today(),
			"share_with_prayer_team": 0,
			"wall_status": "Waiting for review",
			"from_web": 1,
			"submitter_name": name,
			"submitter_email": email,
			"show_name": 1 if name and frappe.utils.cint(show_name) else 0,
		}
	)
	prayer.flags.from_web = True
	prayer.insert(ignore_permissions=True)
	return {"received": 1}


# --- Marketplace -----------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True)
def get_marketplace() -> dict:
	"""Active listings, newest first. How to reach the person offering each one is included
	only for signed-in missionaries, churches, agencies and admins; everyone else sees what is offered
	and where."""
	contacts = _can_see_contacts()
	return {
		"listings": _listings(with_contact=contacts),
		"types": _options(LISTING, "listing_type"),
		"can_see_contacts": contacts,
		"signed_in": frappe.session.user != "Guest",
	}


# Fields a visitor may fill in on a Marketplace post. Status, review and the map pin are set by
# the reviewer.
LISTING_FIELDS = (
	"listing_title",
	"offered_by",
	"city",
	"state_province",
	"country",
	"schedule",
	"contact_name",
	"phone",
	"email",
	"website",
)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def submit_listing(listing, submitter_name=None, submitter_email=None, website_url=None) -> dict:
	"""Post a free resource for missionaries. *listing* holds the LISTING_FIELDS plus
	listing_type and description. It waits in Pending Review and appears on the Marketplace
	once a reviewer makes it Active. `website_url` is a honeypot, as on the church form."""
	if website_url:
		return {"received": 0}
	if not _portal_on("enable_marketplace_posts"):
		frappe.throw(_("The Marketplace is not taking posts right now."))

	if isinstance(listing, str):
		listing = frappe.parse_json(listing)
	if not isinstance(listing, dict):
		frappe.throw(_("Say what you are offering."))
	values = {f: _clean(listing.get(f)) for f in LISTING_FIELDS}
	if not values["listing_title"]:
		frappe.throw(_("Say what you are offering."))
	listing_type = listing.get("listing_type")
	description = _clean(listing.get("description"), 2000)
	if not description:
		frappe.throw(_("Describe what you are offering, so a missionary knows whether it fits."))

	notes = []
	_look_up_country(values, notes, get_countries())
	if not (values["email"] or values["phone"] or values["website"]):
		frappe.throw(_("Add an email, a phone number or a website, so missionaries can reach you."))
	submitter_email = _clean(submitter_email)
	if submitter_email and not frappe.utils.validate_email_address(submitter_email):
		frappe.throw(_("{0} is not an email address.").format(submitter_email))
	if is_blocked(submitter_email) or is_blocked(values["email"]):
		return {"received": 0}
	# What cannot be saved as an email, phone or link, such as a number with an extension, goes to the
	# reviewer, as on the church form.
	for field, value in take_bad_contacts(values):
		notes.append(_("{0} given: {1}").format(field.title(), value))

	types = _options(LISTING, "listing_type")
	frappe.get_doc(
		{
			"doctype": LISTING,
			**values,
			"listing_type": listing_type if listing_type in types else "Other Resource",
			"description": description,
			"status": "Pending Review",
			"from_web": 1,
			"submitter_name": _clean(submitter_name) or values["contact_name"],
			"submitter_email": submitter_email or values["email"],
			"review_notes": "\n".join(notes) or None,
		}
	).insert(ignore_permissions=True)
	return {"received": 1}


@frappe.whitelist()
def get_portal() -> dict:
	"""The signed-in member's own giving and trip applications, matched by their email."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Sign in to see your member portal."), frappe.PermissionError)
	email = get_own_email()
	supporters = frappe.get_all("Mit Contacts Supporter", filters={"email": email}, pluck="name")

	donations, recurring, pledges = [], [], []
	if supporters:
		donations = frappe.get_all(
			"Mit Stewardship Donation",
			filters={"supporter": ["in", supporters]},
			fields=["name", "donation_date", "amount", "currency", "fund", "missionary"],
			order_by="donation_date desc",
			limit_page_length=50,
		)
		recurring = frappe.get_all(
			"Mit Stewardship Recurring Donation",
			filters={"supporter": ["in", supporters], "status": ["in", ["Active", "Paused"]]},
			fields=[
				"name",
				"amount",
				"currency",
				"frequency",
				"status",
				"next_payment_date",
				"missionary",
				"pledge",
				"stripe_account",
			],
		)
		# A gift and the pledge that it pays are one promise.
		paid = {row.pop("pledge") for row in recurring}
		for row in recurring:
			row.can_stop = bool(row.pop("stripe_account"))
		pledges = frappe.get_all(
			"Mit Stewardship Pledge",
			filters={"supporter": ["in", supporters], "status": ["in", ["Promised", "Giving", "Paused"]]},
			fields=["name", "amount", "currency", "frequency", "status", "missionary"],
		)
		pledges = [pledge for pledge in pledges if pledge.name not in paid]
	applications = frappe.get_all(
		"Mit Trips Application",
		filters={"email": email},
		fields=["name", "trip", "status", "application_date"],
		order_by="application_date desc",
	)

	names = _missionary_names([r.missionary for r in donations + recurring + pledges])
	for row in donations + recurring + pledges:
		row.missionary_name = names.get(row.missionary, row.missionary)
	funds = mh.titles("Mit Stewardship Fund", "fund_name", [r.fund for r in donations])
	for row in donations:
		row.fund = funds.get(row.fund)

	return {
		"user": _session_user(),
		"linked": bool(supporters),
		"given_this_year": _given_this_year(supporters),
		"donations": donations,
		"recurring": recurring,
		"pledges": pledges,
		"applications": applications,
	}


def get_own_email() -> str:
	"""The email of the signed-in member, which finds what is theirs."""
	return frappe.db.get_value("User", frappe.session.user, "email") or frappe.session.user


def _given_this_year(supporters: list[str]) -> list[dict]:
	"""What *supporters* gave since 1 January: one amount for each currency, the site's own first."""
	site_currency = frappe.db.get_default("currency") or ""
	totals = {}
	for gift in frappe.get_all(
		"Mit Stewardship Donation",
		filters={
			"supporter": ["in", supporters],
			"donation_date": [">=", frappe.utils.getdate().replace(month=1, day=1)],
		},
		fields=["amount", "currency"],
	):
		currency = gift.currency or site_currency
		totals[currency] = totals.get(currency, 0) + frappe.utils.flt(gift.amount)
	return [
		{"currency": currency, "amount": frappe.utils.flt(totals[currency], 2)}
		for currency in sorted(totals, key=lambda c: (c != site_currency, c))
	]


# Fields a visitor may fill in on a church submission. Everything else (status, review, the
# church it becomes) is set here or by the reviewer, never by the form.
SUBMISSION_FIELDS = (
	"church_name",
	"pastor_name",
	"affiliation",
	"address_line",
	"city",
	"state_province",
	"postal_code",
	"country",
	"phone",
	"email",
	"website",
	"service_times",
	"language",
)
DIRECTORY = ModuleSettings("Mit Configs Directory Settings")


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def submit_churches(churches, submitter_name=None, submitter_email=None, website_url=None) -> dict:
	"""Add one church, or a list of them, to the directory's review queue. No sign-in needed.

	Each church becomes a Church Submission in Pending Review; nothing reaches the directory
	until a reviewer approves it. `website_url` is a honeypot: the form hides it from people, so
	a value there means a bot filled the form, and the request is accepted and dropped.
	"""
	if website_url:
		return {"received": 0}

	if isinstance(churches, str):
		churches = frappe.parse_json(churches)
	if not isinstance(churches, list) or not churches:
		frappe.throw(_("Add at least one church."))
	if len(churches) > DIRECTORY.max_churches_per_submission:
		frappe.throw(
			_("Send at most {0} churches at a time. Split the list and send the rest after.").format(
				DIRECTORY.max_churches_per_submission
			)
		)
	if submitter_email and not frappe.utils.validate_email_address(submitter_email):
		frappe.throw(_("{0} is not an email address.").format(submitter_email))
	if is_blocked(submitter_email):
		return {"received": 0}

	source = "List Upload" if len(churches) > 1 else "Single Submission"
	batch = frappe.generate_hash(length=10) if len(churches) > 1 else None
	countries = get_countries()
	received = 0
	for row in churches:
		if not isinstance(row, dict):
			continue
		values = {f: (str(row.get(f) or "").strip()[:140] or None) for f in SUBMISSION_FIELDS}
		if not values["church_name"]:
			continue
		notes = []
		_look_up_country(values, notes, countries)
		for field, value in take_bad_contacts(values):
			notes.append(_("{0} given: {1}").format(field.title(), value))
		frappe.get_doc(
			{
				"doctype": "Mit Directory Church Submission",
				**values,
				"status": "Pending Review",
				"source": source,
				"submission_batch": batch,
				"submitter_name": (submitter_name or "").strip()[:140] or None,
				"submitter_email": submitter_email or None,
				"review_notes": "\n".join(notes) or None,
			}
		).insert(ignore_permissions=True)
		received += 1

	if not received:
		frappe.throw(_("Every church needs a name."))
	return {"received": received}


# --- Helpers ---------------------------------------------------------------------------------


def _look_up_country(values: dict, notes: list[str], countries: dict[str, str]) -> None:
	"""Set the Country record that the visitor's text names. A name that is not known goes to *notes* for
	the reviewer."""
	country = find_country(values["country"], countries)
	if values["country"] and not country:
		notes.append(_("Country given: {0}").format(values["country"]))
	# "" and not None: Frappe fills None with the site's own country.
	values["country"] = country or ""


def _session_user() -> dict | None:
	user = frappe.session.user
	if user == "Guest":
		return None
	info = frappe.db.get_value(
		"User", user, ["full_name", "first_name", "user_image", "user_type"], as_dict=True
	)
	return {
		"name": user,
		"full_name": info.full_name or user,
		"first_name": info.first_name or (info.full_name or user).split(" ")[0],
		"image": info.user_image,
		"is_desk_user": info.user_type == "System User",
	}


def _missionary_names(names: list[str]) -> dict[str, str]:
	names = [n for n in set(names) if n]
	if not names:
		return {}
	return dict(
		frappe.get_all(
			"Mit Directory Missionaries",
			filters={"name": ["in", names]},
			fields=["name", "missionary_name"],
			as_list=True,
		)
	)


def _public_file(url: str | None) -> str | None:
	"""Only files anyone may load. A private attachment would show as a broken image."""
	return url if url and url.startswith(("/files/", "/assets/")) else None


def _portal_on(field: str) -> bool:
	"""Whether one of the portal's switches is on. Read from the cached document, which falls
	back to the DocType's defaults on a site that has never saved its portal settings."""
	return bool(frappe.get_cached_doc("Mit Configs Web App Settings").get(field))


def _clean(value, limit: int = 140) -> str | None:
	"""A visitor's value as trimmed text no longer than *limit*, or None when it is empty."""
	return str(value or "").strip()[:limit].strip() or None


def _options(doctype: str, fieldname: str) -> list[str]:
	"""The choices of a Select field, in the order the DocType lists them."""
	field = frappe.get_meta(doctype).get_field(fieldname)
	return [o for o in (field.options or "").split("\n") if o] if field else []


def _count(doctype: str, filters: dict) -> int:
	return frappe.db.count(doctype, filters) if frappe.db.exists("DocType", doctype) else 0


def _can_see_contacts() -> bool:
	user = frappe.session.user
	return user != "Guest" and bool(CONTACT_ROLES & set(frappe.get_roles(user)))


def _first_name(name: str | None) -> str | None:
	return (name or "").strip().split(" ")[0] or None


def _wall_requests(missionary: str | None = None) -> list[dict]:
	"""Requests set to show on the Prayer Wall: those still being prayed for, newest first, then
	those answered in the last year, the latest answer first.

	A missionary's request carries their name, and their photo and profile link when the
	profile is published. A visitor's carries their first name only if they asked for it, and
	never their email."""
	filters = {"wall_status": "Shown", "status": ["in", ["Active", "Answered"]]}
	if missionary:
		filters["missionary"] = missionary
	rows = frappe.get_all(
		PRAYER,
		filters=filters,
		fields=[
			"name",
			"request_title",
			"request_text",
			"category",
			"status",
			"date_requested",
			"date_answered",
			"prayed_count",
			"missionary",
			"from_web",
			"submitter_name",
			"show_name",
			"creation",
			"modified",
		],
		order_by="date_requested desc, creation desc",
	)
	cutoff = frappe.utils.add_days(frappe.utils.getdate(), -PRAYER_WALL.answered_shown_days)
	rows = [
		r
		for r in rows
		if r.status == "Active" or frappe.utils.getdate(r.date_answered or r.modified or r.creation) >= cutoff
	]
	names = _missionary_names([r.missionary for r in rows])
	profiles = {p["missionary"]: p for p in _published_profiles()} if any(r.missionary for r in rows) else {}
	prayed_week = _prayed_week([r.name for r in rows])
	praise = {p["request"]: p["story"] for p in _shown_praise() if p["request"]}

	def who(r) -> dict:
		if r.missionary:
			profile = profiles.get(r.missionary) or {}
			return {
				"kind": "missionary",
				"name": names.get(r.missionary, r.missionary),
				"slug": profile.get("slug"),
				"image": profile.get("image"),
			}
		return {"kind": "visitor", "name": _first_name(r.submitter_name) if r.show_name else None}

	requests = [
		{
			"name": r.name,
			"title": r.request_title,
			"text": frappe.utils.strip_html(r.request_text or "").strip(),
			"category": r.category,
			"answered": r.status == "Answered",
			"date_requested": str(frappe.utils.getdate(r.date_requested or r.creation)),
			"date_answered": str(r.date_answered) if r.date_answered else None,
			"prayed": r.prayed_count or 0,
			"prayed_week": prayed_week.get(r.name, 0),
			"praise": praise.get(r.name),
			"from": who(r),
		}
		for r in rows
	]
	praying = [r for r in requests if not r["answered"]]
	answered = sorted(
		(r for r in requests if r["answered"]),
		key=lambda r: r["date_answered"] or r["date_requested"],
		reverse=True,
	)
	return praying + answered


def _prayed_week(requests: list[str]) -> dict[str, int]:
	"""How many prayers were logged for each of *requests* in the last week."""
	if not requests:
		return {}
	since = frappe.utils.add_days(frappe.utils.now_datetime(), -PRAYED_WEEK_DAYS)
	rows = frappe.db.sql(
		f"""select prayer_request, count(*) from `tab{PRAYER_LOG}`
		where prayed_on >= %s and prayer_request in %s group by prayer_request""",
		(since, tuple(requests)),
	)
	return {request: count for request, count in rows}


def _shown_praise() -> list[dict]:
	"""Praise reports set to show on the wall from the last year, newest first."""
	cutoff = frappe.utils.add_days(frappe.utils.getdate(), -PRAYER_WALL.answered_shown_days)
	rows = frappe.get_all(
		PRAISE,
		filters={"show_on_wall": 1, "praise_date": [">=", cutoff]},
		fields=["name", "praise_title", "story", "praise_date", "category", "missionary", "prayer_request"],
		order_by="praise_date desc",
	)
	return [
		{
			"name": r.name,
			"title": r.praise_title,
			"story": _as_text(r.story),
			"date": str(r.praise_date),
			"category": r.category,
			"missionary": r.missionary,
			"request": r.prayer_request,
		}
		for r in rows
	]


def _as_text(content: str | None) -> str:
	"""The text of an editor field: the wall prints it as text, so a paragraph or a heading ends in a line
	break and &amp; is an & again."""
	text = re.sub(r"</(p|li|h\d)>|<br\s*/?>", "\n", content or "")
	return html.unescape(frappe.utils.strip_html(text)).strip()


def _wall_praise() -> list[dict]:
	"""Praise to show on its own: the shown praise reports that answer no request on the wall. Each
	carries its missionary's name, and their profile when it is published."""
	shown = set(frappe.get_all(PRAYER, filters={"wall_status": "Shown"}, pluck="name"))
	praise = [p for p in _shown_praise() if p["request"] not in shown]
	names = _missionary_names([p["missionary"] for p in praise])
	profiles = {p["missionary"]: p for p in _published_profiles()} if praise else {}
	for p in praise:
		profile = profiles.get(p["missionary"]) or {}
		p["from"] = {
			"kind": "missionary",
			"name": names.get(p.pop("missionary"), None),
			"slug": profile.get("slug"),
			"image": profile.get("image"),
		}
		p.pop("request")
	return praise


def _listings(limit: int | None = None, with_contact: bool = False) -> list[dict]:
	"""Active Marketplace listings, newest first: what is offered, by whom and where. The street
	address is never included, and how to reach them only when *with_contact*."""
	fields = [
		"name",
		"listing_title",
		"listing_type",
		"offered_by",
		"church",
		"organization",
		"city",
		"state_province",
		"country",
		"schedule",
		"description",
		"creation",
	]
	if with_contact:
		fields += ["contact_name", "phone", "email", "website"]
	rows = frappe.get_all(
		LISTING,
		filters={"status": "Active"},
		fields=fields,
		order_by="creation desc",
		limit_page_length=limit or 0,
	)
	church_names = list({r.church for r in rows if r.church})
	churches = {}
	if church_names:
		churches = dict(
			frappe.get_all(
				"Mit Directory Church",
				filters={"name": ["in", church_names], **PUBLIC_CHURCH},
				fields=["name", "church_name"],
				as_list=True,
			)
		)
	return [
		{
			"name": r.name,
			"title": r.listing_title,
			"type": r.listing_type,
			"offered_by": r.offered_by or churches.get(r.church) or r.organization,
			"place": ", ".join(p for p in (r.city, r.state_province, r.country) if p),
			"country": r.country,
			"schedule": r.schedule,
			"description": r.description,
			"posted": str(frappe.utils.getdate(r.creation)),
			"contact": {
				"name": r.contact_name,
				"phone": r.phone,
				"email": r.email,
				"website": r.website,
			}
			if with_contact
			else None,
		}
		for r in rows
	]


def _published_profiles(limit: int | None = None, with_bio: bool = False) -> list[dict]:
	fields = ["name", "page_title", "route", "missionary", "headline", "profile_image", "field_summary"]
	if with_bio:
		fields.append("bio")
	rows = frappe.get_all(
		"Mit Web App Missionary Profile Page",
		filters={"is_published": 1},
		fields=fields,
		order_by="page_title asc",
		limit_page_length=limit or 0,
	)
	people = {
		m.name: m
		for m in frappe.get_all(
			"Mit Directory Missionaries",
			filters={"name": ["in", [r.missionary for r in rows if r.missionary]]},
			fields=["name", "missionary_name", "status", "field_country"],
		)
	}
	profiles = []
	for row in rows:
		person = people.get(row.missionary) or frappe._dict()
		profiles.append(
			{
				"name": row.name,
				"slug": get_slug(row.route or row.name),
				"missionary": row.missionary,
				"display_name": person.missionary_name or row.page_title,
				"headline": row.headline,
				"image": _public_file(row.profile_image),
				"summary": row.field_summary,
				"status": person.status,
				"field_country": person.field_country,
				**({"bio": row.bio} if with_bio else {}),
			}
		)
	return profiles


def _profile_link(missionary: str | None) -> dict | None:
	"""The published profile of *missionary*, for a page that links to it. None while it is not published."""
	for profile in _published_profiles():
		if missionary and profile["missionary"] == missionary:
			return {key: profile[key] for key in ("slug", "display_name", "image")}
	return None


def _stories(missionary: str) -> list[dict]:
	"""A missionary's published stories as their cards show them, the newest first."""
	rows = frappe.get_all(
		STORY,
		filters={"missionary": missionary, **TOLD},
		fields=["name", "story_title as title", "story_date as date", "summary", "cover_image as image"],
		order_by="story_date desc, creation desc",
	)
	return [{**row, "image": _public_file(row.image)} for row in rows]


def _galleries(**filters) -> list[dict]:
	"""The published galleries that match *filters*, the newest first, each with its cover and how many
	photos it has. Only of missionaries with a published profile, and only with a photo to show."""
	rows = frappe.get_all(
		GALLERY,
		filters={"is_published": 1, **filters},
		fields=["name", "missionary", "gallery_title", "gallery_date", "cover_image"],
		order_by="gallery_date desc, creation desc",
	)
	photos = _gallery_photos([r.name for r in rows])
	published = {p["missionary"] for p in _published_profiles()} if photos else set()
	return [
		{
			"name": r.name,
			"title": r.gallery_title,
			"date": r.gallery_date,
			"image": _public_file(r.cover_image) or photos[r.name][0]["image"],
			"photo_count": len(photos[r.name]),
		}
		for r in rows
		if r.name in photos and r.missionary in published
	]


def _gallery_photos(galleries: list[str]) -> dict[str, list[dict]]:
	"""The photos of each of *galleries* that anyone may load, in their order."""
	photos = {}
	for row in frappe.get_all(
		GALLERY_PHOTO,
		filters={"parenttype": GALLERY, "parent": ["in", galleries]},
		fields=["parent", "image", "caption"],
		order_by="idx asc",
	):
		if image := _public_file(row.image):
			photos.setdefault(row.parent, []).append({"image": image, "caption": row.caption})
	return photos


def _endorsements(missionary: str) -> list[dict]:
	"""What others say about a missionary, once approved. A church is named only while it is on the public
	map."""
	rows = frappe.get_all(
		ENDORSEMENT,
		filters={"missionary": missionary, "status": "Approved"},
		fields=["name", "endorser_name", "endorser_role", "church", "photo", "quote"],
		order_by="given_on desc, creation desc",
	)
	churches = dict(
		frappe.get_all(
			"Mit Directory Church",
			filters={
				"name": ["in", [r.church for r in rows if r.church]],
				"status": "Active",
				"visibility": "Public",
			},
			fields=["name", "church_name"],
			as_list=True,
		)
	)
	return [{**row, "church": churches.get(row.church), "photo": _public_file(row.photo)} for row in rows]


def _upcoming_trips(limit: int | None = None, with_description: bool = False) -> list[dict]:
	fields = ["name", "status", "destination", "start_date", "end_date", "missionary"]
	if with_description:
		fields.append("description")
	rows = frappe.get_all(
		"Mit Trips",
		filters={
			"status": ["in", list(UPCOMING_TRIP_STATUSES)],
			"start_date": [">=", frappe.utils.today()],
		},
		fields=fields,
		order_by="start_date asc",
		limit_page_length=limit or 0,
	)
	names = _missionary_names([r.missionary for r in rows])
	return [
		{
			**row,
			"missionary_name": names.get(row.missionary),
			"can_apply": takes_applications(row.status, row.start_date),
			**(
				{"description": sanitize_html(row.description or "", always_sanitize=True)}
				if with_description
				else {}
			),
		}
		for row in rows
	]


def _active_campaigns(limit: int | None = None) -> list[dict]:
	"""The campaigns that raise money now, each with its description as plain text."""
	rows = frappe.get_all(
		CAMPAIGN,
		filters={"status": "Active"},
		or_filters=[["end_date", "is", "not set"], ["end_date", ">=", frappe.utils.today()]],
		fields=[
			"name",
			"campaign_name",
			"campaign_type",
			"description",
			"goal_amount",
			"amount_raised",
			"end_date",
			"missionary",
		],
		order_by="end_date asc",
		limit_page_length=limit or 0,
	)
	names = _missionary_names([r.missionary for r in rows])
	return [
		{**row, "description": _as_text(row.description), "missionary_name": names.get(row.missionary)}
		for row in rows
	]


def _campaign_updates(campaign: str) -> list[dict]:
	"""The published news of a campaign, the newest first."""
	rows = frappe.get_all(
		CAMPAIGN_UPDATE,
		filters={"campaign": campaign, "is_published": 1},
		fields=["name", "update_title", "posted_on", "image", "update_text"],
		order_by="posted_on desc, creation desc",
	)
	return [
		{
			"name": r.name,
			"title": r.update_title,
			"date": r.posted_on,
			"image": _public_file(r.image),
			"content": sanitize_html(r.update_text or "", always_sanitize=True),
		}
		for r in rows
	]


def _campaign_matches(campaign: str) -> list[dict]:
	"""Who matches the gifts to a campaign, by the name that they want to show. Their record as a supporter and
	the notes stay out."""
	return frappe.get_all(
		CAMPAIGN_MATCH,
		filters={"campaign": campaign, "status": ["in", ["Promised", "Matching", "Met"]]},
		fields=["name", "matcher_name", "match_ratio", "cap", "matched_so_far", "currency", "starts_on"],
		order_by="starts_on asc, creation asc",
	)


def _get_gift_page(missionary: str | None) -> str | None:
	"""The web address of the gift page that takes gifts to this missionary's campaign now. A campaign counts
	gifts in the site's currency, so a page in that currency comes first."""
	if not missionary or not _is_giving_ready():
		return None
	pages = frappe.get_all(
		"Mit Stewardship Donation Page",
		filters={"missionary": missionary, "is_active": 1, "slug": ["is", "set"]},
		fields=["slug", "currency"],
		order_by="title asc",
	)
	currency = frappe.db.get_default("currency")
	pages.sort(key=lambda page: (page.currency or currency) != currency)
	return pages[0].slug if pages else None


def _is_giving_ready() -> bool:
	"""Whether the site can take gifts online."""
	return get_closed_reason() is None


def _donation_pages(limit: int | None = None) -> list[dict]:
	"""Active donation pages with a slug, each with what has been given through it."""
	rows = frappe.get_all(
		"Mit Stewardship Donation Page",
		filters={"is_active": 1, "slug": ["is", "set"]},
		fields=["name", "title", "slug", "missionary", "goal_amount", "currency", "allow_recurring"],
		order_by="title asc",
		limit_page_length=limit or 0,
	)
	gifts = {}
	for gift in frappe.get_all(
		"Mit Stewardship Donation",
		filters={"donation_page": ["in", [r.name for r in rows]]},
		fields=["donation_page", "amount", "currency"],
	):
		gifts.setdefault(gift.donation_page, []).append((gift.amount, gift.currency))
	names = _missionary_names([r.missionary for r in rows])
	return [
		{
			**row,
			"raised": mh.sum_in_currency(gifts.get(row.name, []), row.currency)[0],
			"missionary_name": names.get(row.missionary),
		}
		for row in rows
	]
