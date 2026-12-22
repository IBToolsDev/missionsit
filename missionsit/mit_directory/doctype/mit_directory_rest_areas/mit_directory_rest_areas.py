# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Rest Areas: a highway rest area, welcome center or service plaza where a traveler can stop.

It is a place of its own, not at a church. Every missionary reads the list and may add to it.
A missionary changes only the entries they added; admins change any."""

from frappe.model.document import Document

from missionsit.mit_directory.resources import check_coordinates


class MitDirectoryRestAreas(Document):
	"""Highway rest stop."""

	def validate(self):
		check_coordinates(self)
