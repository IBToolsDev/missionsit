# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Presentation: what a missionary shows or hands out at a church, such as slides, a video or a display.

Its talk or handout is written in the letter editor (Configs Editor), in blocks, and prints or saves as a
PDF. A slideshow or a video can also keep its file. Materials can name the presentation they go with.
"""

from frappe.model.document import Document


class MitDeputationPresentation(Document):
	"""What a missionary shows or hands out at a church."""
