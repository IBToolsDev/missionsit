# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Correspondence Editor: the one letter editor that every letter-writing doctype shares.

This single holds the organization's default look, each missionary's own style, and the doctypes that have the
editor beyond the built-in ones (see renderer.BUILTIN). The editor itself is a desk island,
public/js/letter_editor.island.js, mounted on the form of every registered doctype by public/js/letter_editor.js.
"""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_field
from frappe.model.document import Document
from frappe.utils.pdf import get_pdf

from missionsit.mit_correspondence.doctype.mit_correspondence_editor import renderer

LETTER = "Mit Correspondence Prayer Letter"


class MitCorrespondenceEditor(Document):
	"""The organization's default letter look, missionary styles, and the doctypes with the editor."""

	def validate(self):
		seen = set()
		for row in self.doctypes:
			if row.document_type in seen:
				frappe.throw(_("Row {0}: {1} is listed twice.").format(row.idx, row.document_type))
			seen.add(row.document_type)
			if frappe.get_meta(row.document_type).istable or frappe.get_meta(row.document_type).issingle:
				frappe.throw(
					_("Row {0}: a letter needs a normal doctype, not a table or a single.").format(row.idx)
				)
			bad = [t for t in renderer._lines(row.block_types) if t not in renderer.BLOCK_TYPES]
			if bad:
				frappe.throw(
					_("Row {0}: unknown block types {1}. Use: {2}").format(
						row.idx, ", ".join(bad), ", ".join(renderer.BLOCK_TYPES)
					)
				)
			if not (row.output_email or row.output_pdf or row.output_web):
				frappe.throw(_("Row {0}: choose at least one output.").format(row.idx))
		missionaries = [row.missionary for row in self.styles]
		if len(missionaries) != len(set(missionaries)):
			frappe.throw(_("Each missionary can have only one style."))

	def on_update(self):
		for row in self.doctypes:
			if row.enabled:
				ensure_blocks_field(row.document_type, row.blocks_field or "blocks", row.legacy_field)


def ensure_blocks_field(doctype: str, fieldname: str, insert_after: str | None = None) -> None:
	"""Give *doctype* a Table field of editor blocks when it has none, as a Custom Field. A doctype of this
	app should carry the field in its own JSON instead; this is for doctypes added from the desk."""
	meta = frappe.get_meta(doctype)
	field = meta.get_field(fieldname)
	if field:
		if field.fieldtype != "Table" or field.options != renderer.BLOCK:
			frappe.throw(
				_("{0} already has a field {1} that is not a table of {2}.").format(
					doctype, fieldname, renderer.BLOCK
				)
			)
		return
	create_custom_field(
		doctype,
		{
			"fieldname": fieldname,
			"fieldtype": "Table",
			"label": _("Letter"),
			"options": renderer.BLOCK,
			"insert_after": insert_after if insert_after and meta.get_field(insert_after) else None,
		},
	)


# --- Desk ------------------------------------------------------------------------------------------------


def extend_bootinfo(bootinfo):
	"""Tell the desk which doctypes have the editor, so letter_editor.js can mount it on their forms."""
	if frappe.session.user == "Guest":
		return
	bootinfo.mit_letter_editor = {
		doctype: {
			"blocks_field": config["blocks_field"],
			"legacy_field": config.get("legacy_field"),
			"outputs": config["outputs"],
			"block_types": config["block_types"],
			"merge_fields": config["merge_fields"],
		}
		for doctype, config in renderer.get_registry().items()
	}


def _check(doctype: str, doc, ptype: str) -> None:
	renderer.get_config(doctype)  # throws for a doctype without the editor
	if not frappe.has_permission(doctype, ptype, doc=doc):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def preview(doctype: str, doc: str | dict, mode: str = "email") -> str:
	"""The letter as the editor has it now, unsaved, in one output. Writes nothing."""
	data = frappe.parse_json(doc) or {}
	name = data.get("name")
	if name and not data.get("__islocal") and frappe.db.exists(doctype, name):
		_check(doctype, frappe.get_doc(doctype, name), "write")
	else:
		_check(doctype, None, "create")
	data["doctype"] = doctype
	letter = frappe.get_doc(data)
	letter.name = name if name and not data.get("__islocal") else None
	return renderer.render(letter, mode if mode in renderer.MODES else "email")


@frappe.whitelist(allow_guest=True)
def download_pdf(doctype: str, name: str):
	"""The saved letter as a PDF. Anyone may download a letter that is published on the web."""
	config = renderer.get_config(doctype)
	if "pdf" not in config["outputs"]:
		frappe.throw(_("{0} letters have no PDF.").format(doctype))
	letter = frappe.get_doc(doctype, name)
	if not (renderer.is_published(letter) and _profile_published(letter.missionary)):
		_check(doctype, letter, "read")
	frappe.local.response.filename = (
		f"{frappe.scrub(letter.get(config['title_field'] or 'name') or name)}.pdf"
	)
	frappe.local.response.filecontent = get_pdf(
		renderer.render(letter, "pdf"),
		{
			"page-size": "Letter",
			"margin-top": "12mm",
			"margin-bottom": "12mm",
			"margin-left": "12mm",
			"margin-right": "12mm",
		},
	)
	frappe.local.response.type = "pdf"


# --- Web -------------------------------------------------------------------------------------------------


def _profile_published(missionary: str | None) -> bool:
	"""Letters go on the web only for a missionary whose public profile is published."""
	if not missionary:
		return False
	from missionsit.api.web import _published_profiles

	return any(profile["missionary"] == missionary for profile in _published_profiles())


def get_published_letter(name: str):
	"""A Prayer Letter that anyone may read, or None."""
	if not frappe.db.exists(LETTER, name):
		return None
	letter = frappe.get_doc(LETTER, name)
	if not (renderer.is_published(letter) and _profile_published(letter.missionary)):
		return None
	return letter


@frappe.whitelist(allow_guest=True)
def get_published_letters(missionary: str) -> list[dict]:
	"""The published prayer letters of one missionary, newest first, for the public site."""
	if not _profile_published(missionary):
		return []
	return frappe.get_all(
		LETTER,
		filters={"missionary": missionary, "publish_on_web": 1},
		fields=["name", "title", "letter_date", "intro", "cover_image"],
		order_by="letter_date desc",
		ignore_permissions=True,
	)
