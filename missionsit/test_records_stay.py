# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A record stays with its missionary, tentmaker, trip or organization, on every doctype that names one."""

import frappe
from frappe.permissions import get_doc_permissions
from frappe.tests import IntegrationTestCase
from frappe.utils import now

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
SUBMISSION = "Mit Directory Church Submission"


def make_user(key: str, *roles: str) -> str:
	user = {
		"doctype": "User",
		"email": f"stay-{key}@example.com",
		"first_name": f"Stay {key}",
		"send_welcome_email": 0,
		"roles": [{"role": role} for role in roles],
	}
	return frappe.get_doc(user).insert(ignore_permissions=True).name


def add_row(doctype: str, owner: str = "Administrator", **values) -> str:
	"""A bare row of *doctype*, without its required fields, so that one test can cover every doctype."""
	row = {"name": frappe.generate_hash(length=10), "owner": owner, "creation": now(), "modified": now()}
	doc = frappe.get_doc({"doctype": doctype, **row, **values})
	doc.db_insert()
	return doc.name


def scoped_doctypes(link: str) -> list[str]:
	"""The app's doctypes with a permission hook and a field *link*."""
	return [
		doctype
		for doctype in frappe.get_hooks("has_permission", app_name="missionsit")
		if doctype.startswith("Mit ") and frappe.get_meta(doctype).has_field(link)
	]


class RecordsStayCase(IntegrationTestCase):
	"""Two people, "own" and "other", each with a user and the role."""

	person = MISSIONARY
	user_field = "user"
	link = "missionary"
	role = "Missionary"
	# A second role of "other" that widens what the role gives, so that the rule alone has to refuse.
	other_roles = ("Organization Admin",)

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		roles = {"own": (cls.role,), "other": (cls.role, *cls.other_roles)}
		cls.users = {who: make_user(f"{cls.link}-{who}", *roles[who]) for who in roles}
		cls.people = {who: add_row(cls.person, **{cls.user_field: user}) for who, user in cls.users.items()}

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def setUp(self):
		frappe.db.savepoint("records_stay")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="records_stay")

	def check_records_stay(self, doctypes: list[str], parents: tuple[str, ...] = ()):
		"""Nobody saves another person's record by pointing its links at their own records, and its own person
		still may save it. *parents* are the doctypes that a record can follow besides its person."""
		mine = {
			who: {
				self.person: self.people[who],
				**{parent: add_row(parent, user, **{self.link: self.people[who]}) for parent in parents},
			}
			for who, user in self.users.items()
		}
		for doctype in doctypes:
			links = [f for f in frappe.get_meta(doctype).get_link_fields() if f.options in mine["own"]]
			for victim, taker in (("own", "other"), ("other", "own")):
				values = {field.fieldname: mine[victim][field.options] for field in links}
				name = add_row(doctype, self.users[victim], **values)
				frappe.set_user(self.users[taker])
				doc = frappe.get_doc(doctype, name)
				for field in links:
					doc.set(field.fieldname, mine[taker][field.options])
				with self.assertRaises(frappe.PermissionError, msg=f"{taker} takes {doctype} of {victim}"):
					doc.save()
				frappe.set_user("Administrator")
				if self.may_write(doctype, self.users[victim]):
					stored = frappe.get_doc(doctype, name)
					self.assertTrue(stored.has_permission("write", user=self.users[victim]), doctype)

	def may_write(self, doctype: str, user: str) -> bool:
		"""Whether a role of *user* gives write on *doctype*."""
		rows = frappe.get_meta(doctype).permissions
		return any(row.write and not row.permlevel and row.role in frappe.get_roles(user) for row in rows)


class TestMissionaryRecordsStay(RecordsStayCase):
	def test_a_record_stays_with_its_missionary(self):
		doctypes = {*scoped_doctypes("missionary"), *scoped_doctypes("trip")}
		self.assertGreater(len(doctypes), 90)
		parents = (
			TRIP,
			"Mit Furlough",
			"Mit Outreach Project",
			"Mit Web App Campaign",
			"Mit Contacts Supporter",
		)
		self.check_records_stay(sorted(doctypes), parents)

	def test_a_missionary_moves_their_own_record_to_another_trip(self):
		user = self.users["own"]
		first, second = (add_row(TRIP, missionary=self.people["own"]) for _ in range(2))
		participant = frappe.get_doc(PARTICIPANT, add_row(PARTICIPANT, trip=first))
		participant.trip = second
		self.assertTrue(participant.has_permission("write", user=user))
		participant.trip = add_row(TRIP, missionary=self.people["other"])
		self.assertFalse(participant.has_permission("write", user=user))

	def test_a_record_stays_with_its_creator(self):
		"""Where a role changes only what it created itself."""
		for doctype in ("Mit Marketplace Good", "Mit Directory Hospitals"):
			doc = frappe.get_doc(doctype, add_row(doctype, self.users["other"]))
			self.assertTrue(doc.has_permission("write", user=self.users["other"]), doctype)
			doc.owner = self.users["own"]
			self.assertFalse(doc.has_permission("write", user=self.users["own"]), doctype)

	def test_a_copy_that_is_sent_is_as_closed_as_its_record(self):
		name = add_row(TRIP, missionary=self.people["other"])
		sent = {"doctype": TRIP, "name": name, "missionary": self.people["own"]}
		self.assertFalse(frappe.get_doc(sent).has_permission("read", user=self.users["own"]))
		sent["__islocal"] = 1
		self.assertFalse(frappe.get_doc(sent).has_permission("write", user=self.users["own"]))
		self.assertTrue(frappe.get_doc(TRIP, name).has_permission("read", user=self.users["other"]))

	def test_a_form_still_offers_what_its_user_may_do(self):
		"""After a save the form asks about the copy that it sent, also when its role may only create."""
		user = self.users["own"]
		trip = {"doctype": TRIP, "name": add_row(TRIP, user), "missionary": self.people["own"]}
		self.assertTrue(get_doc_permissions(frappe.get_doc(trip), user=user).get("write"))
		submission = {"doctype": SUBMISSION, "name": add_row(SUBMISSION)}
		self.assertTrue(get_doc_permissions(frappe.get_doc(submission), user=user).get("create"))

	def test_a_table_row_stays_on_its_record(self):
		stops = [
			frappe.get_doc(
				{
					"doctype": TRIP,
					"trip_name": f"Stay {whose}",
					"missionary": self.people[whose],
					"itinerary": [{"place": f"Stay Stop {whose}"}],
				}
			)
			.insert()
			.itinerary[0]
			for whose in ("own", "other")
		]
		frappe.set_user(self.users["own"])
		for method, values in (
			("save", {}),
			("discard", {}),
			("rename", {"name": "Stay Stop", "force": True}),
		):
			row = frappe.get_doc(stops[1].doctype, stops[1].name)
			row.parent = stops[0].parent
			with self.assertRaises(frappe.PermissionError, msg=method):
				getattr(row, method)(**values)

		own_trip = frappe.get_doc(TRIP, stops[0].parent)
		own_trip.append("itinerary", {"name": stops[1].name, "place": "Stay Stop", "__islocal": 0})
		self.assertRaises(frappe.PermissionError, own_trip.save)
		own_trip.reload()
		own_trip.append("itinerary", {"place": "Stay Stop"})
		own_trip.save()
		self.assertEqual(len(own_trip.itinerary), 2)


class TestTentmakerRecordsStay(RecordsStayCase):
	person = TENTMAKER
	link = "tentmaker"
	role = "Tentmaker"

	def test_a_record_stays_with_its_tentmaker(self):
		self.check_records_stay(
			scoped_doctypes("tentmaker"), ("Mit Tentmaker Job", "Mit Tentmaker Work Permit")
		)


class TestOrganizationRecordsStay(RecordsStayCase):
	person = "Mit Directory Organizations"
	user_field = "admin_user"
	link = "organization"
	role = "Organization Admin"
	other_roles = ()

	def test_a_record_stays_with_its_organization(self):
		self.check_records_stay([TENTMAKER, "Mit Directory Missionary Team"])
