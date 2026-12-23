# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class MitPrayerRequest(Document):
	def validate(self):
		# People pray while the form is open (mit_prayer_log.py), so the form may hold an older count.
		if before := self.get_doc_before_save():
			self.prayed_count = before.prayed_count
