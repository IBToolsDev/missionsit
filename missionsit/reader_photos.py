# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Photos that readers see: in letters sent by email or shown on the web, on a missionary's profile page, and
the logo and signature of every letter.

A reader is not signed in, so a private file shows them a broken picture. The photo fields of these records
upload as public (*make_attachment_public* in the doctype), and so do pictures pasted into a letter. A photo
that is private already stays so until somebody chooses to make it public: reader_photos.js warns on the
form, and make_photos_public puts a public copy in its place.

Photos in the blocks of a paper record (a report, a resume, a prayer card) are private. attach_block_photos
attaches them to the record, so whoever may read it sees them.
"""

import html
import mimetypes
import re
from urllib.parse import parse_qs, unquote, urlsplit

import frappe
from frappe import _
from frappe.core.doctype.file.utils import extract_images_from_html, find_file_by_url
from frappe.utils import cint, get_url

from missionsit.mit_configs.editor import renderer

PROFILE = "Mit Web App Missionary Profile Page"
PRIVATE = "/private/files/"
READER_OUTPUTS = {"email", "web"}
IMAGE_SOURCE = re.compile(r"""(<img\b[^>]*?\ssrc\s*=\s*)(["'])(.*?)\2""", re.IGNORECASE | re.DOTALL)


def get_reader_doctypes() -> list[str]:
	"""The doctypes whose photos are shown to people who are not signed in."""
	letters = [
		doctype
		for doctype, config in renderer.get_registry().items()
		if READER_OUTPUTS.intersection(config["outputs"])
	]
	return [*letters, PROFILE, "Mit Configs Settings"]


def store_pasted_pictures(doc, method: str | None = None) -> None:
	"""before_validate of letters: save pictures pasted into the text as public files. Frappe would save them
	as private ones right after this. A user who may not upload public files keeps Frappe's way."""
	if doc.doctype not in get_reader_doctypes() or not _can_upload_public_files():
		return
	for row in [doc, *doc.get_all_children()]:
		for df in row.meta.get("fields", {"fieldtype": "Text Editor"}):
			content = row.get(df.fieldname)
			if content and "data:" in content:
				row.set(df.fieldname, extract_images_from_html(row, content, is_private=False))


def attach_block_photos(doc, method: str | None = None) -> None:
	"""on_update of every record: attach the private photos in its editor blocks to it. Frappe does this for
	the record's own photo fields, but not for those in its tables. A photo added before the first save, or
	copied from another record, would otherwise show only to those who may open the file already."""
	tables = [df.fieldname for df in doc.meta.get_table_fields() if df.options == renderer.BLOCK]
	urls = {
		row.get(field)
		for table in tables
		for row in doc.get(table)
		for field in ("image", "image_2", "image_3")
	}
	for url in urls:
		if not (url or "").startswith(PRIVATE):
			continue
		attached = {"attached_to_doctype": doc.doctype, "attached_to_name": doc.name}
		if frappe.db.exists("File", {"file_url": url, **attached}):
			continue
		file = find_file_by_url(url)  # None when the user may not open it
		if not file:
			continue
		if not file.attached_to_name and file.owner == frappe.session.user:
			frappe.db.set_value("File", file.name, attached)
		else:
			copy = {"doctype": "File", "file_name": file.file_name, "file_url": url, "is_private": 1}
			frappe.get_doc({**copy, **attached}).insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def make_photos_public(doctype: str, name: str) -> dict[str, int]:
	"""Put a public copy in place of each private photo of the record *name*, and return how many were
	*made* public and how many are *left*. Only a photo the user may open is copied; the private file stays."""
	if doctype not in get_reader_doctypes():
		frappe.throw(_("The photos of {0} are not shown to readers.").format(_(doctype)))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	copies: dict[str, str | None] = {}

	def get_public(url: str) -> str:
		if not _is_private(url):
			return url
		if url not in copies:
			copies[url] = _copy_as_public(url, doc)
		return copies[url] or url

	def replace_source(match: re.Match) -> str:
		url = html.unescape(match[3])
		return (
			f"{match[1]}{match[2]}{html.escape(get_public(url))}{match[2]}" if _is_private(url) else match[0]
		)

	for row in [doc, *doc.get_all_children()]:
		for df in row.meta.fields:
			value = row.get(df.fieldname)
			if not value:
				continue
			if df.fieldtype == "Attach Image":
				row.set(df.fieldname, get_public(value))
			elif df.fieldtype in ("Text Editor", "Code"):
				row.set(df.fieldname, IMAGE_SOURCE.sub(replace_source, value))
	made = sum(1 for url in copies.values() if url)
	if made:
		doc.save()
	return {"made": made, "left": len(copies) - made}


def _can_upload_public_files() -> bool:
	limited = cint(frappe.get_system_settings("only_allow_system_managers_to_upload_public_files"))
	return not limited or "System Manager" in frappe.get_roles()


def _is_private(url: str) -> bool:
	"""Whether *url* is a private file of this site."""
	return url.startswith((PRIVATE, get_url(PRIVATE)))


def _is_image(url: str) -> bool:
	return (mimetypes.guess_type(url)[0] or "").startswith("image/")


def _copy_as_public(url: str, doc) -> str | None:
	"""The address of a public copy of the private image at *url*, attached to *doc*. None when the file is
	gone, is no image or is not one the user may open."""
	parts = urlsplit(url)
	file_id = parse_qs(parts.query).get("fid", [None])[0]
	file = find_file_by_url(parts.path, file_id) or find_file_by_url(unquote(parts.path), file_id)
	if not file or not file.exists_on_disk() or not _is_image(file.file_url):
		return None
	copy = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file.file_name,
			"attached_to_doctype": doc.doctype,
			"attached_to_name": doc.name,
			"content": file.get_content(encodings=[]),
			"is_private": 0,
		}
	)
	copy.insert(ignore_permissions=True)  # the user may change *doc* and may open the file
	return copy.file_url
