# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_prayer_wall.people import check_same_missionary


class MitPrayerRequest(Document):
	def validate(self):
		# People pray while the form is open (mit_prayer_log.py), so the form may hold an older count.
		if before := self.get_doc_before_save():
			self.prayed_count = before.prayed_count
		check_same_missionary(
			self, "Mit Prayer Team", "prayer_team", _("Choose a prayer team of the same missionary.")
		)
		self.date_the_answer()

	def date_the_answer(self) -> None:
		"""The homes and the Prayer Wall list an answered request by the day it was answered."""
		if self.status == "Answered" and not self.date_answered:
			self.date_answered = frappe.utils.today()
		elif self.status == "Active":
			self.date_answered = None
