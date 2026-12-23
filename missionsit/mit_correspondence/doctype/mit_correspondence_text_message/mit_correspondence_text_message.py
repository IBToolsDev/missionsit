# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Text Message: a short text or WhatsApp message to the people on one of the missionary's mailing lists.

It counts the characters, the texts each person gets, and the people on the list who have a mobile number and
are not marked Do Not Contact. Missionsit does not send texts itself yet: the missionary sends the message from
their phone and marks it Sent. The message belongs to its missionary (missionsit.missionary_scope).
"""

import math
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from missionsit.mit_prayer_wall.people import check_same_missionary

LIST = "Mit Correspondence Mailing List"
MEMBER = "Mit Correspondence Mailing List Member"
SUPPORTER = "Mit Contacts Supporter"
# The characters of one text, and of each part of a longer message, which keeps a few to join the parts. Any
# character outside the plain phone alphabet (GSM 7-bit, the same as in the letter editor) makes both smaller.
PLAIN_ROOM = (160, 153)
OTHER_ROOM = (70, 67)
PLAIN = re.compile(
	r"[\n\r A-Za-z0-9@£$¥èéùìòÇØøÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ!\"#¤%&'()*+,\-./:;<=>?¡ÄÖÑÜ§¿äöñüà^{}\\\[~\]|€]*"
)
# These characters of the plain alphabet take the room of two.
DOUBLE = re.compile(r"[\^{}\\\[~\]|€]")
LONGEST = 1600


class MitCorrespondenceTextMessage(Document):
	"""One text message to a mailing list."""

	def validate(self):
		check_same_missionary(self, LIST, "mailing_list", _("Choose a mailing list of the same missionary."))
		self.character_count = len(self.message or "")
		if self.character_count > LONGEST:
			frappe.throw(_("A text message can have at most {0} characters.").format(LONGEST))
		self.text_count = get_text_count(self.message or "")
		self.recipient_count = len(get_mobile_numbers(self.mailing_list))
		if self.status == "Sent":
			self.sent_on = self.sent_on or now_datetime()
		else:
			self.sent_on = None


def get_text_count(message: str) -> int:
	"""How many texts *message* goes as."""
	if PLAIN.fullmatch(message):
		one, part = PLAIN_ROOM
		length = len(message) + len(DOUBLE.findall(message))
	else:
		one, part = OTHER_ROOM
		length = len(message.encode("utf-16-le")) // 2  # a phone counts most emoji as two characters
	if length <= one:
		return 1 if length else 0
	return math.ceil(length / part)


def get_mobile_numbers(mailing_list: str | None) -> list[str]:
	"""The mobile numbers of *mailing_list*'s members, leaving out those marked Do Not Contact."""
	if not mailing_list:
		return []
	supporters = frappe.get_all(
		MEMBER, filters={"parent": mailing_list, "parenttype": LIST}, pluck="supporter"
	)
	return frappe.get_all(
		SUPPORTER,
		filters={
			"name": ["in", supporters or [""]],
			"status": ["!=", "Do Not Contact"],
			"mobile_no": ["is", "set"],
		},
		pluck="mobile_no",
	)
