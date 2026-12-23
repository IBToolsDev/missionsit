# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""/letter/, /newsletter/ or /trip-update/ and a Web ID: one published letter, newsletter or trip update, as a
web page. The Web ID is random, so a letter cannot be found from its title."""

from urllib.parse import quote, unquote

import frappe

from missionsit.mit_configs.editor import renderer
from missionsit.mit_configs.editor.api import (
	get_published_letter,
)

no_cache = 1


def get_context(context):
	web_id = frappe.form_dict.get("name") or (
		frappe.request.path.rsplit("/", 1)[-1] if frappe.request else ""
	)
	letter = get_published_letter(unquote(web_id)) if web_id else None
	if not letter:
		raise frappe.DoesNotExistError(frappe._("Letter not found."))
	config = renderer.get_config(letter.doctype)
	title, intro = (
		renderer.apply_text_merge(text, renderer.get_merge_for_everyone(config), config["merge_fields"])
		for text in (letter.title, letter.get("intro") or "")
	)
	context.no_cache = 1
	context.title = title
	context.letter_html = renderer.render(letter, "web")
	context.pdf_url = (
		"/api/method/missionsit.mit_configs.editor."
		f"api.download_pdf?doctype={quote(letter.doctype)}"
		f"&web_id={quote(letter.web_id)}"
	)
	context.metatags = {
		"title": title,
		"description": intro,
		"image": letter.get("cover_image") or "",
	}
	return context
