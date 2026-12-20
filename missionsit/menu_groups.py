# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A module's menu grouped by how the reader uses each list: In Use, Rarely Used and Never Used.

A list is In Use when one of its records the reader can see was added or changed within the menu's
In Use days, or when the module home's Waiting on you has something in it. It is Rarely Used when it
has records but none that recent, and Never Used when it has none. Until the reader has records in
MIN_LISTS_USED lists the menu stays as it ships, so a new user does not see everything under Never Used.

Each reader's groups are worked out at most once a day and kept in the cache, so a link does not move in
the middle of their work. missionsit/public/js/menu_groups.js draws them in the desk menu.
"""

import frappe
from frappe.utils import add_days, getdate, today

from missionsit import module_home as mh
from missionsit.mit_configs.settings import ModuleSettings

GROUPS = ("in_use", "rarely_used", "never_used")
MIN_LISTS_USED = 3
# The menus that are grouped: the module home whose Waiting on you keeps a list In Use, and the
# settings page that holds the menu's In Use days.
MENUS = {
	"Missionary": (
		"missionsit.mit_missionary.page.missionary.missionary",
		"Mit Configs Missionary Settings",
	),
}
CACHE_PREFIX = "missionsit:menu_groups"


@frappe.whitelist(methods=["GET"])
def get_menu_groups(sidebar: str, refresh: bool = False) -> dict | None:
	"""The reader's lists in *sidebar*, by group, or None when the menu stays as it ships. *refresh*
	works them out again, after the reader adds to a list that was not In Use."""
	if sidebar not in MENUS:
		return None
	key = f"{CACHE_PREFIX}:{sidebar}:{frappe.session.user}:{today()}"
	if not frappe.utils.sbool(refresh):
		cached = frappe.cache.get_value(key)
		if cached is not None:
			return cached["groups"]
	groups = get_groups(sidebar)
	frappe.cache.set_value(key, {"groups": groups}, expires_in_sec=24 * 60 * 60)
	return groups


def get_groups(sidebar: str) -> dict | None:
	"""Each list of *sidebar* that the reader may open, in its group, or None when the reader has records
	in fewer than MIN_LISTS_USED lists."""
	home, settings = MENUS[sidebar]
	since = getdate(add_days(today(), -ModuleSettings(settings).menu_in_use_days))
	waiting = _get_waiting(home)
	groups = {group: [] for group in GROUPS}
	for doctype in _get_menu_doctypes(sidebar):
		if not mh.can_read(doctype):
			continue
		latest = frappe.get_list(doctype, pluck="modified", order_by="modified desc", limit_page_length=1)
		if doctype in waiting or (latest and getdate(latest[0]) >= since):
			groups["in_use"].append(doctype)
		elif latest:
			groups["rarely_used"].append(doctype)
		else:
			groups["never_used"].append(doctype)
	if len(groups["in_use"]) + len(groups["rarely_used"]) < MIN_LISTS_USED:
		return None
	return groups


def _get_menu_doctypes(sidebar: str) -> list[str]:
	"""The lists that *sidebar* links to, in menu order."""
	items = frappe.get_all(
		"Sidebar Item",
		filters={"parent": sidebar, "parenttype": "Sidebar", "type": "Link", "link_type": "DocType"},
		pluck="link_to",
		order_by="idx",
	)
	return list(dict.fromkeys(items))


def _get_waiting(home: str) -> set[str]:
	"""The lists with something in the module home's Waiting on you."""
	try:
		rows = frappe.get_attr(f"{home}.get_attention")()
	except Exception:
		frappe.log_error(title=f"Menu groups attention {home}")
		return set()
	return {row["doctype"] for row in rows if row and row.get("count")}
