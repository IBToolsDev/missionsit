# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The letter editor's registry and renderer.

Any doctype can have letters: it keeps its blocks in a Table field of Mit Configs Editor Block and is
named in the registry. The registry is the built-in doctypes below, then every app's `mit_letter_editor` hook,
then the rows on the Editor tab of the Mit Configs Settings single, each later one overriding the earlier.

One set of blocks renders as email, PDF, print, web or a text message. Every block is inline-styled and
table-based, so the same markup works in email clients, the PDF renderer and the browser; the mode only changes
the wrapper. On paper, links print as QR codes. Pages smaller than a letter (bulletin inserts, prayer cards) are
laid out several to a sheet by paper.py.
"""

import re
from html import unescape
from urllib.parse import quote

import frappe
from frappe.utils import escape_html, flt, formatdate, get_url, strip_html_tags
from frappe.utils.html_utils import sanitize_html

from missionsit.mit_configs.editor import paper

SETTINGS = "Mit Configs Settings"
BLOCK = "Mit Configs Editor Block"
MISSIONARY = "Mit Directory Missionaries"
TEMPLATE = "mit_configs/editor/templates/letter.html"

HTML_MODES = ("email", "pdf", "print", "web")
MODES = (*HTML_MODES, "sms")  # sms is plain text, short enough to text
PAPER_MODES = ("pdf", "print")
# What a letter shows besides its blocks; a card's back has room for only the give link.
PARTS = ("head", "signature", "give", "footer")
SMS_ROOM = 306  # two text messages of plain characters
BLOCK_TYPES = (
	"Heading",
	"Text",
	"Image",
	"Two Images",
	"Three Photos",
	"Photo & Text",
	"Prayer Requests",
	"Praises",
	"Quote",
	"Scripture",
	"Callout",
	"By the Numbers",
	"Schedule",
	"Goal",
	"Video",
	"Button",
	"Sign-off",
	"Divider",
	"Spacer",
	"HTML",
)
BLOCK_FIELDS = (
	"block_type",
	"heading",
	"content",
	"html",
	"image",
	"image_2",
	"image_3",
	"align",
	"caption",
	"items",
	"percent",
	"button_label",
	"button_url",
)
# An HTML block is part of a page, so it may not bring its own page.
_PAGE_TAGS = {"html", "head", "meta", "link", "body", "title", "style"}
YOUTUBE = re.compile(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/)|youtu\.be/)([\w-]{11})")
MERGE_FIELD = re.compile(r"\{([a-z][a-z0-9_]{0,39})\}")
# A supporter whose name has one of these is not a person, so its first word is no first name.
CHURCH_WORDS = {
	"church",
	"chapel",
	"fellowship",
	"ministries",
	"mission",
	"iglesia",
	"capilla",
	"ministerios",
}

BUILTIN = {
	"Mit Correspondence Prayer Letter": {
		"blocks_field": "blocks",
		"title_field": "title",
		"legacy_field": "content",
		"date_field": "letter_date",
		"cover_field": "cover_image",
		"intro_field": "intro",
		"outputs": ["email", "pdf", "print", "web", "sms"],
		"merge_fields": ["first_name", "full_name"],
	},
	"Mit Correspondence Email Campaign": {
		"blocks_field": "blocks",
		"title_field": "subject",
		"legacy_field": "content",
		"outputs": ["email"],
		"merge_fields": ["first_name", "full_name"],
	},
	"Mit Correspondence Newsletter": {
		"blocks_field": "blocks",
		"title_field": "title",
		"date_field": "issue_date",
		"cover_field": "cover_image",
		"intro_field": "intro",
		"issue_field": "issue_number",
		"outputs": ["email", "pdf", "print", "web"],
		"merge_fields": ["first_name", "full_name"],
		"web_route": "newsletter",
	},
	"Mit Correspondence Bulletin Insert": {
		"blocks_field": "blocks",
		"title_field": "title",
		"date_field": "insert_date",
		"cover_field": "cover_image",
		"outputs": ["pdf", "print"],
		"page": "half-letter",
		# the footer is written for email (why you got it, how to stop), so paper pieces leave it off
		"parts": ["head", "signature", "give"],
	},
	"Mit Correspondence Prayer Card": {
		"blocks_field": "blocks",
		"title_field": "tagline",
		"cover_field": "front_photo",
		"outputs": ["pdf", "print"],
		"page_field": "card_size",
		"sides_field": "sides",
		"parts": ["give"],
		"block_types": [
			"Heading",
			"Text",
			"Image",
			"Prayer Requests",
			"Praises",
			"Quote",
			"Scripture",
			"Callout",
			"By the Numbers",
			"Button",
			"Sign-off",
			"Divider",
			"Spacer",
		],
	},
}

DEFAULTS = {
	"blocks_field": "blocks",
	"title_field": None,
	"legacy_field": None,
	"date_field": None,
	"cover_field": None,
	"intro_field": None,
	"issue_field": None,
	"outputs": ["email", "pdf"],
	"block_types": list(BLOCK_TYPES),
	"merge_fields": [],
	"page": "letter",
	"page_field": None,
	"sides_field": None,
	"parts": list(PARTS),
	"web_route": "letter",
	# Required fields set in the editor's own panel, so nothing sits above the letter on its form.
	"editor_fields": ["missionary"],
}


# --- Registry --------------------------------------------------------------------------------------------


def _pairs(text: str | None) -> list[tuple[str, str]]:
	"""Lines of "first | second", as (first, second); a line with no bar is all first."""
	pairs = []
	for line in _lines(text):
		first, _, second = line.partition("|")
		pairs.append((first.strip(), second.strip()))
	return pairs


def _video_thumbnail(url: str | None) -> str:
	"""The thumbnail YouTube serves for a video link, or nothing for other links."""
	match = YOUTUBE.search(url or "")
	return f"https://img.youtube.com/vi/{match.group(1)}/hqdefault.jpg" if match else ""


def _lines(text: str | None) -> list[str]:
	return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _settings():
	if not frappe.db.exists("DocType", SETTINGS):  # before the first migrate
		return frappe._dict()
	return frappe.get_cached_doc(SETTINGS)


def _preset(row) -> dict:
	return {} if row.is_standard else {f: row.get(f) for f in BLOCK_FIELDS[1:] if row.get(f)}


def get_palette(block_types: list[str] | None = None) -> list[dict]:
	"""The blocks the editor offers, in order: the active rows of the settings' Blocks tab, then any standard
	type the tab does not list yet. A group comes with its blocks, in order, and adds them all at once.
	*block_types* keeps only blocks of those types; a group keeps those of its blocks."""
	rows = _settings().get("palette") or []
	allowed = set(block_types) if block_types is not None else set(BLOCK_TYPES)
	members: dict[str, list[dict]] = {}
	for row in rows:
		if row.in_group and row.block_type in allowed:
			members.setdefault(row.in_group, []).append(
				{"block_type": row.block_type, "preset": _preset(row)}
			)
	palette = []
	for row in rows:
		if not row.is_active or row.in_group:
			continue
		if row.is_group:
			if members.get(row.group_key):
				palette.append({"label": row.label, "is_group": 1, "blocks": members[row.group_key]})
		elif row.block_type in allowed:
			palette.append(
				{
					"label": row.label,
					"block_type": row.block_type,
					"is_standard": 1 if row.is_standard else 0,
					"preset": _preset(row),
				}
			)
	listed = {row.block_type for row in rows if row.is_standard and not row.in_group}
	palette += [
		{"label": t, "block_type": t, "is_standard": 1, "preset": {}}
		for t in BLOCK_TYPES
		if t not in listed and t in allowed
	]
	return palette


def get_registry() -> dict[str, dict]:
	"""Every doctype with the letter editor, and its configuration."""
	registry: dict[str, dict] = {}
	for doctype, config in BUILTIN.items():
		registry[doctype] = {**DEFAULTS, **config}
	# A list hook, so each app's entries are kept whole: [{"doctype": "My Letter", "outputs": ["email"]}, ...]
	for hooked in frappe.get_hooks("mit_letter_editor") or []:
		if isinstance(hooked, dict) and hooked.get("doctype"):
			config = {k: v for k, v in hooked.items() if k != "doctype"}
			registry[hooked["doctype"]] = {**DEFAULTS, **registry.get(hooked["doctype"], {}), **config}
	for row in _settings().get("doctypes") or []:
		if not row.document_type:
			continue
		if not row.enabled:
			registry.pop(row.document_type, None)
			continue
		outputs = [m for m in MODES if row.get(f"output_{m}")]
		registry[row.document_type] = {
			**DEFAULTS,
			**registry.get(row.document_type, {}),
			**{
				key: row.get(key)
				for key in (
					"blocks_field",
					"title_field",
					"legacy_field",
					"date_field",
					"cover_field",
					"intro_field",
				)
				if row.get(key)
			},
			"outputs": outputs or ["email"],
			"block_types": [t for t in _lines(row.block_types) if t in BLOCK_TYPES] or list(BLOCK_TYPES),
			"merge_fields": _lines(row.merge_fields),
		}
	return registry


def get_config(doctype: str) -> dict:
	"""The configuration of one doctype; throws when the doctype has no letter editor."""
	config = get_registry().get(doctype)
	if not config:
		frappe.throw(frappe._("{0} does not have the editor.").format(doctype))
	return config


# --- Look ------------------------------------------------------------------------------------------------


def get_style(missionary: str | None) -> frappe._dict:
	"""The organization's default look, with the missionary's own style on top."""
	settings = _settings()
	style = frappe._dict(
		display_name=settings.get("display_name"),
		logo=settings.get("logo"),
		primary_color=settings.get("primary_color") or "#2b6cb0",
		accent_color=settings.get("accent_color") or "#2f855a",
		give_url=settings.get("give_url"),
		give_label=settings.get("give_label") or frappe._("Support our ministry"),
		signature=None,
		footer=settings.get("footer"),
	)
	if missionary:
		style.display_name = (
			frappe.db.get_value(MISSIONARY, missionary, "missionary_name") or style.display_name
		)
		own = next((row for row in settings.get("styles") or [] if row.missionary == missionary), None)
		if own:
			for key in (
				"display_name",
				"logo",
				"primary_color",
				"accent_color",
				"give_url",
				"signature",
				"footer",
			):
				if own.get(key):
					style[key] = own.get(key)
	style.give_url = _link(style.give_url)
	return style


# --- Render ----------------------------------------------------------------------------------------------


def _abs(url: str | None) -> str:
	"""*url* as a full web address, or "" for anything but a web address or a path on this site."""
	url = (url or "").strip()
	if url.startswith(("http://", "https://")):
		return url
	return get_url(url) if url.startswith("/") and not url.startswith("//") else ""


def _link(url: str | None) -> str:
	"""*url* when a reader may follow it (web, mail or a path on this site), else "". Keeps out javascript:."""
	url = (url or "").strip()
	return url if url.startswith(("http://", "https://", "mailto:")) else _abs(url)


def get_blocks(doc, config: dict) -> list[frappe._dict]:
	"""The letter's blocks, ready for the templates. A letter with no blocks shows its old content field as
	one Text block, so letters written before the editor still render."""
	rows = doc.get(config["blocks_field"]) or []
	blocks = []
	for row in rows:
		get = row.get if hasattr(row, "get") else lambda key, r=row: getattr(r, key, None)
		if get("block_type") not in BLOCK_TYPES:
			continue
		blocks.append(
			frappe._dict(
				type=get("block_type"),
				heading=get("heading"),
				content=get("content") or "",
				image=_abs(get("image")),
				image_2=_abs(get("image_2")),
				image_3=_abs(get("image_3")),
				align=get("align") or "Left",
				caption=get("caption"),
				# not "items": in Jinja, b.items would be the dict's .items() method
				list_items=_lines(get("items")),
				pairs=_pairs(get("items")),
				percent=max(0, min(100, int(flt(get("percent"))))),
				button_label=get("button_label"),
				button_url=_link(get("button_url")),
				thumbnail=_abs(get("image")) or _video_thumbnail(_link(get("button_url"))),
				# the writer's own HTML, made safe for an email and a public page
				html=sanitize_html(get("html") or "", always_sanitize=True, disallowed_tags=_PAGE_TAGS),
			)
		)
	if not blocks and config.get("legacy_field") and doc.get(config["legacy_field"]):
		blocks.append(frappe._dict(type="Text", content=doc.get(config["legacy_field"])))
	return blocks


def get_context(doc, mode: str, config: dict | None = None) -> dict:
	config = config or get_config(doc.doctype)
	style = get_style(doc.get("missionary"))
	date = doc.get(config["date_field"]) if config.get("date_field") else None
	blocks = get_blocks(doc, config)
	if mode in PAPER_MODES:
		# paper cannot be clicked: each link prints as a QR code beside its address
		for block in blocks:
			if block.button_url:
				block.qr = paper.qr_data_uri(block.button_url)
		style.give_qr = paper.qr_data_uri(style.give_url) if style.give_url else None
	return {
		"mode": mode,
		"config": config,
		"parts": config.get("parts", PARTS),
		"title": (doc.get(config["title_field"]) if config.get("title_field") else None)
		or doc.get("title")
		or doc.get("subject")
		or "",
		"intro": doc.get(config["intro_field"]) if config.get("intro_field") else None,
		"letter_date": _date_line(doc, config, date),
		"cover_image": _abs(doc.get(config["cover_field"])) if config.get("cover_field") else "",
		"blocks": blocks,
		"style": style,
		"logo": _abs(style.logo),
		"primary": style.primary_color,
		"accent": style.accent_color,
		"web_url": get_url(web_path(doc)) if is_published(doc) else None,
	}


def _date_line(doc, config: dict, date) -> str:
	"""The line under the title: the date, after the issue number when the doctype has issues."""
	when = formatdate(date, "MMMM d, yyyy") if date else ""
	issue = doc.get(config["issue_field"]) if config.get("issue_field") else None
	if not issue:
		return when
	number = frappe._("Issue {0}").format(issue)
	return f"{number} \u00b7 {when}" if when else number


def render(doc, mode: str = "email", fragment: bool = False, merge: dict | None = None) -> str:
	"""The letter as HTML, or as plain text for sms. *fragment* leaves out <html> and <body> (for
	frappe.sendmail, which wraps the message itself). *merge* fills in {merge_fields} for one recipient.
	Without it an email keeps them, for its sender to fill in, and every other output greets a friend."""
	if mode not in MODES:
		frappe.throw(frappe._("Unknown letter output: {0}").format(mode))
	config = get_config(doc.doctype)
	if merge is None and mode != "email":
		merge = get_reader_names()
	if mode == "sms":
		text = sms_text(doc, config)
		if merge is not None:
			text = apply_text_merge(text, merge, config.get("merge_fields") or [])
		return text
	context = get_context(doc, mode, config)
	if mode in PAPER_MODES and paper.is_sheet(doc, config):
		html = _render_sheet(doc, context)
		return apply_merge(html, merge or {}, config.get("merge_fields") or [])
	context["fragment"] = fragment
	html = frappe.render_template(TEMPLATE, context)
	if merge is not None:
		html = apply_merge(html, merge, config.get("merge_fields") or [])
	return html


def _render_sheet(doc, context: dict) -> str:
	"""A page smaller than a letter, several to a sheet: a card's front and back, or one whole page."""
	config = context["config"]
	page = {**context, "fragment": True}
	if config.get("sides_field"):
		width, height = paper.get_face_size(paper.get_page(doc, config))
		front = {**context, "face_width": width, "face_height": height}
		faces = [frappe.render_template(paper.FRONT_TEMPLATE, front)]
		if paper.has_back(doc, config):
			faces.append(frappe.render_template(TEMPLATE, {**page, "parts": config.get("parts", PARTS)}))
	else:
		faces = [frappe.render_template(TEMPLATE, page)]
	return paper.render_sheet(doc, context, faces)


def _plain(html: str | None) -> str:
	"""HTML as one line of plain text."""
	return " ".join(unescape(strip_html_tags(html or "")).split())


def _shorten(text: str, room: int) -> str:
	"""*text* cut at a word to fit *room* characters, with "..." when cut."""
	if len(text) <= room:
		return text
	cut = text[: max(room - 3, 0)].rsplit(" ", 1)[0].rstrip(",;:.")
	return f"{cut}..." if cut else ""


def sms_text(doc, config: dict) -> str:
	"""The letter as a text message: who and what, the intro (or the start of the first paragraph), the
	first prayer requests when there is room, and the letter's link when it is published. Two messages at most."""
	context = get_context(doc, "sms", config)
	sender = context["style"].display_name
	head = f"{sender}: {context['title']}" if sender else context["title"]
	body = _plain(context["intro"]) or next(
		(_plain(b.content) for b in context["blocks"] if b.type == "Text" and _plain(b.content)), ""
	)
	prayers = next(
		(b.list_items for b in context["blocks"] if b.type == "Prayer Requests" and b.list_items), []
	)
	pray = frappe._("Pray: {0}").format("; ".join(prayers[:3])) if prayers else ""
	link = context["web_url"] or ""
	room = SMS_ROOM - len(head) - (len(link) + 1 if link else 0) - 1
	if pray and len(pray) + 1 > room // 2:
		pray = ""  # the letter's own words come first
	body = _shorten(body, room - (len(pray) + 1 if pray else 0))
	return "\n".join(part for part in (head, body, pray, link) if part)


def get_reader_names(first_name: str | None = None, full_name: str | None = None) -> dict:
	"""The merge values that greet one reader by name, or as a friend. Without a first name it is the first word
	of the full name, but a church keeps its whole name."""
	full_name = " ".join((full_name or "").split())
	words = full_name.split(" ")
	if not first_name and full_name:
		is_church = not CHURCH_WORDS.isdisjoint(word.lower().strip(".,") for word in words)
		first_name = full_name if is_church else words[0]
	return {
		"first_name": first_name or frappe._("friend"),
		"full_name": full_name or first_name or frappe._("friend"),
	}


def apply_text_merge(text: str, values: dict, allowed: list[str]) -> str:
	"""apply_merge for plain text: the values go in as written, with nothing to escape."""

	def fill(match):
		name = match.group(1)
		value = values.get(name) if name in allowed else None
		return str(value) if value not in (None, "") else match.group(0)

	return MERGE_FIELD.sub(fill, text)


def apply_merge(html: str, values: dict, allowed: list[str]) -> str:
	"""Replace {name} with the recipient's value for each allowed name. The value is escaped; a name that
	is not allowed, or has no value, is left as written. Writers never get Jinja: a letter is data."""

	def fill(match):
		name = match.group(1)
		if name not in allowed or values.get(name) in (None, ""):
			return match.group(0)
		return escape_html(str(values[name]))

	return MERGE_FIELD.sub(fill, html)


def get_web_doctypes() -> list[str]:
	"""The doctypes whose letters can be published on the web: a web output and a Web ID field."""
	return [
		doctype
		for doctype, config in get_registry().items()
		if "web" in config["outputs"]
		and frappe.db.exists("DocType", doctype)
		and frappe.get_meta(doctype).has_field("web_id")
	]


def is_published(doc) -> bool:
	"""A letter that anyone may read on the web: marked Publish on Web, with its Web ID."""
	return bool(doc.doctype in get_web_doctypes() and doc.get("publish_on_web") and doc.get("web_id"))


def web_path(doc) -> str:
	"""Where a published letter lives on the site: its Web ID, never its title."""
	route = get_registry().get(doc.doctype, {}).get("web_route") or "letter"
	return f"/{route}/{quote(doc.web_id)}"


def new_web_id() -> str:
	"""A letter's own public ID: random, so links cannot be guessed from titles, and unique across every
	doctype that publishes, since one page finds them all."""
	doctypes = get_web_doctypes()
	while True:
		web_id = frappe.generate_hash(length=12)
		if not any(frappe.db.exists(doctype, {"web_id": web_id}) for doctype in doctypes):
			return web_id
