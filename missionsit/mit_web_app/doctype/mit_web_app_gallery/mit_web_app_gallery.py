# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Gallery: an album of photos from the field, for a missionary's profile, a campaign or a trip.

The cover is the first photo unless one is chosen. A gallery with no photos is not published. Its
campaign and trip must be the same missionary's.
"""

import frappe
from frappe import _

from missionsit.mit_outreach.outreach_record import OutreachRecord


class MitWebAppGallery(OutreachRecord):
	"""An album of photos from the field."""

	linked = ("campaign", "trip")

	def validate(self):
		super().validate()
		self.photo_count = len(self.photos)
		if not self.cover_image and self.photos:
			self.cover_image = self.photos[0].image
		if self.is_published and not self.photos:
			frappe.throw(_("Add at least one photo before publishing the gallery."))
