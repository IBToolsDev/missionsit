# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Marketplace home, read by the shared module home island.

The listings churches, agencies and missionaries post: what kinds there are, where they are,
which are new, and which cannot be found or reached.
"""

import frappe
from frappe import _

from missionsit import module_home as mh

LISTING = "Mit Marketplace Listing"
STALE_DAYS = 365

TYPE_ICONS = {
	"Housing": "house",
	"Vehicle": "car",
	"Medical Care": "stethoscope",
	"Counseling": "messages-square",
	"Retreat": "trees",
	"Books and Media": "book-open",
	"Supplies": "package-open",
	"Food Pantry": "apple",
	"Donation Center": "package",
	"Campground": "tent",
	"Other Resource": "tag",
}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	active = mh.rows(LISTING, {"status": "Active"}, ["name", "country", "state_province", "location"])
	places = {(r.country, r.state_province) for r in active if r.country or r.state_province}
	mapped = sum(1 for r in active if r.location)

	if active:
		headline = mh.plural(
			len(active), _("1 listing is open to missionaries."), _("{0} listings are open to missionaries.")
		)
	else:
		headline = _("No active listings. Post a place to stay, a car to borrow or care to offer.")

	no_contact = {
		"status": "Active",
		"phone": ["is", "not set"],
		"email": ["is", "not set"],
		"website": ["is", "not set"],
	}

	return mh.home(
		module="marketplace",
		title=_("Marketplace"),
		icon="store",
		sidebar="Marketplace",
		lede=_(
			"Free resources for missionaries, posted by churches, businesses and families: a place to "
			"stay, a car to borrow, care, books and supplies. Active listings appear on the "
			"Marketplace in the web app; how to reach each one is shown to missionaries only."
		),
		headline=headline,
		stats=[
			mh.stat(
				_("Active listings"),
				len(active),
				LISTING,
				{"status": "Active"},
				hint=_("open to missionaries"),
			),
			mh.stat(_("Places"), len(places), hint=_("states and countries")),
			mh.stat(
				_("On the map"),
				mapped,
				LISTING,
				{"status": "Active", "location": ["is", "set"]},
				hint=_("{0}% of active").format(round(mapped / len(active) * 100)) if active else None,
			),
			mh.stat(
				_("New this month"),
				mh.count(LISTING, {"creation": [">=", mh.days_ago(30)]}),
				LISTING,
				{"creation": [">=", mh.days_ago(30)]},
				hint=_("added in the last 30 days"),
			),
			mh.stat(
				_("Waiting for review"),
				mh.count(LISTING, {"status": "Pending Review"}),
				LISTING,
				{"status": "Pending Review"},
				hint=_("sent in from the web app"),
			),
		],
		actions=[
			mh.action(_("New listing"), LISTING, "plus", primary=True),
			mh.link_action(_("Open the Marketplace"), "/missions/marketplace", "external-link"),
		],
		attention_rows=[
			mh.attention(
				_("Posts from the web app to review"), LISTING, {"status": "Pending Review"}, "inbox"
			),
			mh.attention(_("Listings with an unknown status"), LISTING, {"status": "Unknown"}, "circle-help"),
			mh.attention(
				_("Active listings not on the map"),
				LISTING,
				{"status": "Active", "location": ["is", "not set"]},
				"map-pin-off",
			),
			mh.attention(_("Active listings with no way to reach them"), LISTING, no_contact, "phone-off"),
			mh.attention(
				_("Active listings not touched in a year"),
				LISTING,
				{"status": "Active", "modified": ["<", mh.days_ago(STALE_DAYS)]},
				"clock",
			),
		],
		sections=[
			_recent(),
			_by_type(),
			_by_place(),
		],
	)


def _recent() -> dict:
	found = mh.rows(
		LISTING,
		{"status": ["!=", "Closed"]},
		[
			"name",
			"listing_title",
			"listing_type",
			"status",
			"city",
			"state_province",
			"country",
			"church",
			"organization",
			"creation",
		],
		order_by="creation desc",
		limit=8,
	)
	return mh.section(
		"list",
		"recent",
		_("Newest listings"),
		rows=[
			mh.row(
				r.listing_title,
				LISTING,
				r.name,
				meta=mh.join(
					_(r.listing_type) if r.listing_type else "",
					", ".join(x for x in (r.city, r.state_province, r.country) if x),
					r.church or r.organization,
				),
				badge=_(r.status) if r.status != "Active" else None,
				tone="orange" if r.status in ("Unknown", "Pending Review") else None,
				date=mh.iso(r.creation),
			)
			for r in found
		],
		empty=_("No listings yet."),
		more=mh.more(_("All listings"), LISTING),
	)


def _by_type() -> dict:
	return mh.section(
		"bars",
		"types",
		_("What is on offer"),
		area="side",
		rows=mh.bar_rows(LISTING, "listing_type", {"status": "Active"}, order=list(TYPE_ICONS)),
		total_label=_("active listings"),
		empty=_("No active listings yet."),
		card=True,
	)


def _by_place() -> dict:
	"""Active listings by state or province, falling back to country, the busiest first."""
	totals = {}
	for r in mh.rows(LISTING, {"status": "Active"}, ["name", "state_province", "country"]):
		key = ("state_province", r.state_province) if r.state_province else ("country", r.country or "")
		totals[key] = totals.get(key, 0) + 1
	keys = sorted(totals, key=lambda k: totals[k], reverse=True)[:8]
	return mh.section(
		"bars",
		"places",
		_("Where they are"),
		area="side",
		rows=[
			{
				"label": value or _("Not set"),
				"value": totals[(field, value)],
				"doctype": LISTING,
				"filters": {"status": "Active", field: value or ["is", "not set"]},
			}
			for field, value in keys
		],
		empty=_("No active listings yet."),
	)
