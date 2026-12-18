# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Configs Editor: the one letter editor that every letter-writing doctype shares.

This single holds the organization's default look, each missionary's own style, and the doctypes that have the
editor beyond the built-in ones (see renderer.BUILTIN). The editor itself is a Vue bundle,
public/js/letter_editor.bundle.js, mounted on the form of every registered doctype by public/js/letter_editor.js.
"""

import io

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_field
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import get_url
from frappe.utils.pdf import get_pdf
from frappe.utils.print_utils import resolve_pdf_generator

from missionsit.mit_configs.doctype.mit_configs_editor import paper, renderer

PDF_OPTIONS = paper.LETTER_PDF_OPTIONS


class MitConfigsEditor(Document):
	"""The organization's default letter look, missionary styles, the blocks the editor offers, and the
	doctypes with the editor."""

	def add_standard_blocks(self) -> None:
		"""Give each standard block type its row on the Blocks tab, active, so the tab always shows them all."""
		listed = {row.block_type for row in self.palette if row.is_standard}
		for block_type in renderer.BLOCK_TYPES:
			if block_type not in listed:
				self.append(
					"palette",
					{"label": block_type, "block_type": block_type, "is_standard": 1, "is_active": 1},
				)

	def validate_blocks(self) -> None:
		self.add_standard_blocks()
		for row in self.palette:
			if row.is_group and not row.group_key:
				row.group_key = frappe.generate_hash(length=10)
		groups = {row.group_key for row in self.palette if row.is_group}
		standard, labels = set(), set()
		for row in self.palette:
			if row.is_group:
				self.validate_group(row, labels)
				continue
			if row.in_group not in groups:
				row.in_group = None
			if row.block_type not in renderer.BLOCK_TYPES:
				frappe.throw(_("Block {0}: choose a block type.").format(row.label or row.idx))
			if row.in_group:
				row.is_standard = 0  # a group holds copies, so the standard block stays offered alone
				row.label = (row.label or "").strip() or row.block_type
				continue
			if row.is_standard:
				if row.block_type in standard:
					frappe.throw(_("The standard block {0} is listed twice.").format(row.block_type))
				standard.add(row.block_type)
				row.label = row.block_type
				for field in renderer.BLOCK_FIELDS[1:]:
					row.set(field, None)
				continue
			row.label = self.unique_label(row, labels)

	def validate_group(self, row, labels: set) -> None:
		"""A group is a name and its blocks: no type, content or group of its own."""
		row.label = self.unique_label(row, labels)
		row.update({"block_type": None, "is_standard": 0, "in_group": None})
		for field in renderer.BLOCK_FIELDS[1:]:
			row.set(field, None)

	@staticmethod
	def unique_label(row, labels: set) -> str:
		"""*row*'s name, trimmed; blocks and groups the editor lists each need their own."""
		label = (row.label or "").strip()
		if not label:
			frappe.throw(_("Block {0}: give the block a name.").format(row.idx))
		if label.casefold() in labels:
			frappe.throw(_("Two blocks are called {0}. Give each block its own name.").format(label))
		labels.add(label.casefold())
		return label

	def validate(self):
		self.validate_blocks()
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
			if not (
				row.output_email or row.output_pdf or row.output_print or row.output_web or row.output_sms
			):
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
			"title_field": config.get("title_field"),
			"date_field": config.get("date_field"),
			"cover_field": config.get("cover_field"),
			"issue_field": config.get("issue_field"),
			"page": config.get("page"),
			"page_field": config.get("page_field"),
			"sides_field": config.get("sides_field"),
			"parts": config.get("parts"),
			"pages": {key: paper.get_face_size(key) for key in paper.PAGES},
			"outputs": config["outputs"],
			"block_types": config["block_types"],
			"merge_fields": config["merge_fields"],
			"editor_fields": config.get("editor_fields") or [],
		}
		for doctype, config in renderer.get_registry().items()
	}


def _check(doctype: str, doc, ptype: str) -> None:
	renderer.get_config(doctype)  # throws for a doctype without the editor
	if not frappe.has_permission(doctype, ptype, doc=doc):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _check_missionary(missionary: str | None) -> None:
	"""Throw unless the user may read *missionary*, whose style (signature, give link) the page shows."""
	if missionary and not frappe.has_permission(renderer.MISSIONARY, "read", doc=missionary):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def get_palette(doctype: str) -> list[dict]:
	"""The blocks the editor offers on letters of *doctype*, in order. Reads only."""
	_check(doctype, None, "read")
	return renderer.get_palette(renderer.get_config(doctype)["block_types"])


@frappe.whitelist(methods=["GET"])
def get_look(doctype: str, missionary: str | None = None) -> dict:
	"""The look a letter of *doctype* by *missionary* is drawn with, so the editor can draw the page.
	Reads only."""
	_check(doctype, None, "read")
	_check_missionary(missionary)
	style = renderer.get_style(missionary or None)
	return {
		"display_name": style.display_name,
		"logo": style.logo,
		"primary": style.primary_color,
		"accent": style.accent_color,
		"give_url": style.give_url,
		"give_label": style.give_label,
		"signature": style.signature,
		"footer": style.footer,
	}


@frappe.whitelist(methods=["GET"])
def get_share(doctype: str, name: str) -> dict:
	"""Where a letter lives on the web, whether readers can open it there, and a QR code of the link.

	*published* is the letter's own Publish on Web; *live* also needs the missionary's public profile, since
	letters show on the web only beside a published profile. Reads only."""
	letter = frappe.get_doc(doctype, name)
	_check(doctype, letter, "read")
	if "web" not in renderer.get_config(doctype)["outputs"] or not letter.meta.has_field("publish_on_web"):
		frappe.throw(_("{0} letters are not published on the web.").format(_(doctype)))
	published = renderer.is_published(letter)
	if not published:
		return {"url": None, "published": False, "live": False, "qr_svg": None}
	url = get_url(renderer.web_path(letter))
	return {
		"url": url,
		"published": True,
		"live": _profile_published(letter.get("missionary")),
		"qr_svg": _qr_svg(url),
	}


def _qr_svg(text: str) -> str:
	from pyqrcode import create as qrcreate

	stream = io.BytesIO()
	qrcreate(text).svg(stream, scale=8, quiet_zone=2, xmldecl=False)
	return stream.getvalue().decode()


@frappe.whitelist(methods=["POST"])
def preview(doctype: str, doc: str | dict, mode: str = "email") -> str:
	"""The letter as the editor has it now, unsaved, in one output. Reads only."""
	data = frappe.parse_json(doc) or {}
	name = data.get("name")
	if name and not data.get("__islocal") and frappe.db.exists(doctype, name):
		_check(doctype, frappe.get_doc(doctype, name), "write")
	else:
		_check(doctype, None, "create")
	_check_missionary(data.get("missionary"))
	data["doctype"] = doctype
	letter = frappe.get_doc(data)
	letter.name = name if name and not data.get("__islocal") else None
	return renderer.render(letter, mode if mode in renderer.MODES else "email")


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=30, seconds=60 * 60)
def download_pdf(doctype: str, name: str | None = None, web_id: str | None = None) -> None:
	"""The saved letter as a PDF. By *name* for those who may read it; by *web_id* for anyone, when the letter
	is published on the web. The rate limit keeps scripts from tying up the PDF engine. Reads only."""
	config = renderer.get_config(doctype)
	if "pdf" not in config["outputs"]:
		frappe.throw(_("{0} letters have no PDF.").format(doctype))
	if web_id:
		letter = get_published_letter(web_id, doctype)
		if not letter:
			raise frappe.DoesNotExistError(_("Letter not found."))
	else:
		letter = frappe.get_doc(doctype, name)
		_check(doctype, letter, "read")
	frappe.local.response.filename = (
		f"{frappe.scrub(letter.get(config['title_field'] or 'name') or letter.name)}.pdf"
	)
	frappe.local.response.filecontent = make_pdf(
		renderer.render(letter, "pdf"), paper.get_pdf_options(letter, config)
	)
	frappe.local.response.type = "pdf"


def make_pdf(html: str, options: dict) -> bytes:
	"""*html* as a PDF, by the engine Print Settings names (Chrome on most v16 sites), the way Frappe's own
	print view makes one: each pdf_generator hook gets its turn, and wkhtmltopdf only when none answers."""
	generator = resolve_pdf_generator()
	if generator != "wkhtmltopdf":
		for hook in frappe.get_hooks("pdf_generator"):
			# nosemgrep: frappe-semgrep-rules.rules.security.frappe-codeinjection-eval
			pdf = frappe.call(
				hook,
				print_format=None,
				html=html,
				options=dict(options),
				output=None,
				pdf_generator=generator,
			)
			if pdf:
				return pdf
	return get_pdf(html, dict(options))


# --- Web -------------------------------------------------------------------------------------------------


def _profile_published(missionary: str | None) -> bool:
	"""Letters go on the web only for a missionary whose public profile is published."""
	if not missionary:
		return False
	from missionsit.api.web import _published_profiles

	return any(profile["missionary"] == missionary for profile in _published_profiles())


def get_published_letter(web_id: str, doctype: str | None = None):
	"""The letter with this Web ID (a Prayer Letter or Newsletter, or only *doctype*), if anyone may read it,
	or None."""
	if not web_id:
		return None
	for each in [doctype] if doctype else renderer.get_web_doctypes():
		name = frappe.db.get_value(each, {"web_id": web_id}, "name")
		if name:
			letter = frappe.get_doc(each, name)
			if renderer.is_published(letter) and _profile_published(letter.missionary):
				return letter
			return None
	return None
