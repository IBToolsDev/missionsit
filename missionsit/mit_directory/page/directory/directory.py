# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Directory home, read by the shared module home island.

It leads with how many churches are active and checked this year, what is waiting to come in,
what was verified lately, and who is asking to see the full profiles. Then, following the menu's
groups, how many entries each list of People, Ministries and On the Road holds.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.missionary_scope import ADMIN_ROLES
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	has_full_directory_access,
	is_account,
	own_church_names,
	reads_only_public,
)
from missionsit.mit_directory.resources import RESOURCES

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
VERIFICATION = "Mit Directory Church Verification"
ACCESS = "Mit Directory Access Request"

SETTINGS = ModuleSettings("Mit Configs Directory Settings")

# The menu's groups, each list by its menu label. Places on the road count only while Active.
PEOPLE = {
	"Missionaries": "Mit Directory Missionaries",
	"Missionary Teams": "Mit Directory Missionary Team",
	"Tentmakers": "Mit Directory Tentmakers",
	"Organizations": "Mit Directory Organizations",
	"Embassies": "Mit Directory Embassies",
}
MINISTRIES = {
	"Churches": CHURCH,
	"Christian Camps": "Mit Directory Christian Camps",
	"Training Institutions": "Mit Directory Training Institution",
	"Member Care": "Mit Directory Member Care Provider",
	"Hospitals": "Mit Directory Hospitals",
}
ACTIVE = {"status": "Active"}
GROUP_COLORS = {"people": "#2d4e9c", "ministries": "#3e7a5c", "road": "#8a5a2b"}


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	active = mh.count(CHURCH, {"status": "Active"})
	fresh = mh.count(CHURCH, {"status": "Active", "last_verified": [">=", mh.days_ago(SETTINGS.fresh_days)]})
	pct = round(fresh / active * 100) if active else 0
	on_the_road = _counts(RESOURCES, ACTIVE)

	if _needs_access():
		headline = _("The full church profiles open after an admin approves your request for access.")
		# A missionary may still verify their own sending church and the churches they planted.
		actions = [
			mh.action(_("Ask for access"), ACCESS, "key-round", primary=True),
			mh.action(_("Record a verification"), VERIFICATION, "badge-check")
			if own_church_names(frappe.session.user)
			else None,
		]
	else:
		if active:
			headline = (
				_("1 active church, {0}% checked in the last year.").format(pct)
				if active == 1
				else _("{0} active churches, {1}% checked in the last year.").format(active, pct)
			)
		elif is_account(frappe.session.user):
			# A church's or an agency's own login lists only the churches it was given.
			headline = _("No active church is given to your account yet. Ask an administrator.")
		else:
			headline = _("The directory is empty. Add a church or upload a list to begin.")
		actions = [
			mh.action(_("New church"), CHURCH, "church", primary=True),
			mh.action(_("Record a verification"), VERIFICATION, "badge-check"),
		]

	return mh.home(
		module="directory",
		title=_("Directory"),
		icon="book-user",
		sidebar="Directory",
		lede=_(
			"A shared directory kept up by every missionary who uses it: the people in the work, the "
			"churches and ministries around it, and places to stop on the road. The public map in the "
			"web app shows every active church; approved missionaries also see the full profiles."
		),
		headline=headline,
		headline_reads=CHURCH,
		stats=[
			mh.stat(_("Active churches"), active, CHURCH, {"status": "Active"}, hint=_("in the directory")),
			mh.stat(
				_("Checked this year"),
				fresh,
				CHURCH,
				{"status": "Active", "last_verified": [">=", mh.days_ago(SETTINGS.fresh_days)]},
				hint=_("{0}% of active").format(pct) if active else None,
			),
			mh.stat(
				_("On the map"),
				mh.count(CHURCH, {"status": "Active", "has_location": 1}),
				CHURCH,
				{"status": "Active", "has_location": 1},
				hint=_("with a pin to find them"),
			),
			mh.stat(
				_("On the road"),
				sum(on_the_road.values()),
				hint=_("places to camp, fill up, wash and rest"),
			)
			if on_the_road
			else None,
			mh.stat(
				_("Waiting for review"),
				mh.count(SUBMISSION, {"status": "Pending Review"}),
				SUBMISSION,
				{"status": "Pending Review"},
				hint=_("churches sent in"),
			),
		],
		actions=[*actions, mh.link_action(_("Open the public map"), "/missions/directory", "map")],
		attention_rows=get_attention(),
		sections=[
			_submissions(),
			_verifications(),
			_group("people", _("People"), PEOPLE, _counts(PEOPLE)),
			_group("ministries", _("Ministries"), MINISTRIES, _counts(MINISTRIES)),
			_by_country(),
			_group("road", _("On the Road"), RESOURCES, on_the_road, ACTIVE, area="side"),
		],
	)


def _needs_access() -> bool:
	"""Whether the reader is a missionary who has no access to the full church profiles yet."""
	user = frappe.session.user
	return "Missionary" in frappe.get_roles(user) and not has_full_directory_access(user)


def get_attention() -> list:
	"""The work waiting on the reader in Directory, for this home and the Overview."""
	rows = []
	# A missionary's own request or church waits too, but only an admin reviews them.
	if set(ADMIN_ROLES) & set(frappe.get_roles()):
		rows = [
			mh.attention(
				_("Church submissions to review"), SUBMISSION, {"status": "Pending Review"}, "file-plus"
			),
			mh.attention(_("Directory access requests"), ACCESS, {"status": "Pending"}, "key-round"),
		]
	# Whoever reads only the public churches corrects none of them.
	if reads_only_public(frappe.session.user):
		return rows
	return [
		*rows,
		mh.attention(
			_("Active churches not on the map"),
			CHURCH,
			{"status": "Active", "has_location": 0},
			"map-pin-off",
		),
		mh.attention(
			_("Churches with an unknown status"), CHURCH, {"status": "Unknown"}, "circle-question-mark"
		),
	]


def _submissions() -> dict:
	found = mh.rows(
		SUBMISSION,
		{"status": "Pending Review"},
		["name", "church_name", "city", "state_province", "country", "submitter_name", "source", "creation"],
		order_by="creation asc",
		limit=6,
	)
	return mh.section(
		"list",
		"submissions",
		_("Submissions waiting"),
		count=mh.count(SUBMISSION, {"status": "Pending Review"}),
		note=_("Oldest first. Open one to approve it into the directory or mark it a duplicate."),
		rows=[
			mh.row(
				r.church_name,
				SUBMISSION,
				r.name,
				meta=mh.join(
					", ".join(x for x in (r.city, r.state_province, r.country) if x),
					_("from {0}").format(r.submitter_name) if r.submitter_name else "",
				),
				badge=_("List upload") if r.source == "List Upload" else None,
				tone="gray" if r.source == "List Upload" else None,
				date=mh.iso(r.creation),
			)
			for r in found
		],
		empty=_("No submissions waiting for review."),
		more=mh.more(_("All submissions"), SUBMISSION, {"status": "Pending Review"}),
	)


OUTCOME_TONE = {"Confirmed Active": "green", "Details Changed": "accent", "Moved": "orange", "Closed": "red"}


def _verifications() -> dict:
	found = mh.rows(
		VERIFICATION,
		{},
		["name", "church", "verified_on", "verification_method", "outcome"],
		order_by="verified_on desc, creation desc",
		limit=6,
	)
	names = mh.titles(CHURCH, "church_name", [r.church for r in found])
	return mh.section(
		"list",
		"verifications",
		_("Recent verifications"),
		area="side",
		rows=[
			mh.row(
				names.get(r.church, r.church),
				VERIFICATION,
				r.name,
				meta=_(r.verification_method) if r.verification_method else "",
				badge=r.outcome,
				tone=OUTCOME_TONE.get(r.outcome),
				date=mh.iso(r.verified_on),
			)
			for r in found
		],
		empty=_("No church has been verified yet. A visit, a call or a look at the website all count."),
		more=mh.more(_("All verifications"), VERIFICATION),
	)


def _by_country() -> dict:
	return mh.section(
		"bars",
		"countries",
		_("Where the churches are"),
		area="side",
		reads=CHURCH,
		rows=mh.bar_rows(CHURCH, "country", {"status": "Active"}, limit=8),
		empty=_("No active churches yet."),
	)


def _counts(lists: dict, filters: dict | None = None) -> dict:
	"""How many entries the reader may see in each of *lists* they can open, by menu label."""
	return {label: mh.count(doctype, filters) for label, doctype in lists.items() if mh.can_read(doctype)}


def _group(
	key: str, title: str, lists: dict, counts: dict, filters: dict | None = None, area: str = "main"
) -> dict:
	"""How many entries each list in one of the menu's groups holds, each bar opening its list.

	*counts* is by menu label, from _counts; a list the reader cannot open has none and is left out."""
	rows = [
		{
			"label": _(label),
			"value": counts[label],
			"color": GROUP_COLORS[key],
			"doctype": lists[label],
			"filters": filters or {},
		}
		for label in counts
	]
	return mh.section(
		"bars",
		key,
		title,
		area=area,
		reads=tuple(lists.values()),
		rows=rows,
		total_label=_("entries"),
		empty=_("Nothing here yet."),
	)
