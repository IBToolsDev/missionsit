# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Donation Page: a public fundraising page for a missionary or fund."""

import re

import frappe
from frappe.model.document import Document
from frappe.model.naming import append_number_if_name_exists

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class MitStewardshipDonationPage(Document):
	"""A public fundraising page for a missionary or fund."""

	def validate(self):
		self._ensure_slug()
		if not SLUG_PATTERN.match(self.slug):
			frappe.throw(
				frappe._("Slug {0} must contain only lowercase letters, numbers and hyphens.").format(self.slug)
			)
		if frappe.db.exists(self.doctype, {"slug": self.slug, "name": ["!=", self.name]}):
			frappe.throw(
				frappe._("Another gift page already uses the slug {0}. Choose another one.").format(self.slug)
			)
		if self.minimum_amount and self.minimum_amount < 0:
			frappe.throw(frappe._("Minimum amount cannot be negative."))

	def _ensure_slug(self):
		"""Derive a slug from the title when not set. Two pages may share a title, so the slug gets a number
		when another page has it."""
		if self.slug:
			self.slug = self.slug.strip().lower()
			return
		base = re.sub(r"[^a-z0-9]+", "-", (self.title or "").lower()).strip("-")
		self.slug = append_number_if_name_exists(
			self.doctype, base or frappe.generate_hash(length=8), "slug", filters={"name": ["!=", self.name]}
		)
