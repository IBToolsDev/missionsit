# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The letter editor's registry and renderer.

Any doctype can have letters: it keeps its blocks in a Table field of Mit Correspondence Editor Block and is
named in the registry. The registry is the built-in doctypes below, then every app's `mit_letter_editor` hook,
then the rows of the Mit Correspondence Editor single, each later one overriding the earlier.

One set of blocks renders three ways: email, PDF and web. Every block is inline-styled and table-based, so the
same markup works in email clients, the PDF renderer and the browser; the mode only changes the wrapper.
"""

import re
from urllib.parse import quote

import frappe
from frappe.utils import escape_html, formatdate, get_url

EDITOR = "Mit Correspondence Editor"
BLOCK = "Mit Correspondence Editor Block"
MISSIONARY = "Mit Directory Missionaries"
TEMPLATE = "mit_correspondence/doctype/mit_correspondence_editor/templates/letter.html"

MODES = ("email", "pdf", "web")
BLOCK_TYPES = (
	"Heading",
	"Text",
	"Image",
	"Two Images",
	"Prayer Requests",
	"Praises",
	"Quote",
	"Button",
	"Divider",
)
BLOCK_FIELDS = (
	"block_type",
	"heading",
	"content",
	"image",
	"image_2",
	"caption",
	"items",
	"button_label",
	"button_url",
)
MERGE_FIELD = re.compile(r"\{([a-z][a-z0-9_]{0,39})\}")

BUILTIN = {
	"Mit Correspondence Prayer Letter": {
		"blocks_field": "blocks",
		"title_field": "title",
		"legacy_field": "content",
		"date_field": "letter_date",
		"cover_field": "cover_image",
		"intro_field": "intro",
		"outputs": ["email", "pdf", "web"],
		"merge_fields": ["first_name", "full_name"],
	},
	"Mit Correspondence Email Campaign": {
		"blocks_field": "blocks",
		"title_field": "subject",
		"legacy_field": "content",
		"outputs": ["email"],
		"merge_fields": ["first_name", "full_name"],
	},
}

DEFAULTS = {
	"blocks_field": "blocks",
	"title_field": None,
	"legacy_field": None,
	"date_field": None,
	"cover_field": None,
	"intro_field": None,
	"outputs": ["email", "pdf"],
	"block_types": list(BLOCK_TYPES),
	"merge_fields": [],
}


# --- Registry --------------------------------------------------------------------------------------------


def _lines(text: str | None) -> list[str]:
	return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _settings():
	if not frappe.db.exists("DocType", EDITOR):  # before the first migrate
		return frappe._dict()
	return frappe.get_cached_doc(EDITOR)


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
		frappe.throw(frappe._("{0} does not have the letter editor.").format(doctype))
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
	return style


# --- Render ----------------------------------------------------------------------------------------------


def _abs(url: str | None) -> str:
	if not url:
		return ""
	return url if url.startswith(("http://", "https://")) else get_url(url)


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
				caption=get("caption"),
				# not "items": in Jinja, b.items would be the dict's .items() method
				list_items=_lines(get("items")),
				button_label=get("button_label"),
				button_url=get("button_url"),
			)
		)
	if not blocks and config.get("legacy_field") and doc.get(config["legacy_field"]):
		blocks.append(frappe._dict(type="Text", content=doc.get(config["legacy_field"])))
	return blocks


def get_context(doc, mode: str, config: dict | None = None) -> dict:
	config = config or get_config(doc.doctype)
	style = get_style(doc.get("missionary"))
	date = doc.get(config["date_field"]) if config.get("date_field") else None
	return {
		"mode": mode,
		"title": (doc.get(config["title_field"]) if config.get("title_field") else None)
		or doc.get("title")
		or doc.get("subject")
		or "",
		"intro": doc.get(config["intro_field"]) if config.get("intro_field") else None,
		"letter_date": formatdate(date, "MMMM d, yyyy") if date else "",
		"cover_image": _abs(doc.get(config["cover_field"])) if config.get("cover_field") else "",
		"blocks": get_blocks(doc, config),
		"style": style,
		"logo": _abs(style.logo),
		"primary": style.primary_color,
		"accent": style.accent_color,
		"web_url": get_url(f"/letter/{quote(doc.name)}") if is_published(doc) else None,
	}


def render(doc, mode: str = "email", fragment: bool = False, merge: dict | None = None) -> str:
	"""The letter as HTML. *fragment* leaves out <html> and <body> (for frappe.sendmail, which wraps the
	message itself). *merge* fills in {merge_fields} for one recipient."""
	if mode not in MODES:
		frappe.throw(frappe._("Unknown letter output: {0}").format(mode))
	config = get_config(doc.doctype)
	context = get_context(doc, mode, config)
	context["fragment"] = fragment
	html = frappe.render_template(TEMPLATE, context)
	if merge is not None:
		html = apply_merge(html, merge, config.get("merge_fields") or [])
	return html


def apply_merge(html: str, values: dict, allowed: list[str]) -> str:
	"""Replace {name} with the recipient's value for each allowed name. The value is escaped; a name that
	is not allowed, or has no value, is left as written. Writers never get Jinja: a letter is data."""

	def fill(match):
		name = match.group(1)
		if name not in allowed or values.get(name) in (None, ""):
			return match.group(0)
		return escape_html(str(values[name]))

	return MERGE_FIELD.sub(fill, html)


def is_published(doc) -> bool:
	"""A letter that anyone may read on the web: a Prayer Letter marked Publish on Web."""
	return bool(doc.doctype == "Mit Correspondence Prayer Letter" and doc.get("publish_on_web") and doc.name)
