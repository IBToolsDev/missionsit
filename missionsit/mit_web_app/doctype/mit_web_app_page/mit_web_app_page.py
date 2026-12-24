# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Page: a page of the mission's own on the web app, such as About Us or What We Believe.

It is served at /missions/ and its web address. A web address that the web app already uses for one of
its own sections is refused, and so is anything but letters, numbers and dashes. Menu Links and Short
Links point at pages.
"""

import re
import unicodedata
from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document

PREFIX = "/missions/"
# Web addresses the web app or the site already uses.
RESERVED = {
	"api",
	"app",
	"assets",
	"contact",
	"directory",
	"files",
	"give",
	"go",
	"login",
	"marketplace",
	"missionaries",
	"portal",
	"prayer",
	"prayer-wall",
	"trips",
	"updates",
}
# Addresses that a link on the web app may have, besides a path on this site.
SAFE_SCHEMES = {"http", "https", "mailto", "tel"}
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class MitWebAppPage(Document):
	"""A page of the mission's own on the web app."""

	def validate(self):
		self.route = clean_slug(self.route, self.meta.get_label("route"))
		if self.route in RESERVED:
			frappe.throw(
				_("{0} is already used by the web app. Choose another web address.").format(self.route)
			)
		if self.is_published and not self.published_on:
			self.published_on = frappe.utils.today()

	@property
	def path(self) -> str:
		return PREFIX + self.route


def is_safe_link(url: str) -> bool:
	"""True when *url* only takes a visitor somewhere: it runs no script in the page it is on."""
	return url.startswith("/") or urlparse(url).scheme in SAFE_SCHEMES


def check_link(doc, fieldname: str) -> None:
	"""Refuse an address in *fieldname* of *doc* that is not safe as a link."""
	if doc.get(fieldname) and not is_safe_link(doc.get(fieldname)):
		frappe.throw(
			_("Enter a web address that starts with https:// in {0}.").format(
				_(doc.meta.get_label(fieldname))
			)
		)


def suggest_slug(title: str | None) -> str:
	"""A web address for *title*, with plain letters for letters with accents. Empty when it has neither."""
	plain = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
	return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def clean_slug(value: str | None, label: str) -> str:
	"""*value* in lower case with dashes for spaces, refused unless it is letters, numbers and dashes."""
	slug = re.sub(r"\s+", "-", (value or "").strip().strip("/").lower())
	if not SLUG.match(slug):
		frappe.throw(_("Use only letters, numbers and dashes in {0}.").format(_(label)))
	return slug
