# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Paper sizes for the editor: a letter page, a half-page bulletin insert, and prayer cards.

A page smaller than a letter sheet is printed several to a letter sheet, with crop marks to cut on. Each face
is laid out at DESIGN_PPI pixels an inch, the same size the editor draws it, then shrunk to print size, so
what the writer sees in Edit is what comes out of the printer. A prayer card prints its fronts on one sheet
and its backs on the next, for double-sided printing.
"""

import base64
import io

import frappe

SHEET_TEMPLATE = "mit_configs/editor/templates/sheet.html"
FRONT_TEMPLATE = "mit_configs/editor/templates/card_front.html"
FACE_TEMPLATE = "mit_configs/editor/templates/face.html"
DESIGN_PPI = 110  # 17px body text prints at about 11pt
CSS_PPI = 96
# width and height in inches, and how many go across and down a letter sheet
PAGES = {
	"letter": {"width": 8.5, "height": 11, "across": 1, "down": 1, "landscape": False},
	"half-letter": {"width": 5.5, "height": 8.5, "across": 2, "down": 1, "landscape": True},
	"postcard": {"width": 6, "height": 4, "across": 1, "down": 2, "landscape": False},
	"wallet": {"width": 3.5, "height": 2, "across": 2, "down": 5, "landscape": False},
	"bookmark": {"width": 2, "height": 6, "across": 5, "down": 1, "landscape": True},
}
LETTER_PDF_OPTIONS = {
	"page-size": "Letter",
	"margin-top": "12mm",
	"margin-bottom": "12mm",
	"margin-left": "12mm",
	"margin-right": "12mm",
}
MARK_LENGTH = 0.2  # inches of crop mark, outside the cards
MARK_GAP = 0.06


def get_page(doc, config: dict) -> str:
	"""The page size *doc* prints on: the doctype's own, or the one its page field picks."""
	if config.get("page_field"):
		key = (doc.get(config["page_field"]) or "").strip().lower()
		if key in PAGES:
			return key
	return config.get("page") or "letter"


def has_back(doc, config: dict) -> bool:
	"""Whether *doc* prints a back as well as a front: only cards have sides."""
	return bool(config.get("sides_field")) and doc.get(config["sides_field"]) != "Front only"


def is_sheet(doc, config: dict) -> bool:
	"""Whether *doc* prints several to a sheet rather than as a letter."""
	return get_page(doc, config) != "letter"


def get_face_size(page: str) -> tuple[int, int]:
	"""The size in pixels a face of *page* is laid out at, here and in the editor."""
	size = PAGES[page]
	return round(size["width"] * DESIGN_PPI), round(size["height"] * DESIGN_PPI)


def get_layout(page: str) -> dict:
	"""Where the copies of *page* sit on a letter sheet, and the crop marks between them, in inches."""
	size = PAGES[page]
	width, height = size["width"], size["height"]
	sheet_width, sheet_height = (11, 8.5) if size["landscape"] else (8.5, 11)
	left = (sheet_width - size["across"] * width) / 2
	top = (sheet_height - size["down"] * height) / 2
	right, bottom = sheet_width - left, sheet_height - top
	cells = [
		{"x": left + column * width, "y": top + row * height}
		for row in range(size["down"])
		for column in range(size["across"])
	]
	marks = []
	for column in range(size["across"] + 1):
		x = left + column * width
		marks.append({"x": x, "y": top - MARK_GAP - MARK_LENGTH, "w": 0.01, "h": MARK_LENGTH})
		marks.append({"x": x, "y": bottom + MARK_GAP, "w": 0.01, "h": MARK_LENGTH})
	for row in range(size["down"] + 1):
		y = top + row * height
		marks.append({"x": left - MARK_GAP - MARK_LENGTH, "y": y, "w": MARK_LENGTH, "h": 0.01})
		marks.append({"x": right + MARK_GAP, "y": y, "w": MARK_LENGTH, "h": 0.01})
	return {
		"sheet_width": sheet_width,
		"sheet_height": sheet_height,
		"width": width,
		"height": height,
		"cells": cells,
		"marks": marks,
		"landscape": size["landscape"],
	}


def get_pdf_options(doc, config: dict) -> dict:
	"""The PDF engine's page options: a letter with margins, or a whole sheet with none."""
	if not is_sheet(doc, config):
		return dict(LETTER_PDF_OPTIONS)
	landscape = PAGES[get_page(doc, config)]["landscape"]
	return {
		"page-size": "Letter",
		"orientation": "Landscape" if landscape else "Portrait",
		"margin-top": "0mm",
		"margin-bottom": "0mm",
		"margin-left": "0mm",
		"margin-right": "0mm",
	}


def render_sheet(doc, context: dict, faces: list[str]) -> str:
	"""*faces* (front, then back) each repeated across its own letter sheet, with crop marks."""
	page = get_page(doc, context["config"])
	face_width, face_height = get_face_size(page)
	return frappe.render_template(
		SHEET_TEMPLATE,
		{
			**context,
			"layout": get_layout(page),
			"faces": faces,
			"face_width": face_width,
			"face_height": face_height,
			"scale": CSS_PPI / DESIGN_PPI,
		},
	)


def get_qr_svg(text: str, scale: int, quiet_zone: int) -> str:
	"""A QR code of *text* that is drawn whole at any size. With medium error correction its squares stay
	large enough to scan on a small card."""
	from pyqrcode import create as qrcreate

	stream = io.BytesIO()
	code = qrcreate(text, error="M")
	code.svg(stream, scale=scale, quiet_zone=quiet_zone, xmldecl=False)
	size = code.get_png_size(scale, quiet_zone)
	return stream.getvalue().decode().replace("<svg ", f'<svg viewBox="0 0 {size} {size}" ', 1)


def qr_data_uri(text: str) -> str:
	"""A QR code of *text* as an SVG data URI, to print where paper cannot be clicked."""
	svg = get_qr_svg(text, scale=4, quiet_zone=1)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
