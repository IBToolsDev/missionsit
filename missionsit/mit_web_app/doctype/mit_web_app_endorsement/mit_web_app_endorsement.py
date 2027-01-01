# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Endorsement: a pastor's or supporter's word about a missionary. It shows on the missionary's profile
once it is Approved, and Hidden takes it off again."""

from frappe.model.document import Document


class MitWebAppEndorsement(Document):
	"""A word about a missionary from someone who knows their work."""
