# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Christian Camps: a Bible camp, youth or family camp, or retreat center where a missionary may speak or rest.

It keeps its own address, apart from any church. Every missionary reads the list and may add to it.
A missionary changes only the entries they added; admins change any."""

from frappe.model.document import Document

from missionsit.mit_directory.resources import check_coordinates


class MitDirectoryChristianCamps(Document):
	"""Christian camp or retreat center."""

	def validate(self):
		check_coordinates(self)
