# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Pictures that readers see: the cover, the photos and the logo of a letter, page or profile, and those in a
text that visitors read.

Frappe keeps an uploaded picture private, so a reader without a login gets a broken one. Once a record is
published or sent, each private picture it shows gets a public copy, and the record shows the copy. The
private file stays as it was, and so does every other file of the record.
"""

import re
from html import unescape
from mimetypes import guess_type
from urllib.parse import unquote

import frappe
from frappe.core.doctype.file.file import has_permission

PICTURE_FIELDS = ("Attach Image", "Text Editor", "Code")
LOOK = "Mit Configs Settings"
CAMPAIGN = "Mit Web App Campaign"
GIFT_PAGE = "Mit Stewardship Donation Page"
TRIP = "Mit Trips"
IN_TEXT = re.compile(r"""(?<=["'])/private/files/[^"']+""")


def is_shown(doc) -> bool:
	"""True when readers see *doc*: it is published, sent or approved, its logo and blocks are in letters, or it
	is a gift page, a trip or a campaign that the web app shows."""
	return bool(
		doc.doctype == LOOK
		or (doc.doctype == CAMPAIGN and doc.status != "Draft")
		or (doc.doctype == GIFT_PAGE and doc.is_active)
		or (doc.doctype == TRIP and doc.status in ("Planning", "Open", "Full"))
		or doc.get("publish_on_web")
		or doc.get("is_published")
		or doc.get("status") in ("Sent", "Approved")
	)


def publish_shown_pictures(doc, method: str | None = None) -> None:
	"""on_update: publish the pictures of *doc* when readers see it."""
	if is_shown(doc):
		publish_pictures(doc)


def publish_pictures(doc, only: str | None = None) -> None:
	"""Give the private pictures that *doc* shows a public copy, and show the copies. *only* is the one field
	that readers see, when they do not see all of *doc*."""
	for row in (doc, *doc.get_all_children()):
		for field in row.meta.get("fields", {"fieldtype": ["in", PICTURE_FIELDS]}):
			shown = row.get(field.fieldname) or ""
			if "/private/files/" not in shown or (only and field.fieldname != only):
				continue
			if field.fieldtype == "Attach Image":
				public = _get_public_copy(shown, doc, field.fieldname if row is doc else None)
			else:
				public = IN_TEXT.sub(lambda match: _get_public_copy(match.group(0), doc), shown)
			if public != shown:
				row.db_set(field.fieldname, public, update_modified=False)


def _get_public_copy(url: str, doc, fieldname: str | None = None) -> str:
	"""The address of a public copy of the private picture at *url*, or *url* itself when it stays private:
	it is no picture, or the person who saved *doc* may not open it."""
	path = unquote(unescape(url)).split("?")[0]
	if not (guess_type(path)[0] or "").startswith("image/"):
		return url
	for name in frappe.get_all("File", filters={"file_url": path, "is_private": 1}, pluck="name"):
		file = frappe.get_doc("File", name)
		if has_permission(file, "read", user=doc.modified_by):
			break
	else:
		return url
	try:
		copy = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": file.file_name,
				"content": file.get_content(encodings=[]),
				"is_private": 0,
				"attached_to_doctype": doc.doctype,
				"attached_to_name": doc.name,
				"attached_to_field": fieldname,
			}
		).insert(ignore_permissions=True)
	except (OSError, frappe.ValidationError):
		# The file is gone, or the site lets only a System Manager make files public, which Frappe has told
		# the user. The letter is still saved.
		return url
	return copy.file_url
