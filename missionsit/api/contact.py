# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What visitors write on the web app: a message to the mission or to one missionary, and a signup for a
missionary's updates.

Nobody signs in for these, so an answer never tells whether the site knows an address. A signup counts only
once its reader presses the button on the page that the email links to. Opening the link changes nothing,
because mail scanners open every link.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import strip_html

from missionsit.api.web import _clean, _portal_on, _published_profiles
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked
from missionsit.mit_web_app.doctype.mit_web_app_subscription.mit_web_app_subscription import OPEN

MESSAGE = "Mit Web App Contact Message"
SUBSCRIPTION = "Mit Web App Subscription"


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def send_message(
	sender_name=None, email=None, message=None, subject=None, phone=None, missionary=None, website_url=None
) -> dict:
	"""Keep a message to the mission, or to the *missionary* whose profile has this web address, and email it
	to whoever answers it. `website_url` is a honeypot, as on the church form. A blocked sender's message is
	kept as spam, and they get the same answer."""
	if website_url:
		return {"received": 0}
	if not _portal_on("enable_contact_form"):
		frappe.throw(_("The contact form is closed right now."))
	sender_name, email = _get_person(sender_name, email)
	text = _clean(message, 2000)
	if not text:
		frappe.throw(_("Write your message."))

	doc = frappe.get_doc(
		{
			"doctype": MESSAGE,
			"sender_name": sender_name,
			"email": email,
			"phone": _clean(phone),
			"subject": _clean(subject),
			"message": text,
			# Empty and not missing: a missing one gets the user default of a signed-in missionary.
			"missionary": _get_missionary(missionary) if missionary else "",
		}
	)
	doc.flags.from_web = True
	doc.insert(ignore_permissions=True)
	if not doc.is_spam:
		doc.email_to_reader()
	return {"received": 1}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60 * 60)
def sign_up(missionary=None, full_name=None, email=None, website_url=None) -> dict:
	"""Ask for the updates of the *missionary* whose profile has this web address. The email that follows
	confirms the signup, or tells a reader who has the updates already that there is nothing to do."""
	if website_url:
		return {"received": 0}
	if not _portal_on("enable_subscriptions"):
		frappe.throw(_("Signups for updates are closed right now."))
	full_name, email = _get_person(full_name, email)
	found = {"missionary": _get_missionary(missionary), "email": email}
	if is_blocked(email):
		return {"received": 0}

	subscription = _find_open(found)
	if not subscription:
		subscription = frappe.get_doc({"doctype": SUBSCRIPTION, **found, "full_name": full_name})
		subscription.insert(ignore_permissions=True)
	subscription.email_link()
	return {"received": 1}


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=60, seconds=60 * 60)
def get_subscription(key: str) -> dict:
	"""Whose updates the reader with this *key* asked for, at which address, and whether they get them."""
	return _describe(_find_subscription(key))


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=60 * 60)
def change_subscription(key: str, subscribe: int | str | bool) -> dict:
	"""Start the updates for the reader with this *key*, or stop them."""
	subscription = _find_subscription(key)
	wanted = "Confirmed" if frappe.utils.cint(subscribe) else "Unsubscribed"
	if subscription.status != wanted:
		subscription.confirm() if wanted == "Confirmed" else subscription.unsubscribe()
	return _describe(subscription)


def _get_person(name, email) -> tuple[str, str]:
	# Without tags, because saving takes them out, and a name of nothing else would be left empty.
	name, email = _clean(strip_html(str(name or ""))), (_clean(email) or "").lower()
	if not name:
		frappe.throw(_("Add your name."))
	if not email:
		frappe.throw(_("Add your email."))
	# One address and nothing else: only its own reader can confirm a signup.
	if "," in email or frappe.utils.validate_email_address(email) != email:
		frappe.throw(_("{0} is not an email address.").format(email))
	return name, email


def _get_missionary(slug: str) -> str:
	"""The missionary with a published profile at this web address."""
	for profile in _published_profiles():
		if profile["slug"] == slug:
			return profile["missionary"]
	frappe.throw(_("That missionary profile is not published."), frappe.DoesNotExistError)


def _find_open(reader: dict) -> Document | None:
	"""The reader's subscription that waits or runs. A missionary has one for each address at most."""
	name = frappe.db.get_value(SUBSCRIPTION, {**reader, "status": ["in", OPEN]})
	return frappe.get_doc(SUBSCRIPTION, name) if name else None


def _find_subscription(key: str) -> Document:
	"""The subscription of the reader with this *key*. A link in an older email leads to their latest one."""
	fields = ["missionary", "email"]
	reader = (
		frappe.db.get_value(SUBSCRIPTION, {"subscription_key": key}, fields, as_dict=True) if key else None
	)
	if not reader:
		frappe.throw(_("This link is not valid. Open the link in the email again."), frappe.DoesNotExistError)
	return _find_open(reader) or frappe.get_last_doc(SUBSCRIPTION, filters=reader)


def _describe(subscription: Document) -> dict:
	return {
		"missionary": subscription.missionary_name,
		"email": subscription.email,
		"status": subscription.status,
	}
