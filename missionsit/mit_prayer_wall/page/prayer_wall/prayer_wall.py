# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Server side of the Prayer Wall home, read by the shared module home island.

What is being prayed for, how long each has been prayed for, who prays today and who prayed this week,
what God has answered, the urgent alerts still open, and the teams, calendars and updates that carry it to
the people praying. Then the prayer meetings, fasts and prayer days coming up, and how many entries each
list of The Nations holds.
"""

import frappe
from frappe import _

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_prayer_wall.doctype.mit_prayer_commitment.mit_prayer_commitment import get_praying_on
from missionsit.mit_prayer_wall.doctype.mit_prayer_meeting.mit_prayer_meeting import get_next_meeting
from missionsit.mit_prayer_wall.nations import get_next_day

REQUEST = "Mit Prayer Request"
TEAM = "Mit Prayer Team"
MEMBER = "Mit Prayer Team Member"
UPDATE = "Mit Prayer Update"
LOG = "Mit Prayer Log"
PRAISE = "Mit Prayer Praise Report"
ALERT = "Mit Prayer Alert"
COMMITMENT = "Mit Prayer Commitment"
CALENDAR = "Mit Prayer Calendar"
MEETING = "Mit Prayer Meeting"
FAST = "Mit Prayer Fasting Day"
PRAYER_DAY = "Mit Prayer Day"
# The Nations, in the menu's order, by menu label.
NATIONS = {
	"People Groups": "Mit Prayer People Group",
	"Countries": "Mit Prayer Country",
	"Persecuted Church": "Mit Prayer Persecuted Church",
	"Prayer Days": PRAYER_DAY,
	"Fasting Days": FAST,
}
NATIONS_COLOR = "#2d4e9c"
COMING_DAYS = 30
COMING_ROWS = 8
WEEK_DAYS = 7
ANSWER_API = "missionsit.mit_overview.page.overview.overview.mark_prayer_answered"

SETTINGS = ModuleSettings("Mit Configs Prayer Wall Settings")

VERSE = '<i>"The effectual fervent prayer of a righteous man availeth much"</i> (James 5:16)'


@frappe.whitelist(methods=["GET"])
def get_home() -> dict:
	praying = mh.count(REQUEST, {"status": "Active"})
	answered = mh.count(
		REQUEST, {"status": "Answered", "date_answered": [">=", mh.days_ago(SETTINGS.answered_days)]}
	)
	teams = mh.rows(TEAM, {"is_active": 1}, ["name"])
	this_week = {"prayed_on": [">=", mh.days_ago(WEEK_DAYS)]}

	if praying:
		headline = mh.plural(
			praying, _("1 request is being prayed for."), _("{0} requests are being prayed for.")
		)
	else:
		headline = _("No requests on the wall. Add what the field needs prayer for.")

	return mh.home(
		module="prayer-wall",
		title=_("Prayer Wall"),
		icon="hand-heart",
		sidebar="Prayer Wall",
		lede=VERSE,
		headline=headline,
		headline_reads=REQUEST,
		stats=[
			mh.stat(_("Praying"), praying, REQUEST, {"status": "Active"}, hint=_("requests still open")),
			mh.stat(
				_("Answered"),
				answered,
				REQUEST,
				{"status": "Answered", "date_answered": [">=", mh.days_ago(SETTINGS.answered_days)]},
				hint=_("in the last {0} days").format(SETTINGS.answered_days),
			),
			mh.stat(
				_("Prayed this week"),
				mh.count(LOG, this_week),
				LOG,
				this_week,
				hint=_("prayers logged in {0} days").format(WEEK_DAYS),
			),
			mh.stat(_("Intercessors"), _intercessors([t.name for t in teams]), hint=_("on the prayer teams"))
			if mh.can_read(TEAM)
			else None,
			mh.stat(
				_("Praise reports"),
				mh.count(PRAISE, {"praise_date": [">=", mh.days_ago(SETTINGS.answered_days)]}),
				PRAISE,
				{"praise_date": [">=", mh.days_ago(SETTINGS.answered_days)]},
				hint=_("in the last {0} days").format(SETTINGS.answered_days),
			),
		],
		actions=[
			mh.action(_("New request"), REQUEST, "plus", primary=True),
			mh.action(_("Post an update"), UPDATE, "bell"),
			mh.action(_("Send an urgent alert"), ALERT, "siren"),
		],
		attention_rows=get_attention(),
		sections=[
			_praying(praying),
			_praying_today(),
			_coming_up(),
			_answered(answered),
			_praise(),
			_teams(),
			_updates(),
			_nations(),
		],
	)


def get_attention() -> list:
	"""The work waiting on the reader in Prayer Wall, for this home and the Overview."""
	return [
		mh.attention(_("Urgent alerts not resolved yet"), ALERT, {"status": "Sent"}, "siren"),
		mh.attention(
			_("Requests from the web app to review"),
			REQUEST,
			{"wall_status": "Waiting for review"},
			"inbox",
		),
		mh.attention(_("Prayer updates in draft"), UPDATE, {"status": "Draft"}, "file-pen"),
		mh.attention(
			_("Requests in prayer over {0} days").format(SETTINGS.long_days),
			REQUEST,
			{"status": "Active", "date_requested": ["<", mh.days_ago(SETTINGS.long_days)]},
			"hourglass",
		),
		mh.attention(
			_("Requests not shared with a team"),
			REQUEST,
			{"status": "Active", "share_with_prayer_team": 0, "from_web": 0},
			"users",
		),
	]


def _intercessors(teams: list[str]) -> int:
	"""People on the active teams, each counted once however many teams they are on."""
	if not teams or not mh.can_read(TEAM):
		return 0
	members = frappe.get_all(
		MEMBER,
		filters={"parenttype": TEAM, "parent": ["in", teams]},
		fields=["supporter", "user"],
	)
	return len({m.supporter or m.user for m in members if m.supporter or m.user})


def _from_web(r) -> str:
	"""Who sent a request from the web app, for a row's meta line."""
	if not r.from_web:
		return ""
	if r.submitter_name:
		return _("{0}, from the web app").format(r.submitter_name)
	return _("From the web app")


def _days(start, end=None) -> int:
	start = frappe.utils.getdate(start)
	end = frappe.utils.getdate(end) if end else mh.today()
	return max((end - start).days, 0)


def _in_prayer(days: int) -> str:
	if not days:
		return _("Asked today")
	return mh.plural(days, _("1 day in prayer"), _("{0} days in prayer"))


def _praying(total: int) -> dict:
	found = mh.rows(
		REQUEST,
		{"status": "Active"},
		[
			"name",
			"request_title",
			"missionary",
			"category",
			"request_text",
			"date_requested",
			"creation",
			"from_web",
			"submitter_name",
			"wall_status",
		],
		order_by="date_requested desc, creation desc",
		limit=8,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"praying",
		_("Praying now"),
		reads=REQUEST,
		count=total,
		rows=[
			mh.row(
				r.request_title,
				REQUEST,
				r.name,
				meta=mh.join(
					r.missionary or _from_web(r),
					_(r.category) if r.category else "",
					_in_prayer(_days(r.date_requested or r.creation)),
				),
				hint=mh.excerpt(r.request_text, 240),
				badge=_("To review") if r.wall_status == "Waiting for review" else None,
				tone="orange" if r.wall_status == "Waiting for review" else "accent",
				action=mh.row_action(
					_("Mark answered"), ANSWER_API, {"name": r.name}, _("Answered. Praise God!")
				),
			)
			for r in found
		],
		empty=_("No active prayer requests."),
		more=mh.more(_("All active requests"), REQUEST, {"status": "Active"}) if total > len(found) else None,
	)


def _praying_today() -> dict | None:
	"""Who has committed to pray today, and for whom; None when no one can read commitments."""
	if not mh.can_read(COMMITMENT):
		return None
	found = get_praying_on()
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"praying-today",
		_("Praying today"),
		area="side",
		count=len(found),
		rows=[
			mh.row(r.person_name, COMMITMENT, r.name, meta=mh.join(r.missionary, r.schedule), tone="accent")
			for r in found[:8]
		],
		empty=_("No one has committed to pray today. Add a prayer commitment for each team member's day."),
		more=mh.more(_("All commitments"), COMMITMENT, {"is_active": 1}),
	)


def _answered(total: int) -> dict:
	found = mh.rows(
		REQUEST,
		{"status": "Answered", "date_answered": [">=", mh.days_ago(SETTINGS.answered_days)]},
		["name", "request_title", "missionary", "date_requested", "date_answered", "creation"],
		order_by="date_answered desc, creation desc",
		limit=6,
	)

	def after(r) -> str:
		days = _days(r.date_requested or r.creation, r.date_answered)
		if not days:
			return _("Answered the same day")
		return mh.plural(days, _("Answered after 1 day"), _("Answered after {0} days"))

	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"answered",
		_("Answered"),
		area="side",
		reads=REQUEST,
		note=_("The last {0} days.").format(SETTINGS.answered_days),
		rows=[
			mh.row(
				r.request_title,
				REQUEST,
				r.name,
				meta=mh.join(r.missionary, after(r)),
				tone="green",
				date=mh.iso(r.date_answered),
			)
			for r in found
		],
		empty=_("No answered prayers in the last {0} days yet.").format(SETTINGS.answered_days),
		more=mh.more(_("All answered"), REQUEST, {"status": "Answered"}) if total > len(found) else None,
	)


def _praise() -> dict:
	found = mh.rows(
		PRAISE,
		{},
		["name", "praise_title", "missionary", "praise_date", "show_on_wall"],
		order_by="praise_date desc, creation desc",
		limit=6,
	)
	mh.with_names(found, "missionary")
	return mh.section(
		"list",
		"praise",
		_("Praise"),
		area="side",
		rows=[
			mh.row(
				r.praise_title,
				PRAISE,
				r.name,
				meta=mh.join(r.missionary, _("On the Prayer Wall") if r.show_on_wall else None),
				tone="green",
				date=mh.iso(r.praise_date),
			)
			for r in found
		],
		empty=_("No praise reports yet. Tell what God has done."),
		more=mh.more(_("All praise"), PRAISE),
	)


def _teams() -> dict:
	teams = mh.rows(
		TEAM,
		{},
		["name", "team_name", "missionary", "is_active"],
		order_by="is_active desc, modified desc",
		limit=6,
	)
	sizes = {}
	if teams:
		for m in frappe.get_all(
			MEMBER, filters={"parenttype": TEAM, "parent": ["in", [t.name for t in teams]]}, fields=["parent"]
		):
			sizes[m.parent] = sizes.get(m.parent, 0) + 1
	mh.with_names(teams, "missionary")
	return mh.section(
		"list",
		"teams",
		_("Prayer teams"),
		area="side",
		rows=[
			mh.row(
				t.team_name or t.name,
				TEAM,
				t.name,
				meta=mh.join(t.missionary, mh.plural(sizes.get(t.name, 0), _("1 member"), _("{0} members"))),
				badge=None if t.is_active else "Inactive",
				tone=None if t.is_active else "gray",
			)
			for t in teams
		],
		empty=_("No prayer teams yet. A team lets you share requests with the people who pray."),
		more=mh.more(_("All teams"), TEAM),
	)


def _updates() -> dict:
	found = mh.rows(
		UPDATE,
		{},
		["name", "update_title", "missionary", "status", "update_date", "prayer_team"],
		order_by="update_date desc, creation desc",
		limit=6,
	)
	mh.with_names(found, "missionary")
	teams = mh.titles(TEAM, "team_name", [r.prayer_team for r in found])
	return mh.section(
		"list",
		"updates",
		_("Prayer updates"),
		rows=[
			mh.row(
				r.update_title,
				UPDATE,
				r.name,
				meta=mh.join(
					r.missionary,
					_("to {0}").format(teams.get(r.prayer_team, r.prayer_team)) if r.prayer_team else "",
				),
				badge=r.status,
				tone="orange" if r.status == "Draft" else "green",
				date=mh.iso(r.update_date),
			)
			for r in found
		],
		empty=_("No prayer updates yet. Post one when there is news or an answer to share."),
		more=mh.more(_("All updates"), UPDATE),
	)


def _coming_up() -> dict:
	"""The prayer meetings, fasts and prayer days in the next COMING_DAYS days, soonest first."""
	start, until = mh.today(), mh.days_ahead(COMING_DAYS)
	found = [*_meetings_coming(until), *_fasts_coming(start, until), *_prayer_days_coming(start, until)]
	found.sort(key=lambda pair: pair[0])
	return mh.section(
		"list",
		"coming-up",
		_("Coming up"),
		area="side",
		reads=(MEETING, FAST, PRAYER_DAY),
		note=_("The next {0} days.").format(COMING_DAYS),
		rows=[row for _day, row in found[:COMING_ROWS]],
		empty=_("Nothing planned in the next {0} days. Plan a prayer meeting or a fast.").format(COMING_DAYS),
	)


def _meetings_coming(until) -> list:
	"""(day, row) for each planned meeting that meets before *until*, a repeating one on its next day."""
	found = mh.rows(
		MEETING,
		{"status": "Planned"},
		["name", "meeting_title", "missionary", "starts_on", "repeats", "place"],
		or_filters={"starts_on": [">=", mh.today()], "repeats": ["!=", "Once"]},
		limit=50,
	)
	mh.with_names(found, "missionary")
	pairs = []
	for r in found:
		meets = get_next_meeting(r.starts_on, r.repeats)
		if meets and meets.date() <= until:
			meta = mh.join(r.missionary, _("Prayer meeting"), r.place)
			pairs.append(
				(
					meets.date(),
					mh.row(r.meeting_title, MEETING, r.name, meta=meta, tone="accent", date=mh.iso(meets)),
				)
			)
	return pairs


def _fasts_coming(start, until) -> list:
	"""(day, row) for each planned fast that is on or starts before *until*."""
	found = mh.rows(
		FAST,
		{"status": "Planned", "fast_date": ["<=", until]},
		["name", "fast_title", "missionary", "fast_date", "end_date"],
		or_filters={"fast_date": [">=", start], "end_date": [">=", start]},
		limit=50,
	)
	mh.with_names(found, "missionary")
	return [
		(
			max(frappe.utils.getdate(r.fast_date), start),
			mh.row(
				r.fast_title,
				FAST,
				r.name,
				meta=mh.join(r.missionary, _("Fast")),
				tone="orange",
				date=mh.iso(r.fast_date),
			),
		)
		for r in found
	]


def _prayer_days_coming(start, until) -> list:
	"""(day, row) for each prayer day that falls before *until*, a yearly one on this year's date."""
	pairs = []
	for r in mh.rows(
		PRAYER_DAY, {}, ["name", "day_title", "prayer_date", "repeats_yearly", "focus"], limit=0
	):
		day = get_next_day(r.prayer_date, r.repeats_yearly, start)
		if day and day <= until:
			pairs.append(
				(
					day,
					mh.row(r.day_title, PRAYER_DAY, r.name, meta=_(r.focus), tone="green", date=mh.iso(day)),
				)
			)
	return pairs


def _nations() -> dict:
	"""How many entries each list of The Nations holds, each bar opening its list."""
	rows = [
		{
			"label": _(label),
			"value": mh.count(doctype),
			"color": NATIONS_COLOR,
			"doctype": doctype,
			"filters": {},
		}
		for label, doctype in NATIONS.items()
		if mh.can_read(doctype)
	]
	return mh.section(
		"bars",
		"nations",
		_("The Nations"),
		reads=tuple(NATIONS.values()),
		rows=rows,
		total_label=_("entries"),
		empty=_("Nothing here yet."),
	)
