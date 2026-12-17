# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Card: a card that supporters keep, with a photo, name and tagline on the front and prayer points on the
back. Its back is written in the Editor; it prints several to a letter sheet with crop marks (see paper.py)."""

from frappe.model.document import Document


class MitCorrespondencePrayerCard(Document):
	"""A prayer card that supporters keep."""
