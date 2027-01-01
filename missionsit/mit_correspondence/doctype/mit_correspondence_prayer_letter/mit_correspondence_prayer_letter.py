# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Letter: a newsletter or update letter sent to supporters."""

import frappe
from frappe.model.document import Document

from missionsit.shared_names import check_name_once


class MitCorrespondencePrayerLetter(Document):
	"""A newsletter or update letter sent to supporters."""

	def validate(self):
		check_name_once(self)
		if self.publish_on_web and not self.web_id:
			self.web_id = new_web_id()


def new_web_id() -> str:
	"""A letter's own public ID: random and unique (see renderer.new_web_id)."""
	from missionsit.mit_configs.editor import renderer

	return renderer.new_web_id()
