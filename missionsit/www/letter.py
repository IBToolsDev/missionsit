# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""/letter/<web id> and /newsletter/<web id>: one published prayer letter or newsletter, as a web page. The Web
ID is random, so a letter cannot be found from its title."""

from urllib.parse import quote, unquote

import frappe

from missionsit.mit_correspondence.doctype.mit_correspondence_editor import renderer
from missionsit.mit_correspondence.doctype.mit_correspondence_editor.mit_correspondence_editor import (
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
	context.no_cache = 1
	context.title = letter.title
	context.letter_html = renderer.render(letter, "web")
	context.pdf_url = (
		"/api/method/missionsit.mit_correspondence.doctype.mit_correspondence_editor."
		f"mit_correspondence_editor.download_pdf?doctype={quote(letter.doctype)}"
		f"&web_id={quote(letter.web_id)}"
	)
	context.metatags = {
		"title": letter.title,
		"description": letter.get("intro") or "",
		"image": letter.get("cover_image") or "",
	}
	return context
