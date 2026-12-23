# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reaches which record, checked on every doctype that names a missionary, a tentmaker or a trip:
role x doctype x (own, same organization, other organization, nobody) x (list, read, write)."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
ORGANIZATION = "Mit Directory Organizations"
TRIP = "Mit Trips"
FUND = "Mit Stewardship Fund"
# These have rules of their own, tested in their own modules: a contact's row follows its kind, and every
# member reads what is shared on the Marketplace.
OWN_RULES = {
	"Mit Contacts All",
	"Mit Marketplace Need",
	"Mit Marketplace Review",
	"Mit Marketplace Classified",
}
# Whose records each user reaches: their own, those of a colleague in the same organization, those of
# somebody in another organization, and those that name nobody (None).
REACH = {
	"missionary": {"own"},
	"organization admin": {"own", "colleague", None},
	"admin without organization": {None},
	"admin who is a missionary": {"other", None},
	"system manager": {"own", "colleague", "other", None},
}


def make_user(key: str, *roles: str) -> str:
	return (
		frappe.get_doc(
			{
				"doctype": "User",
				"email": f"matrix-{key}@example.com",
				"first_name": f"Matrix {key}",
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def add_row(doctype: str, owner: str = "Administrator", **values) -> str:
	"""A bare row of *doctype*, without its required fields, so that one test can cover every doctype."""
	row = {"name": frappe.generate_hash(length=10), "owner": owner, "creation": now(), "modified": now()}
	doc = frappe.get_doc({"doctype": doctype, **row, **values})
	doc.db_insert()
	return doc.name


def scoped_doctypes(link: str) -> list[str]:
	"""The app's doctypes with a permission hook and a field *link*."""
	hooked = frappe.get_hooks("has_permission", app_name="missionsit")
	return [
		doctype
		for doctype in hooked
		if doctype.startswith("Mit ")
		and doctype not in OWN_RULES
		and frappe.get_meta(doctype).has_field(link)
	]


class ScopeMatrixCase(IntegrationTestCase):
	"""Two organizations: one with a missionary and a colleague, the other with one more missionary."""

	person = MISSIONARY
	role = "Missionary"

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.users = {
			"missionary": make_user("own", cls.role),
			"organization admin": make_user("admin", "Organization Admin"),
			"admin without organization": make_user("lone-admin", "Organization Admin"),
			"admin who is a missionary": make_user("other", cls.role, "Organization Admin"),
			"system manager": make_user("system", "System Manager"),
		}
		first = add_row(ORGANIZATION, admin_user=cls.users["organization admin"])
		second = add_row(ORGANIZATION)
		cls.people = {
			"own": add_row(cls.person, organization=first, user=cls.users["missionary"]),
			"colleague": add_row(cls.person, organization=first),
			"other": add_row(cls.person, organization=second, user=cls.users["admin who is a missionary"]),
			None: None,
		}

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def add_rows(self, doctype: str, link: str, targets: dict) -> dict:
		"""One row for each of *targets*, made by the missionary it belongs to, if they have a user."""
		owners = {"own": self.users["missionary"], "other": self.users["admin who is a missionary"]}
		return {
			add_row(doctype, owners.get(whose, "Administrator"), **{link: target}): whose
			for whose, target in targets.items()
		}

	def check(self, doctype: str, rows: dict):
		"""The form and the list of *doctype* give each user the *rows* of REACH that their roles allow."""
		docs = {name: frappe.get_doc(doctype, name) for name in rows}
		for who, user in self.users.items():
			for ptype in ("read", "write"):
				rights = [
					row
					for row in docs[next(iter(docs))].meta.permissions
					if row.role in frappe.get_roles(user) and row.get(ptype) and not row.permlevel
				]
				reach = REACH[who] | ({None} if doctype == FUND and ptype == "read" else set())
				expected = {
					name
					for name, whose in rows.items()
					if whose in reach and any(not row.if_owner or docs[name].owner == user for row in rights)
				}
				found = {name for name, doc in docs.items() if doc.has_permission(ptype, user=user)}
				self.assertEqual(found, expected, f"{who} may {ptype} {doctype}")
			if frappe.has_permission(doctype, "read", user=user):
				self.assertEqual(self.get_listed(doctype, rows, user), self.get_readable(docs, user), doctype)

	def get_readable(self, docs: dict, user: str) -> set[str]:
		return {name for name, doc in docs.items() if doc.has_permission("read", user=user)}

	def get_listed(self, doctype: str, rows: dict, user: str) -> set[str]:
		frappe.set_user(user)
		listed = frappe.get_list(doctype, filters={"name": ["in", list(rows)]}, pluck="name")
		frappe.set_user("Administrator")
		return set(listed)


class TestMissionaryMatrix(ScopeMatrixCase):
	def test_every_record_that_names_a_missionary(self):
		doctypes = scoped_doctypes("missionary")
		self.assertGreater(len(doctypes), 100)
		for doctype in doctypes:
			if doctype != TENTMAKER:
				self.check(doctype, self.add_rows(doctype, "missionary", self.people))

	def test_every_doctype_that_names_a_missionary_has_a_rule(self):
		hooked = frappe.get_hooks("has_permission", app_name="missionsit")
		named = frappe.get_all(
			"DocField",
			filters={
				"options": ["in", [MISSIONARY, TENTMAKER]],
				"fieldtype": "Link",
				"parenttype": "DocType",
				"parent": ["like", "Mit %"],
			},
			pluck="parent",
		)
		without = {
			doctype
			for doctype in named
			if doctype not in hooked
			and not (frappe.get_meta(doctype).istable or frappe.get_meta(doctype).issingle)
		}
		self.assertEqual(without, set())

	def test_every_record_of_a_trip(self):
		trips = {whose: add_row(TRIP, missionary=missionary) for whose, missionary in self.people.items()}
		for doctype in scoped_doctypes("trip"):
			if not frappe.get_meta(doctype).has_field("missionary"):
				self.check(doctype, self.add_rows(doctype, "trip", trips))

	def test_the_missionaries_themselves(self):
		self.check(MISSIONARY, {name: whose for whose, name in self.people.items() if name})

	def test_a_new_organization_counts_at_once(self):
		admin = self.users["organization admin"]
		other = frappe.get_doc(MISSIONARY, self.people["other"])
		self.assertFalse(other.has_permission("read", user=admin))
		first = frappe.db.get_value(MISSIONARY, self.people["own"], "organization")
		second = other.organization
		self.addCleanup(frappe.db.set_value, MISSIONARY, other.name, "organization", second)
		frappe.db.set_value(MISSIONARY, other.name, "organization", first)
		self.assertTrue(other.has_permission("read", user=admin))


class TestTentmakerMatrix(ScopeMatrixCase):
	person = TENTMAKER
	role = "Tentmaker"

	def test_every_record_that_names_a_tentmaker(self):
		doctypes = scoped_doctypes("tentmaker")
		self.assertGreater(len(doctypes), 10)
		for doctype in doctypes:
			self.check(doctype, self.add_rows(doctype, "tentmaker", self.people))

	def test_the_tentmakers_themselves(self):
		self.check(TENTMAKER, {name: whose for whose, name in self.people.items() if name})


# The base class holds no tests of its own.
del ScopeMatrixCase
