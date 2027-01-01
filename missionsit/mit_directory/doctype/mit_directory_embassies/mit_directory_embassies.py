# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Embassies: an embassy or consulate, with the country it represents and the help it gives travelers.

It is a place of its own, not at a church. Every missionary reads the list and may add to it.
A missionary changes only the entries they added; admins change any."""

from frappe.model.document import Document

from missionsit.mit_directory.resources import check_coordinates


class MitDirectoryEmbassies(Document):
	"""Embassy or consulate."""

	def validate(self):
		check_coordinates(self)
