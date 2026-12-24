# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What an AI agent needs to write a prayer letter in the Editor's blocks, and the one way it saves one.

An agent reads get_letter_blocks to learn the blocks, then calls draft_prayer_letter. That saves a Draft
with the person's own permissions and gives back the link that opens it in the Editor. It never sends,
publishes or changes a letter that exists. missionsit.ai.flow wraps both as Flow tools; nothing here
imports Flow.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_url_to_form, getdate, today
from frappe.utils.html_utils import sanitize_html

from missionsit.missionary_scope import reach_filters
from missionsit.mit_configs.editor import renderer
from missionsit.mit_configs.settings import ModuleSettings

PRAYER_LETTER = "Mit Correspondence Prayer Letter"
SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")
# Each block an agent may write: what it is for, and the fields it fills. "content" is the block's text,
# as simple HTML (<p>, <strong>, <em>, <ul>, <li>). HTML blocks stay with the person: raw HTML is theirs.
BLOCK_GUIDE = {
	"Heading": ("A section heading.", {"heading": "The heading text."}),
	"Text": ("Paragraphs of the letter.", {"content": "The text, as simple HTML."}),
	"Image": ("One photo.", {"image": "A photo's file URL.", "caption": "Optional caption."}),
	"Two Images": (
		"Two photos side by side.",
		{"image": "Left photo URL.", "image_2": "Right photo URL.", "caption": "Optional caption."},
	),
	"Three Photos": (
		"Three photos in a row.",
		{"image": "Left.", "image_2": "Middle.", "image_3": "Right.", "caption": "Optional caption."},
	),
	"Photo & Text": (
		"A photo beside text.",
		{
			"image": "A photo's file URL.",
			"align": "Left or Right: the photo's side.",
			"heading": "Optional heading.",
			"content": "The text, as simple HTML.",
			"caption": "Optional caption.",
		},
	),
	"Prayer Requests": (
		"A list of things to pray for.",
		{"heading": "Optional, e.g. Please pray for.", "items": "One request a line."},
	),
	"Praises": ("A list of answered prayers.", {"heading": "Optional.", "items": "One praise a line."}),
	"Quote": ("A quotation.", {"content": "The quote.", "caption": "Who said it."}),
	"Scripture": (
		"A Bible verse.",
		{"content": "The verse text.", "caption": "The reference, e.g. John 3:16."},
	),
	"Callout": ("A boxed note that stands out.", {"heading": "The heading.", "content": "The note."}),
	"By the Numbers": (
		"Figures from the field.",
		{"heading": "Optional.", "items": "One a line: number | label, e.g. 120 | Bibles given."},
	),
	"Schedule": (
		"Upcoming dates and places.",
		{"heading": "Optional.", "items": "One a line: date | place, e.g. Jan 12 | First Baptist, Dallas."},
	),
	"Goal": (
		"Progress toward a goal.",
		{
			"heading": "The goal.",
			"percent": "0 to 100.",
			"caption": "e.g. $3,200 of $5,000.",
			"button_label": "Optional.",
			"button_url": "Optional https link.",
		},
	),
	"Video": (
		"A link to a video. Email cannot play video, so it shows a picture that links to it.",
		{"button_url": "The video's https link.", "button_label": "Optional.", "caption": "Optional."},
	),
	"Button": ("A button that opens a link.", {"button_label": "The text.", "button_url": "An https link."}),
	"Sign-off": (
		"The closing words and names.",
		{"content": "The closing words.", "heading": "The names.", "image": "Optional photo URL."},
	),
	"Divider": ("A thin line between sections.", {}),
	"Spacer": ("Extra space between sections.", {}),
}
IMAGE_FIELDS = ("image", "image_2", "image_3")
URL_SCHEMES = ("https://", "http://", "mailto:")


def get_letter_blocks() -> dict:
	"""The blocks a prayer letter is built from, the fields each one fills, the merge fields, and the
	missionaries you may write for."""
	allowed = renderer.get_config(PRAYER_LETTER)["block_types"]
	return {
		"blocks": [
			{"block_type": name, "use": use, "fields": fields}
			for name, (use, fields) in BLOCK_GUIDE.items()
			if name in allowed
		],
		"merge_fields": [f"{{{field}}}" for field in renderer.get_config(PRAYER_LETTER)["merge_fields"]],
		"missionaries": frappe.get_list(
			renderer.MISSIONARY,
			filters=reach_filters(),
			fields=["name", "missionary_name"],
			limit=20,
			order_by="missionary_name asc",
		),
	}


def draft_prayer_letter(
	title: str,
	blocks: list[dict],
	missionary: str | None = None,
	intro: str | None = None,
	letter_date: str | None = None,
	cover_image: str | None = None,
) -> dict:
	"""Save a new Draft prayer letter with your permissions and return the link that opens it in the
	Editor. *blocks* is a list of {"block_type": ..., field: value}, with the fields that
	get_letter_blocks names. *missionary* is the Missionary record's name; leave it out to write as
	your own. Photos must be files already on this site. It never sends or publishes the letter."""
	if not frappe.has_permission(PRAYER_LETTER, "create"):
		frappe.throw(_("You may not create prayer letters."), frappe.PermissionError)
	missionary = missionary or frappe.db.get_value(renderer.MISSIONARY, {"user": frappe.session.user})
	if not missionary:
		frappe.throw(_("Name the missionary this letter is from."), title=_("No Missionary"))
	if not frappe.has_permission(renderer.MISSIONARY, "read", missionary):
		frappe.throw(_("You may not write letters for {0}.").format(missionary), frappe.PermissionError)

	doc = frappe.new_doc(PRAYER_LETTER)
	doc.update(
		{
			"title": (title or "").strip(),
			"missionary": missionary,
			"intro": intro,
			"letter_date": getdate(letter_date or today()),
			"cover_image": _check_image(cover_image),
			"status": "Draft",
			"publish_on_web": 0,
		}
	)
	for row in _clean_blocks(blocks):
		doc.append("blocks", row)
	doc.insert()
	return {
		"name": doc.name,
		"title": doc.title,
		"status": doc.status,
		"url": get_url_to_form(doc.doctype, doc.name),
	}


def _clean_blocks(blocks: list[dict]) -> list[dict]:
	"""*blocks* as rows of the Editor's block table. Refuses a block type or a field the guide does not
	name, so a mistake comes back to the agent instead of a letter that renders wrong."""
	allowed = set(renderer.get_config(PRAYER_LETTER)["block_types"]) & set(BLOCK_GUIDE)
	if not blocks or len(blocks) > SETTINGS.max_ai_blocks:
		frappe.throw(_("A letter needs 1 to {0} blocks.").format(SETTINGS.max_ai_blocks))
	rows = []
	for number, block in enumerate(blocks, 1):
		block_type = (block or {}).get("block_type")
		if block_type not in allowed:
			frappe.throw(
				_("Block {0}: {1} is not a block type. Use one of: {2}.").format(
					number, block_type, ", ".join(sorted(allowed))
				)
			)
		fields = BLOCK_GUIDE[block_type][1]
		unknown = sorted(set(block) - set(fields) - {"block_type"})
		if unknown:
			frappe.throw(
				_("Block {0} ({1}) has no field {2}. Its fields: {3}.").format(
					number, block_type, ", ".join(unknown), ", ".join(fields) or _("none")
				)
			)
		rows.append({"block_type": block_type, **_clean_fields(block, number)})
	return rows


def _clean_fields(block: dict, number: int) -> dict:
	row = {}
	for field, value in block.items():
		if field == "block_type" or value in (None, ""):
			continue
		if field in IMAGE_FIELDS:
			value = _check_image(value)
		elif field == "content":
			value = sanitize_html(str(value), always_sanitize=True)
		elif field == "percent":
			value = max(0, min(100, cint(value)))
		elif field == "align":
			value = "Right" if str(value).strip().lower() == "right" else "Left"
		elif field == "button_url":
			value = str(value).strip()
			if not value.startswith(URL_SCHEMES):
				frappe.throw(_("Block {0}: the link must start with https://.").format(number))
		else:
			value = str(value).strip()
		row[field] = value
	return row


def _check_image(url: str | None) -> str | None:
	"""*url* when it is a file on this site that you may see; an agent cannot upload or make up photos."""
	if not url:
		return None
	name = frappe.db.get_value("File", {"file_url": url})
	if not name or not frappe.has_permission("File", "read", name):
		frappe.throw(
			_(
				"{0} is not a photo on this site. Leave photos out: the person adds them in the Editor."
			).format(url)
		)
	return url
