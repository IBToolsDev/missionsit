# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fund: a named bucket that donations and pledges target."""

import frappe
from frappe import _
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
		if self.missionary and not self.is_new() and self.has_value_changed("missionary"):
			self._tell_who_else_uses_it()

	def _clear_other_defaults(self):
		"""Keep one default fund for each missionary, and one among the funds that all of them share."""
		filters = {
			"is_default": 1,
			"name": ["!=", self.name],
			"missionary": self.missionary or ["is", "not set"],
		}
		frappe.db.set_value(FUND, filters, "is_default", 0)

	def _tell_who_else_uses_it(self):
		"""A fund that now belongs to one missionary is closed to the gifts of the others."""
		others = {"fund": self.name, "missionary": ["!=", self.missionary]}
		gifts = frappe.db.count(
			SOURCES["recurring_donation"], {**others, "status": ["in", ["Active", "Paused"]]}
		)
		pages = frappe.db.count(SOURCES["donation_page"], {**others, "is_active": 1})
		if gifts or pages:
			frappe.msgprint(
				_(
					"Other missionaries still use this fund, in {0} recurring gifts and {1} gift pages. New payments"
					" of those gifts go to a default fund. Choose another fund on the gift pages, because they take"
					" no gifts until then."
				).format(gifts, pages),
				indicator="orange",
			)


def get_open_fund(name: str | None, missionary: str) -> str | None:
	"""The fund *name* while *missionary* may use it: a shared one, or their own. None when it was deleted or
	went to another missionary, so that a gift starts with the default fund and is not refused."""
	fund = name and frappe.db.get_value(FUND, name, ["name", "missionary"], as_dict=True)
	return fund.name if fund and fund.missionary in (None, "", missionary) else None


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
	or else the shared one. A source or a fund of another missionary does not count, because a gift takes no
	fund of theirs. *read* is get_list, which finds only what the user may read, or get_all."""
	own = {"missionary": links.get("missionary")} if links.get("missionary") else {}
	for fieldname, doctype in SOURCES.items():
		name = links.get(fieldname)
		fund = read(doctype, filters={"name": name, **own}, pluck="fund") if name else None
		if fund and fund[0] and (not own or get_open_fund(fund[0], own["missionary"])):
			return fund[0]
	default = {"is_default": 1, "status": "Active"}
	for missionary in filter(None, (links.get("missionary"), ["is", "not set"])):
		fund = read(FUND, filters={**default, "missionary": missionary}, pluck="name", limit=1)
		if fund:
			return fund[0]
	return None
