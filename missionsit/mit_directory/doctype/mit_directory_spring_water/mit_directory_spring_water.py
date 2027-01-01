# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Spring Water: a spring, artesian well or public tap where a traveler can fill up with drinking water.

It is a place of its own, not at a church. Every missionary reads the list and may add to it.
A missionary changes only the entries they added; admins change any. The church map pins it
when it is picked under Resources (see missionsit/mit_directory/resources.py)."""

from frappe.model.document import Document

from missionsit.mit_directory.resources import check_coordinates


class MitDirectorySpringWater(Document):
	"""Place to fill up with drinking water."""

	def validate(self):
		check_coordinates(self)
