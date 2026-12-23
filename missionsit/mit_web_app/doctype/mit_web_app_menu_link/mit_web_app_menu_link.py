# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Menu Link: a link in the web app's header or footer menu, to a page, a section of the web app or an
outside address."""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_web_app.doctype.mit_web_app_page.mit_web_app_page import PREFIX, check_link

PAGE = "Mit Web App Page"
SECTION_PATHS = {
	"Home": "/missions",
	"Missionaries": "/missions/missionaries",
	"Give": "/missions/give",
	"Prayer Wall": "/missions/prayer-wall",
	"Church Directory": "/missions/directory",
	"Marketplace": "/missions/marketplace",
	"Trips": "/missions/trips",
	"Contact Form": "/missions/contact",
	"Member Portal": "/missions/portal",
}
# Goes To: the field that holds where the link goes.
TARGET_FIELDS = {"Page": "page", "Site Section": "section", "Address": "url"}


class MitWebAppMenuLink(Document):
	"""A link in the web app's menu."""

	def validate(self):
		chosen = TARGET_FIELDS.get(self.link_to)
		for fieldname in TARGET_FIELDS.values():
			if fieldname != chosen:
				self.set(fieldname, None)
		if chosen and not self.get(chosen):
			frappe.throw(_("Choose the {0} this link goes to.").format(_(self.meta.get_label(chosen))))
		check_link(self, "url")

	@property
	def target(self) -> str | None:
		"""Where the link takes a visitor: nowhere while its page is not published."""
		if self.link_to == "Page":
			route = frappe.db.get_value(PAGE, {"name": self.page, "is_published": 1}, "route")
			return PREFIX + route if route else None
		if self.link_to == "Site Section":
			return SECTION_PATHS.get(self.section)
		return self.url
