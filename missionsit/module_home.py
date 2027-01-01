# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Building blocks for the module home pages.

Every module's desk home is a Page that mounts the shared island in
public/js/module_home.island.js. Each page's `get_home` returns one payload in the shape
below, built from these helpers, and the island draws it:

	{
		"module": "trips",               # the page name, which also picks the accent colour
		"title", "icon", "lede", "headline",
		"stats":    [stat(...)],         # up to four figures in the header
		"actions":  [action(...)],       # "New ..." buttons in the header
		"attention":[attention(...)],    # work waiting, folded to "All clear" when nothing is
		"sections": [section(...)],      # lists, progress, bars, charts, days, checklist, faq
		"links":    links(sidebar),      # every list in the module's sidebar, with its count
	}

Every read goes through `frappe.get_list`, so a reader only counts and sees what they could
open in the desk. A doctype that is missing or fails to read gives nothing rather than
blanking the page.
"""

import re
from collections import Counter
from html import unescape

import frappe
from frappe import _
from frappe.utils import flt

# How many of each frequency fall in a month, for turning commitments into a monthly figure.
PER_MONTH = {"Monthly": 1, "Quarterly": 1 / 3, "Annual": 1 / 12}

MONTHS = 12

EN_DASH = chr(0x2013)


# --- Reading -------------------------------------------------------------------------------


def can_read(doctype: str) -> bool:
	return bool(frappe.db.exists("DocType", doctype)) and bool(frappe.has_permission(doctype, "read"))


def rows(
	doctype: str,
	filters: dict | None = None,
	fields: list[str] | None = None,
	order_by: str | None = None,
	limit: int = 0,
	or_filters: dict | None = None,
) -> list:
	"""The matching records the reader may see. Empty when the doctype is missing, the reader
	cannot read it, or the read fails."""
	if not can_read(doctype):
		return []
	try:
		return frappe.get_list(
			doctype,
			filters=filters or {},
			or_filters=or_filters,
			fields=fields or ["name"],
			order_by=order_by or "creation desc",
			limit_page_length=limit,
		)
	except Exception:
		frappe.log_error(title=f"Module home list {doctype}")
		return []


def count(doctype: str, filters: dict | None = None) -> int:
	"""How many *doctype* records match *filters* that the reader may see."""
	if not can_read(doctype):
		return 0
	try:
		found = frappe.get_list(
			doctype,
			filters=filters or {},
			fields=[{"COUNT": "*", "as": "total"}],
			order_by=None,
			limit_page_length=0,
		)
		return found[0].total if found else 0
	except Exception:
		frappe.log_error(title=f"Module home count {doctype}")
		return 0


def titles(doctype: str, field: str, names) -> dict[str, str]:
	"""*field* for each of *names*, read in one query, for showing a link as a readable name. Where a page
	asks for it (`frappe.flags.only_readable_names`), only of the records the reader may read."""
	names = [n for n in set(names) if n]
	if not names or not frappe.db.exists("DocType", doctype):
		return {}
	filters, fields = {"name": ["in", names]}, ["name", field]
	if frappe.flags.only_readable_names:
		found = rows(doctype, filters, fields)
	else:
		found = frappe.get_all(doctype, filters=filters, fields=fields)
	return {r.name: r.get(field) for r in found if r.get(field)}


def link_titles(doctype: str, field: str, names) -> dict[str, str]:
	"""The names that the link *field* of *doctype* shows for the IDs in *names*. Empty for any other field."""
	link = frappe.get_meta(doctype).get_field(field)
	if not link or link.fieldtype != "Link":
		return {}
	meta = frappe.get_meta(link.options)
	return titles(link.options, meta.title_field, names) if meta.show_title_field_in_link else {}


# The link fields to a person or a named record, with the doctype and the field that holds the name. Their
# IDs are series numbers such as MSN-00001, so a page shows the name instead.
NAME_LINKS = {
	"missionary": ("Mit Directory Missionaries", "missionary_name"),
	"supporter": ("Mit Contacts Supporter", "full_name"),
	"fund": ("Mit Stewardship Fund", "fund_name"),
	"trip": ("Mit Trips", "trip_name"),
	"campaign": ("Mit Web App Campaign", "campaign_name"),
	"donation_page": ("Mit Stewardship Donation Page", "title"),
	"prayer_team": ("Mit Prayer Team", "team_name"),
}


def with_names(rows: list, *fields: str) -> list:
	"""*rows*, with the ID in each of *fields* (NAME_LINKS) replaced by the name.
	Use it only on rows that are shown, never on rows whose IDs still filter or match other rows."""
	for field in fields:
		doctype, name_field = NAME_LINKS[field]
		names = titles(doctype, name_field, [row.get(field) for row in rows])
		for row in rows:
			if row.get(field):
				row[field] = names.get(row[field], row[field])
	return rows


def one_currency(records, field: str = "currency") -> str | None:
	"""The currency when every record shares one. Amounts in different currencies cannot be
	added, so a total only names a currency when they agree."""
	found = {r.get(field) for r in records if r.get(field)}
	return found.pop() if len(found) == 1 else None


def sum_in_currency(amounts, currency: str | None = None) -> tuple[float, int]:
	"""The total of *amounts*, pairs of (amount, currency), that are in *currency*, and how many of them
	are in another one and left out. An empty currency counts as *currency*, which is the site's own
	when none is given."""
	amounts = list(amounts)
	currency = (
		currency
		or frappe.db.get_default("currency")
		or one_currency([{"currency": own} for _amount, own in amounts])
	)
	counted = [amount for amount, own in amounts if not own or own == currency]
	return flt(sum(flt(amount) for amount in counted), 9), len(amounts) - len(counted)


def main_currency(records) -> str | None:
	"""The currency that most of *records* are in. One without a currency counts as the site's own, which also
	wins a tie."""
	site = frappe.db.get_default("currency")
	found = Counter(r.get("currency") or site for r in records)
	return max(found, key=lambda own: (found[own], own == site, own or ""), default=site)


def in_currency(records, currency: str | None = None) -> tuple[list, str | None, int]:
	"""Those of *records* that can be added up in *currency*, or else in the one that most are in; that
	currency; and how many are in another one and left out."""
	currency = currency or main_currency(records)
	kept = [r for r in records if (r.get("currency") or currency) == currency]
	return kept, currency, len(records) - len(kept)


def left_out_text(count: int) -> str:
	"""What to say beside a total that leaves *count* amounts in other currencies out; empty when none."""
	if not count:
		return ""
	return plural(
		count,
		_("1 amount in another currency is not counted."),
		_("{0} amounts in other currencies are not counted."),
	)


def plain_text(content: str | None) -> str:
	"""The text of an editor field, for a page that prints it as text: a paragraph, a heading or a list item
	ends in a line break, and &amp; is an & again."""
	content = re.sub(r"</(p|div|li|h\d|blockquote)>|<br\s*/?>", "\n", content or "", flags=re.IGNORECASE)
	return re.sub(r"\n\s*\n+", "\n\n", unescape(frappe.utils.strip_html(content))).strip()


def excerpt(text: str | None, limit: int = 140) -> str:
	"""Plain text from *text*, cut at a word near *limit* characters."""
	plain = " ".join(plain_text(text).split())
	if len(plain) <= limit:
		return plain
	return plain[:limit].rsplit(" ", 1)[0] + "…"


def join(*parts) -> str:
	"""The non-empty *parts*, joined with a middle dot, for a row's meta line."""
	return " · ".join(str(p) for p in parts if p)


EARLIEST = "1900-01-01"


def today():
	return frappe.utils.getdate()


def days_ago(days: int):
	return frappe.utils.add_days(today(), -days)


def days_ahead(days: int):
	return frappe.utils.add_days(today(), days)


def on_or_before(date) -> list:
	"""A date filter for *date* or earlier that leaves out records with no date. Frappe's list filters
	count an empty date as before any date, so a plain "<" would also count them."""
	return ["between", [EARLIEST, date]]


def before(date) -> list:
	"""A date filter for the days before *date*, leaving out records with no date."""
	return on_or_before(frappe.utils.add_days(date, -1))


def iso(date) -> str | None:
	return str(frappe.utils.getdate(date)) if date else None


def date_range(start, end=None, fmt: str = "d MMM") -> str:
	"""*start* to *end* as short dates joined by an en dash, or *start* alone. The end carries
	the year, so a range reads "4 Mar to 18 Apr 2027", joined by an en dash."""
	if not start:
		return ""
	first = frappe.utils.formatdate(start, fmt)
	if not end:
		return first
	return f"{first} {EN_DASH} {frappe.utils.formatdate(end, f'{fmt} yyyy')}"


# --- Payload pieces ------------------------------------------------------------------------


def stat(label: str, value, doctype: str | None = None, filters: dict | None = None, **extra) -> dict:
	"""A figure in the header. `money` and `currency` format it as an amount; `hint` is a short
	line under it."""
	return {"label": label, "value": value or 0, "doctype": doctype, "filters": filters or {}, **extra}


def action(label: str, doctype: str, icon: str = "plus", primary: bool = False) -> dict:
	"""A "New ..." button. Left out when the reader cannot create *doctype*."""
	if not frappe.db.exists("DocType", doctype) or not frappe.has_permission(doctype, "create"):
		return None
	return {"label": label, "doctype": doctype, "icon": icon, "primary": primary}


def link_action(label: str, url: str, icon: str = "external-link", primary: bool = False) -> dict:
	"""A header button that opens a page of the site in a new tab."""
	return {"label": label, "url": url, "icon": icon, "primary": primary}


def copy_action(label: str, text: str, icon: str = "copy") -> dict:
	"""A header button that copies *text*, such as a link to share."""
	return {"label": label, "copy": text, "icon": icon}


def attention(label: str, doctype: str, filters: dict, icon: str) -> dict | None:
	"""One line of work waiting: its count and the list filter that opens it."""
	if not can_read(doctype):
		return None
	return {
		"label": label,
		"doctype": doctype,
		"filters": filters,
		"icon": icon,
		"count": count(doctype, filters),
	}


def section(kind: str, key: str, title: str, area: str = "main", **data) -> dict:
	"""A block on the page. *kind* is one of list, progress, bars, chart, days, checklist, faq,
	switches.
	*area* is main (the wide column), side, or full."""
	return {"kind": kind, "key": key, "title": title, "area": area, **data}


def more(label: str, doctype: str, filters: dict | None = None) -> dict:
	"""The "See all" link under a section."""
	return {"label": label, "doctype": doctype, "filters": filters or {}}


def row(title: str, doctype: str, name: str, **extra) -> dict:
	"""A line in a list section. Optional: meta, badge, tone, date, amount, currency, action."""
	return {"title": title or name, "doctype": doctype, "name": name, **extra}


def row_action(label: str, method: str, args: dict, done: str, icon: str = "check") -> dict:
	"""A button on a row that calls a whitelisted *method* with *args*, then shows *done*."""
	return {"label": label, "method": method, "args": args, "done": done, "icon": icon}


def bar_rows(
	doctype: str, field: str, filters: dict | None = None, order: list | None = None, limit: int = 0
):
	"""Counts of *doctype* grouped by *field*, in *order* first and then largest first, each
	opening the list filtered to it."""
	totals = {}
	for r in rows(doctype, filters, ["name", field]):
		key = r.get(field) or ""
		totals[key] = totals.get(key, 0) + 1
	keys = [k for k in (order or []) if k in totals]
	keys += sorted((k for k in totals if k not in keys), key=lambda k: totals[k], reverse=True)
	if limit:
		keys = keys[:limit]
	labels = link_titles(doctype, field, keys)
	return [
		{
			"label": labels.get(k) or (_(k) if k else _("Not set")),
			"value": totals[k],
			"doctype": doctype,
			"filters": {**(filters or {}), field: k if k else ["is", "not set"]},
		}
		for k in keys
	]


def sum_rows(doctype: str, field: str, amount: str, filters: dict | None = None, limit: int = 0):
	"""Totals of *amount* on *doctype* grouped by *field*, largest first, their currency, and how many records
	in other currencies they leave out."""
	totals = {}
	found, currency, left_out = in_currency(rows(doctype, filters, ["name", field, amount, "currency"]))
	for r in found:
		key = r.get(field) or ""
		totals[key] = totals.get(key, 0) + (r.get(amount) or 0)
	keys = sorted(totals, key=lambda k: totals[k], reverse=True)
	if limit:
		keys = keys[:limit]
	labels = link_titles(doctype, field, keys)
	bars = [
		{
			"label": labels.get(k) or (_(k) if k else _("Not set")),
			"value": round(totals[k], 2),
			"doctype": doctype,
			"filters": {**(filters or {}), field: k if k else ["is", "not set"]},
		}
		for k in keys
	]
	return bars, currency, left_out


def month_keys(months: int = MONTHS, ahead: int = 0) -> list:
	"""The first day of each of *months* months, ending *ahead* months after this one."""
	start = frappe.utils.add_months(today().replace(day=1), -(months - 1 - ahead))
	return [frappe.utils.add_months(start, i) for i in range(months)]


def month_labels(months: list) -> list[str]:
	"""Short month names, with the year on the first month and on each January."""
	return [m.strftime("%b %Y") if i == 0 or m.month == 1 else m.strftime("%b") for i, m in enumerate(months)]


def by_month(records, date_field: str, months: list, value=lambda r: 1) -> list:
	"""*value* of *records* added up in each of *months*."""
	index = {(m.year, m.month): i for i, m in enumerate(months)}
	totals = [0] * len(months)
	for r in records:
		date = r.get(date_field)
		if not date:
			continue
		date = frappe.utils.getdate(date)
		i = index.get((date.year, date.month))
		if i is not None:
			totals[i] += value(r)
	return [round(v, 2) for v in totals]


def links(sidebar: str) -> list[dict]:
	"""Every list in *sidebar*, in its order, with how many records the reader can see and
	whether they can add one. Lists the reader cannot open are left out."""
	if not frappe.db.exists("Sidebar", sidebar):
		return []
	out = []
	for item in frappe.get_doc("Sidebar", sidebar).items:
		if item.type != "Link" or item.link_type != "DocType" or item.hidden or not item.link_to:
			continue
		if not can_read(item.link_to):
			continue
		single = frappe.get_meta(item.link_to).issingle
		out.append(
			{
				"label": _(item.label),
				"doctype": item.link_to,
				"icon": item.icon or "list",
				"count": None if single else count(item.link_to),
				"single": bool(single),
				"can_create": not single and bool(frappe.has_permission(item.link_to, "create")),
			}
		)
	return out


def home(
	module: str,
	title: str,
	icon: str,
	sidebar: str,
	lede: str = "",
	headline: str = "",
	stats=None,
	actions=None,
	attention_rows=None,
	sections=None,
) -> dict:
	"""The whole payload, with the empty pieces dropped."""
	return {
		"module": module,
		"title": title,
		"icon": icon,
		"lede": lede,
		"headline": headline,
		"stats": [s for s in stats or [] if s],
		"actions": [a for a in actions or [] if a],
		"attention": [a for a in attention_rows or [] if a],
		"sections": [s for s in sections or [] if s],
		"links": links(sidebar),
	}


def plural(n: int, one: str, many: str) -> str:
	"""*one* when *n* is 1, otherwise *many* with {0} filled in. Pass both already translated,
	so the translation tools find the strings at the call."""
	return one if n == 1 else many.format(n)
