# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Directory home, read by the shared module home island.

The directory is only as good as its last check, so the page leads with how fresh it is: what
was verified lately, what has never been, what is waiting to come in, and who is asking to see
the full profiles.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
VERIFICATION = "Mit Directory Church Verification"
ACCESS = "Mit Directory Access Request"

SETTINGS = ModuleSettings("Mit Configs Directory Settings")


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	active = mh.count(CHURCH, {"status": "Active"})
	fresh = mh.count(CHURCH, {"status": "Active", "last_verified": [">=", mh.days_ago(SETTINGS.fresh_days)]})
	pct = round(fresh / active * 100) if active else 0

	if active:
		headline = _("{0} active churches, {1}% checked in the last year.").format(active, pct)
	else:
		headline = _("The directory is empty. Add a church or upload a list to begin.")

	return mh.home(
		module="directory",
		title=_("Directory"),
		icon="book-user",
		sidebar="Directory",
		lede=_(
			"A shared church directory kept up by every missionary who uses it. The public map in the "
			"web app shows every active church; approved missionaries also see the full profiles."
		),
		headline=headline,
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
				_("Countries"),
				len(
					{
						r.country
						for r in mh.rows(CHURCH, {"status": "Active"}, ["name", "country"])
						if r.country
					}
				),
				hint=_("with an active church"),
			),
			mh.stat(
				_("Waiting for review"),
				mh.count(SUBMISSION, {"status": "Pending Review"}),
				SUBMISSION,
				{"status": "Pending Review"},
				hint=_("churches sent in"),
			),
		],
		actions=[
			mh.action(_("New church"), CHURCH, "church", primary=True),
			mh.action(_("Record a verification"), VERIFICATION, "badge-check"),
			mh.link_action(_("Open the public map"), "/missions/directory", "map"),
		],
		attention_rows=[
			mh.attention(
				_("Church submissions to review"), SUBMISSION, {"status": "Pending Review"}, "file-plus"
			),
			mh.attention(_("Directory access requests"), ACCESS, {"status": "Pending"}, "key-round"),
			mh.attention(
				_("Active churches never verified"),
				CHURCH,
				{"status": "Active", "last_verified": ["is", "not set"]},
				"badge-alert",
			),
			mh.attention(
				_("Active churches not on the map"),
				CHURCH,
				{"status": "Active", "has_location": 0},
				"map-pin-off",
			),
			mh.attention(_("Churches with an unknown status"), CHURCH, {"status": "Unknown"}, "circle-help"),
		],
		sections=[
			_freshness(active),
			_submissions(),
			_verifications(),
			_by_country(),
		],
	)


def _freshness(active: int) -> dict:
	"""Active churches by how long ago they were last checked."""
	six = mh.days_ago(182)
	year = mh.days_ago(SETTINGS.fresh_days)
	bands = [
		(_("Within six months"), {"last_verified": [">=", six]}, "#3e7a5c"),
		(_("Six to twelve months"), {"last_verified": ["between", [year, six]]}, "#a8741c"),
		(_("Over a year ago"), {"last_verified": ["<", year]}, "#c33a3a"),
		(_("Never verified"), {"last_verified": ["is", "not set"]}, "#9ca3af"),
	]
	rows = []
	for label, extra, color in bands:
		filters = {"status": "Active", **extra}
		rows.append(
			{
				"label": label,
				"value": mh.count(CHURCH, filters),
				"color": color,
				"doctype": CHURCH,
				"filters": filters,
			}
		)
	return mh.section(
		"bars",
		"freshness",
		_("How fresh is the directory"),
		rows=rows,
		total_label=_("active churches"),
		empty=_("No active churches yet."),
		card=True,
	)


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
		rows=mh.bar_rows(CHURCH, "country", {"status": "Active"}, limit=8),
		empty=_("No active churches yet."),
	)
