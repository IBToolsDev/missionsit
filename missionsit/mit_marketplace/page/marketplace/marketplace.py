# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Marketplace home, read by the shared module home island.

The listings churches, agencies and missionaries post, and the exchange around them: needs missionaries
post, requests waiting on a provider, goods to claim, events ahead, what is out on loan, and the
best-reviewed listings. It also lists the posts and flags to review, the loans past their return date,
and the listings that cannot be found or reached.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.missionary_scope import PUBLIC_CHURCH
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_marketplace.permissions import is_member_only

LISTING = "Mit Marketplace Listing"
NEED = "Mit Marketplace Need"
REQUEST = "Mit Marketplace Request"
GOOD = "Mit Marketplace Good"
EVENT = "Mit Marketplace Event"
FLAG = "Mit Marketplace Flag"
VOUCHER = "Mit Marketplace Voucher"
RESPONSE = "Mit Marketplace Response"
LOAN = "Mit Marketplace Loan"
MISSIONARY = "Mit Directory Missionaries"
SETTINGS = ModuleSettings("Mit Configs Marketplace Settings")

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
	today = mh.today()
	active = mh.count(LISTING, {"status": "Active"})
	open_needs = mh.count(NEED, {"status": "Open"})
	ahead = {"status": ["in", ["Planned", "Open", "Full"]], "start_date": [">=", today]}

	if active:
		headline = mh.plural(
			active, _("1 listing is open to missionaries."), _("{0} listings are open to missionaries.")
		)
	else:
		headline = _("No active listings. Post a place to stay, a car to borrow or care to offer.")

	return mh.home(
		module="marketplace",
		title=_("Marketplace"),
		icon="store",
		sidebar="Marketplace",
		lede=_(
			"Free resources for missionaries, posted by churches, businesses and families: a place to "
			"stay, a car to borrow, care, books and supplies. Active listings appear on the "
			"Marketplace in the web app; how to reach each one is shown only to signed-in missionaries, "
			"churches and agencies."
		),
		headline=headline,
		headline_reads=LISTING,
		stats=[
			mh.stat(
				_("Active listings"),
				active,
				LISTING,
				{"status": "Active"},
				hint=_("open to missionaries"),
			),
			mh.stat(_("Open needs"), open_needs, NEED, {"status": "Open"}, hint=_("waiting for an answer")),
			mh.stat(
				_("Requests waiting"),
				mh.count(REQUEST, {"status": "Requested"}),
				REQUEST,
				{"status": "Requested"},
				hint=_("for a provider to answer"),
			),
			mh.stat(
				_("Goods to claim"),
				mh.count(GOOD, {"status": "Available"}),
				GOOD,
				{"status": "Available"},
				hint=_("donated for missionaries"),
			),
			mh.stat(_("Events ahead"), mh.count(EVENT, ahead), EVENT, ahead, hint=_("free or low cost")),
		],
		actions=[
			mh.action(_("New listing"), LISTING, "plus", primary=True),
			mh.action(_("Post a need"), NEED, "megaphone"),
			mh.link_action(_("Open the Marketplace"), "/missions/marketplace", "external-link"),
		],
		attention_rows=get_attention(),
		sections=[
			_recent(),
			_needs(),
			_events(ahead),
			_requests(),
			_loans(today),
			_best_reviewed(),
			_by_type(),
			_by_place(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Marketplace, for this home and the Overview. A member changes only
	their own posts, so only those count for them, and the reviews are the admins'."""
	today = mh.today()
	is_member = is_member_only(frappe.session.user)
	own = {"owner": frappe.session.user} if is_member else {}
	no_contact = {
		**own,
		"status": "Active",
		"phone": ["is", "not set"],
		"email": ["is", "not set"],
		"website": ["is", "not set"],
	}
	return [
		None
		if is_member
		else mh.attention(
			_("Posts from the web app to review"), LISTING, {"status": "Pending Review"}, "inbox"
		),
		None if is_member else mh.attention(_("Flags to check"), FLAG, {"status": "Open"}, "flag"),
		mh.attention(
			_("Requests for you to answer"),
			REQUEST,
			{"status": "Requested", "provider_user": frappe.session.user},
			"inbox",
		),
		mh.attention(
			_("Requests waiting more than {0} days").format(SETTINGS.waiting_days),
			REQUEST,
			{"status": "Requested", "creation": mh.before(mh.days_ago(SETTINGS.waiting_days))},
			"hourglass",
		),
		mh.attention(
			_("Open needs starting in the next {0} days").format(SETTINGS.soon_days),
			NEED,
			{"status": "Open", "from_date": ["between", [today, mh.days_ahead(SETTINGS.soon_days)]]},
			"megaphone",
		),
		mh.attention(
			_("Vouchers expiring in the next {0} days").format(SETTINGS.expiry_days),
			VOUCHER,
			{
				"status": ["in", ["Available", "Given"]],
				"expires_on": ["between", [today, mh.days_ahead(SETTINGS.expiry_days)]],
			},
			"ticket",
		),
		mh.attention(
			_("Loans past their return date"),
			LOAN,
			{"status": "Out", "due_on": mh.before(today)},
			"calendar-x",
		),
		mh.attention(
			_("Listings with an unknown status"),
			LISTING,
			{**own, "status": "Unknown"},
			"circle-question-mark",
		),
		mh.attention(
			_("Active listings not on the map"),
			LISTING,
			{**own, "status": "Active", "location": ["is", "not set"]},
			"map-pin-off",
		),
		mh.attention(_("Active listings with no way to reach them"), LISTING, no_contact, "phone-off"),
		mh.attention(
			_("Active listings not touched in a year"),
			LISTING,
			{**own, "status": "Active", "modified": mh.before(mh.days_ago(SETTINGS.stale_days))},
			"clock",
		),
	]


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
	# A listing is read by every member, so it names a church only when the directory shows it to everyone.
	churches = dict(
		frappe.get_all(
			"Mit Directory Church",
			filters={"name": ["in", [r.church for r in found if r.church]], **PUBLIC_CHURCH},
			fields=["name", "church_name"],
			as_list=True,
		)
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
					churches.get(r.church) or r.organization,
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


def _soonest_first(found: list, date: str) -> list:
	"""*found* by its *date*, those without one last; the database would put them first."""
	return sorted(found, key=lambda r: (not r.get(date), str(r.get(date) or "")))


def _needs() -> dict:
	found = mh.rows(
		NEED,
		{"status": "Open"},
		["name", "need_title", "need_type", "missionary", "city", "country", "from_date", "to_date"],
		order_by="from_date asc",
	)
	found = _soonest_first(found, "from_date")[:6]
	names = mh.titles(MISSIONARY, "missionary_name", [n.missionary for n in found])
	answers = {}
	if found:
		for response in mh.rows(RESPONSE, {"need": ["in", [n.name for n in found]]}, ["name", "need"]):
			answers[response.need] = answers.get(response.need, 0) + 1
	return mh.section(
		"list",
		"needs",
		_("Open needs"),
		rows=[
			mh.row(
				n.need_title,
				NEED,
				n.name,
				meta=mh.join(
					names.get(n.missionary, n.missionary),
					_(n.need_type) if n.need_type else "",
					", ".join(x for x in (n.city, n.country) if x),
					mh.date_range(n.from_date, n.to_date) if n.from_date else "",
				),
				badge=mh.plural(answers[n.name], _("1 answer"), _("{0} answers"))
				if answers.get(n.name)
				else None,
				tone="green" if answers.get(n.name) else None,
			)
			for n in found
		],
		empty=_("No open needs. A missionary can post one with Post a need."),
		more=mh.more(_("All open needs"), NEED, {"status": "Open"}),
	)


def _events(ahead: dict) -> dict:
	found = mh.rows(
		EVENT,
		ahead,
		["name", "event_name", "event_type", "start_date", "city", "capacity", "places_left", "status"],
		order_by="start_date asc",
		limit=8,
	)
	return mh.section(
		"days",
		"events",
		_("Events coming up"),
		reads=EVENT,
		rows=[
			{
				"date": mh.iso(e.start_date),
				"title": e.event_name,
				"meta": mh.join(
					_(e.event_type) if e.event_type else "",
					e.city,
					_("Full")
					if e.status == "Full"
					else (
						mh.plural(e.places_left, _("1 place left"), _("{0} places left"))
						if e.capacity
						else ""
					),
				),
				"icon": "calendar-heart",
				"doctype": EVENT,
				"name": e.name,
			}
			for e in found
		],
		empty=_("No events ahead."),
	)


def _requests() -> dict:
	found = mh.rows(
		REQUEST,
		{"status": "Requested"},
		["name", "request_title", "request_for", "missionary", "from_date", "creation"],
		order_by="creation asc",
		limit=6,
	)
	names = mh.titles(MISSIONARY, "missionary_name", [r.missionary for r in found])
	return mh.section(
		"list",
		"requests",
		_("Requests waiting"),
		area="side",
		rows=[
			mh.row(
				r.request_title,
				REQUEST,
				r.name,
				meta=mh.join(names.get(r.missionary, r.missionary), _(r.request_for)),
				date=mh.iso(r.from_date or r.creation),
			)
			for r in found
		],
		empty=_("No requests waiting."),
		more=mh.more(_("All requests"), REQUEST, {"status": "Requested"}),
	)


def _loans(today) -> dict:
	"""What is out on loan now, the one due back first at the top."""
	found = mh.rows(
		LOAN,
		{"status": "Out"},
		["name", "item_name", "kind", "missionary", "due_on"],
		order_by="due_on asc",
	)
	found = _soonest_first(found, "due_on")[:6]
	names = mh.titles(MISSIONARY, "missionary_name", [r.missionary for r in found])
	late = {r.name for r in found if r.due_on and r.due_on < today}
	return mh.section(
		"list",
		"loans",
		_("Out on loan"),
		area="side",
		rows=[
			mh.row(
				r.item_name,
				LOAN,
				r.name,
				meta=mh.join(names.get(r.missionary, r.missionary), _(r.kind) if r.kind else ""),
				date=mh.iso(r.due_on),
				badge=_("Overdue") if r.name in late else None,
				tone="red" if r.name in late else None,
			)
			for r in found
		],
		empty=_("Nothing is out on loan."),
		more=mh.more(_("All loans"), LOAN),
	)


def _best_reviewed() -> dict:
	found = mh.rows(
		LISTING,
		{"status": "Active", "review_count": [">", 0]},
		["name", "listing_title", "listing_type", "average_rating", "review_count"],
		order_by="average_rating desc, review_count desc",
		limit=5,
	)
	return mh.section(
		"list",
		"reviewed",
		_("Best reviewed"),
		area="side",
		rows=[
			mh.row(
				r.listing_title,
				LISTING,
				r.name,
				meta=mh.join(
					_(r.listing_type) if r.listing_type else "",
					mh.plural(r.review_count, _("1 review"), _("{0} reviews")),
				),
				badge=_("{0} of 5").format(round((r.average_rating or 0) * 5, 1)),
				tone="green",
			)
			for r in found
		],
		empty=_("No reviews yet. Missionaries review a listing after they use it."),
		more=mh.more(_("All reviews"), "Mit Marketplace Review"),
	)


def _by_type() -> dict:
	return mh.section(
		"bars",
		"types",
		_("What is on offer"),
		area="side",
		reads=LISTING,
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
		reads=LISTING,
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
