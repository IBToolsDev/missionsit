# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fund: a named bucket that donations and pledges target."""

import frappe
from frappe.model.document import Document

FUND = "Mit Stewardship Fund"
# The records whose fund a gift or a recurring gift takes over.
SOURCES = {
	"pledge": "Mit Stewardship Pledge",
	"recurring_donation": "Mit Stewardship Recurring Donation",
	"donation_page": "Mit Stewardship Donation Page",
}


class MitStewardshipFund(Document):
	"""A named bucket that donations and pledges target."""

	def validate(self):
		if self.is_default:
			self._clear_other_defaults()

	def _clear_other_defaults(self):
		"""Keep one default fund for each missionary, and one among the funds that all of them share."""
		filters = {
			"is_default": 1,
			"name": ["!=", self.name],
			"missionary": self.missionary or ["is", "not set"],
		}
		frappe.db.set_value(FUND, filters, "is_default", 0)


def fill_fund(doc) -> None:
	"""validate of a gift, pledge or recurring gift: a new one with no fund starts with the default one."""
	if doc.is_new() and not doc.fund:
		doc.fund = _starting_fund(frappe.get_all, doc)


@frappe.whitelist(methods=["GET"])
def get_starting_fund(
	missionary: str | None = None,
	pledge: str | None = None,
	recurring_donation: str | None = None,
	donation_page: str | None = None,
) -> str | None:
	"""For the form: the fund that a new gift, pledge or recurring gift with these links starts with."""
	links = {"pledge": pledge, "recurring_donation": recurring_donation, "donation_page": donation_page}
	return _starting_fund(frappe.get_list, {"missionary": missionary, **links})


def _starting_fund(read, links) -> str | None:
	"""The fund of the pledge, recurring gift or gift page in *links*, or else the missionary's default fund,
	or else the shared one. A source of another missionary does not count, because a gift takes no fund of
	theirs. *read* is get_list, which finds only what the user may read, or get_all."""
	own = {"missionary": links.get("missionary")} if links.get("missionary") else {}
	for fieldname, doctype in SOURCES.items():
		name = links.get(fieldname)
		fund = read(doctype, filters={"name": name, **own}, pluck="fund") if name else None
		if fund and fund[0]:
			return fund[0]
	default = {"is_default": 1, "status": "Active"}
	for missionary in filter(None, (links.get("missionary"), ["is", "not set"])):
		fund = read(FUND, filters={**default, "missionary": missionary}, pluck="name", limit=1)
		if fund:
			return fund[0]
	return None
