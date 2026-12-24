# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Short Link: a short address, such as /go/paul, for prayer cards, bulletins and slides.

It goes to a missionary's profile, a campaign, a gift page, a page or an outside address, and counts its
clicks (missionsit/www/go.py). A missionary's link goes only to their own profile, campaigns and gift
pages. A link that names no missionary belongs to the mission, so only admins see it.
"""

import frappe
from frappe import _
from frappe.desk.search import get_link_title
from frappe.model.document import Document

from missionsit.mit_web_app.doctype.mit_web_app_campaign.mit_web_app_campaign import get_path
from missionsit.mit_web_app.doctype.mit_web_app_missionary_profile_page.mit_web_app_missionary_profile_page import (
	get_slug,
)
from missionsit.mit_web_app.doctype.mit_web_app_page.mit_web_app_page import clean_slug

PROFILE = "Mit Web App Missionary Profile Page"
CAMPAIGN = "Mit Web App Campaign"
GIFT_PAGE = "Mit Stewardship Donation Page"
PAGE = "Mit Web App Page"
# Goes To: the field that holds where the link goes.
TARGET_FIELDS = {
	"Missionary Profile": "profile_page",
	"Campaign": "campaign",
	"Gift Page": "donation_page",
	"Page": "page",
	"Address": "url",
}
OWNED = ("profile_page", "campaign", "donation_page")


class MitWebAppShortLink(Document):
	"""A short address for printed and spoken use."""

	def before_naming(self):
		self.slug = clean_slug(self.slug, self.meta.get_label("slug"))

	def validate(self):
		# Counted by go.py, also while the form is open.
		if before := self.get_doc_before_save():
			self.clicks = before.clicks
		self.slug = clean_slug(self.slug, self.meta.get_label("slug"))
		chosen = TARGET_FIELDS.get(self.link_to)
		for fieldname in TARGET_FIELDS.values():
			if fieldname != chosen:
				self.set(fieldname, None)
		if chosen and not self.get(chosen):
			frappe.throw(_("Choose the {0} this link goes to.").format(_(self.meta.get_label(chosen))))
		if self.missionary and chosen in OWNED:
			doctype = self.meta.get_field(chosen).options
			if frappe.db.get_value(doctype, self.get(chosen), "missionary") != self.missionary:
				frappe.throw(
					_("{0} {1} belongs to another missionary.").format(
						_(self.meta.get_label(chosen)), get_link_title(doctype, self.get(chosen))
					),
					frappe.PermissionError,
				)
		self.target = self.get_target()

	def get_target(self) -> str | None:
		"""Where the short address takes a visitor."""
		if self.link_to == "Missionary Profile":
			route = frappe.db.get_value(PROFILE, self.profile_page, "route") or self.profile_page
			return "/missions/missionaries/" + get_slug(route)
		if self.link_to == "Campaign":
			return get_path(self.campaign) if self.campaign else None
		if self.link_to == "Gift Page":
			return "/donate/" + (frappe.db.get_value(GIFT_PAGE, self.donation_page, "slug") or "")
		if self.link_to == "Page":
			return frappe.get_doc(PAGE, self.page).path
		return self.url
