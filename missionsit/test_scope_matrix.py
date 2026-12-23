# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Who reaches which record, checked on every doctype that names a missionary, a tentmaker or a trip:
role x doctype x (own, same organization, other organization, nobody) x (list, read, write)."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now

from missionsit import missionary_scope
from missionsit.patches import records_follow_missionary

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
ORGANIZATION = "Mit Directory Organizations"
TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
FUND = "Mit Stewardship Fund"
HEALTH = "Mit Missionary Health Profile"
# These have rules of their own, tested in their own modules: a contact's row follows its kind, and every
# member reads what is shared on the Marketplace.
OWN_RULES = {
	"Mit Contacts All",
	"Mit Marketplace Need",
	"Mit Marketplace Review",
	"Mit Marketplace Classified",
}
# The money and the trips of a missionary, which their Organization Admin reads and does not change.
READ_BY_ORGANIZATION_ADMIN = (
	"Mit Stewardship Checkout",
	"Mit Stewardship Donation",
	"Mit Stewardship Donation Page",
	"Mit Stewardship Fund",
	"Mit Stewardship Pledge",
	"Mit Stewardship Recurring Donation",
	"Mit Web App Campaign",
	TRIP,
	"Mit Trips Activity",
	"Mit Trips Application",
	"Mit Trips Feedback",
	"Mit Trips Flight",
	"Mit Trips Incident",
	"Mit Trips Local Contact",
	"Mit Trips Meeting",
	"Mit Trips Packing List",
	PARTICIPANT,
	"Mit Trips Report",
	"Mit Trips Update",
)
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
	link = "missionary"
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

	def setUp(self):
		frappe.db.savepoint("scope_matrix")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="scope_matrix")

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
				if doctype == HEALTH and who == "admin who is a missionary":
					# The Organization Admin role reads no health profiles, so it adds none to their own.
					reach = {"other"}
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

	def check_records_stay(self, doctypes: list[str], parents: tuple[str, ...] = ()):
		"""Nobody saves another person's record by pointing its links at their own records, and its own person
		still may save it. *parents* are the doctypes that a record can follow besides its person."""
		users = {"own": self.users["missionary"], "other": self.users["admin who is a missionary"]}
		mine = {
			who: {
				self.person: self.people[who],
				**{parent: add_row(parent, user, **{self.link: self.people[who]}) for parent in parents},
			}
			for who, user in users.items()
		}
		for doctype in doctypes:
			links = [f for f in frappe.get_meta(doctype).get_link_fields() if f.options in mine["own"]]
			for victim, taker in (("own", "other"), ("other", "own")):
				values = {field.fieldname: mine[victim][field.options] for field in links}
				name = add_row(doctype, users[victim], **values)
				frappe.set_user(users[taker])
				doc = frappe.get_doc(doctype, name)
				for field in links:
					doc.set(field.fieldname, mine[taker][field.options])
				with self.assertRaises(frappe.PermissionError, msg=f"{taker} takes {doctype} of {victim}"):
					doc.save()
				frappe.set_user("Administrator")
				if self.may_write(doctype, users[victim]):
					stored = frappe.get_doc(doctype, name)
					self.assertTrue(stored.has_permission("write", user=users[victim]), doctype)

	def may_write(self, doctype: str, user: str) -> bool:
		"""Whether a role of *user* gives write on *doctype*."""
		rows = frappe.get_meta(doctype).permissions
		return any(row.write and not row.permlevel and row.role in frappe.get_roles(user) for row in rows)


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

	def test_an_organization_admin_reads_trips_and_gifts_and_changes_none(self):
		admin = self.users["organization admin"]
		trip = add_row(TRIP, missionary=self.people["own"])
		for doctype in READ_BY_ORGANIZATION_ADMIN:
			links = {"missionary": self.people["own"], "trip": trip}
			meta = frappe.get_meta(doctype)
			name = add_row(doctype, **{field: links[field] for field in links if meta.has_field(field)})
			doc = frappe.get_doc(doctype, name)
			may = [
				ptype
				for ptype in ("read", "write", "create", "delete")
				if doc.has_permission(ptype, user=admin)
			]
			self.assertEqual(may, ["read"], doctype)

	def test_a_record_stays_with_its_missionary(self):
		doctypes = {*scoped_doctypes("missionary"), *scoped_doctypes("trip")}
		parents = (
			TRIP,
			"Mit Furlough",
			"Mit Outreach Project",
			"Mit Web App Campaign",
			"Mit Contacts Supporter",
		)
		self.check_records_stay(sorted(doctypes), parents)

	def test_the_records_of_a_record_go_with_it_to_another_missionary(self):
		copies = missionary_scope.get_fetched_missionaries()
		self.assertGreater(len(copies), 20)
		for doctype, link, source in copies:
			with self.subTest(doctype=doctype):
				name = add_row(source, missionary=self.people["own"])
				moved = add_row(doctype, missionary=self.people["own"], **{link: name})
				stays = add_row(doctype, missionary=self.people["own"])
				doc = frappe.get_doc(source, name)
				doc.flags.update({"ignore_validate": True, "ignore_mandatory": True})
				doc.missionary = self.people["other"]
				doc.save()
				for row, missionary in ((moved, "other"), (stays, "own")):
					self.assertEqual(frappe.db.get_value(doctype, row, "missionary"), self.people[missionary])

				# A site from before this rule holds copies that stayed behind; its upgrade moves them.
				frappe.db.set_value(doctype, moved, "missionary", self.people["own"])
				records_follow_missionary.execute()
				self.assertEqual(frappe.db.get_value(doctype, moved, "missionary"), self.people["other"])

	def test_every_link_names_only_what_the_user_may_read(self):
		"""Every link field, on a record or in its tables, to a doctype whose records belong to somebody."""
		scoped = {*scoped_doctypes("missionary"), *scoped_doctypes("trip")}
		targets = {d for d in scoped if frappe.has_permission(d, "read", user=self.users["missionary"])}
		own = {doctype: add_row(doctype, self.users["missionary"]) for doctype in targets}
		other = {doctype: add_row(doctype) for doctype in targets}
		for rows, whose in ((own, "own"), (other, "other")):
			for doctype in targets:
				link = "missionary" if frappe.get_meta(doctype).has_field("missionary") else "trip"
				value = self.people[whose] if link == "missionary" else rows[TRIP]
				frappe.db.set_value(doctype, rows[doctype], link, value, update_modified=False)

		frappe.set_user(self.users["missionary"])
		tried = 0
		for doctype, table, field in self.get_link_fields(targets):
			for rows, is_refused in ((own, False), (other, True)):
				values = {field.fieldname: rows[field.options]}
				doc = frappe.get_doc({"doctype": doctype, **({table: [values]} if table else values)})
				if is_refused:
					with self.assertRaises(
						frappe.PermissionError, msg=f"{doctype} {table} {field.fieldname}"
					):
						missionary_scope.check_links_in_reach(doc)
				else:
					missionary_scope.check_links_in_reach(doc)
			tried += 1
		self.assertGreater(tried, 100)

	def get_link_fields(self, targets: set[str]):
		"""(doctype, table field or None, link field) for each link to *targets* in the app's records."""
		for doctype in frappe.get_all("DocType", {"name": ["like", "Mit %"], "istable": 0, "issingle": 0}):
			meta = frappe.get_meta(doctype.name)
			for field in meta.get_link_fields():
				if field.options in targets:
					yield doctype.name, None, field
			for table in meta.get_table_fields():
				for field in frappe.get_meta(table.options).get_link_fields():
					if field.options in targets:
						yield doctype.name, table.fieldname, field

	def test_a_missionary_moves_their_own_record_to_another_trip(self):
		user = self.users["missionary"]
		first, second = (add_row(TRIP, missionary=self.people["own"]) for _ in range(2))
		participant = frappe.get_doc(PARTICIPANT, add_row(PARTICIPANT, trip=first))
		participant.trip = second
		self.assertTrue(participant.has_permission("write", user=user))
		participant.trip = add_row(TRIP, missionary=self.people["other"])
		self.assertFalse(participant.has_permission("write", user=user))

	def test_a_table_row_stays_on_its_record(self):
		stops = [
			frappe.get_doc(
				{
					"doctype": TRIP,
					"trip_name": f"Matrix {whose}",
					"missionary": self.people[whose],
					"itinerary": [{"place": f"Matrix Stop {whose}"}],
				}
			)
			.insert()
			.itinerary[0]
			for whose in ("own", "other")
		]
		row = frappe.get_doc(stops[1].doctype, stops[1].name)
		row.parent = stops[0].parent
		frappe.set_user(self.users["missionary"])
		self.assertRaises(frappe.PermissionError, row.save)

		own_trip = frappe.get_doc(TRIP, stops[0].parent)
		own_trip.append("itinerary", {"name": stops[1].name, "place": "Matrix Stop", "__islocal": 0})
		self.assertRaises(frappe.PermissionError, own_trip.save)
		own_trip.reload()
		own_trip.append("itinerary", {"place": "Matrix Stop"})
		own_trip.save()
		self.assertEqual(len(own_trip.itinerary), 2)

	def test_the_missionaries_themselves(self):
		self.check(MISSIONARY, {name: whose for whose, name in self.people.items() if name})

	def test_a_new_organization_counts_at_once(self):
		admin = self.users["organization admin"]
		other = frappe.get_doc(MISSIONARY, self.people["other"])
		self.assertFalse(other.has_permission("read", user=admin))
		first = frappe.db.get_value(MISSIONARY, self.people["own"], "organization")
		frappe.db.set_value(MISSIONARY, other.name, "organization", first)
		self.assertTrue(other.has_permission("read", user=admin))


class TestTentmakerMatrix(ScopeMatrixCase):
	person = TENTMAKER
	link = "tentmaker"
	role = "Tentmaker"

	def test_every_record_that_names_a_tentmaker(self):
		doctypes = scoped_doctypes("tentmaker")
		self.assertGreater(len(doctypes), 10)
		for doctype in doctypes:
			self.check(doctype, self.add_rows(doctype, "tentmaker", self.people))

	def test_a_record_stays_with_its_tentmaker(self):
		self.check_records_stay(
			scoped_doctypes("tentmaker"), ("Mit Tentmaker Job", "Mit Tentmaker Work Permit")
		)

	def test_the_tentmakers_themselves(self):
		self.check(TENTMAKER, {name: whose for whose, name in self.people.items() if name})


# The base class holds no tests of its own.
del ScopeMatrixCase
