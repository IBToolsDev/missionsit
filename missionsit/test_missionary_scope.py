# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.missionary_scope: a Missionary reads only their own records, and church data
stays shared."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.www.printview import get_html_and_style

from missionsit.ai import flow_switch

# The people a missionary knows, one record each, named by `contact_name` and owned through `missionary`.
CONTACT_DOCTYPES = (
	"Mit Contacts Business",
	"Mit Contacts Family",
	"Mit Contacts Friends",
	"Mit Contacts Associates",
	"Mit Contacts Partners",
	"Mit Contacts Tentmakers",
	"Mit Contacts Outreach",
	"Mit Contacts Missionaries",
	"Mit Contacts Home Team",
	"Mit Contacts Reference",
	"Mit Contacts Household Staff",
	"Mit Contacts Guest",
)

# The Missionary module's own lists, with the fields each needs, owned through `missionary`.
MISSIONARY_DOCTYPES = {
	"Mit Missionary Document": {"document_type": "Passport"},
	"Mit Missionary Field Report": {"title": "Scope Report"},
	"Mit Missionary Deployment": {"field_country": "Greece"},
	"Mit Missionary Household": {"member_name": "Scope Member", "relationship": "Spouse"},
	"Mit Missionary Language": {"language_name": "Greek"},
	"Mit Missionary Training": {"training_name": "Scope Training"},
	"Mit Missionary Emergency Plan": {"title": "Scope Plan"},
	"Mit Missionary Residence": {"city": "Corinth"},
	"Mit Missionary Vehicle": {"vehicle_name": "Scope Cart"},
	"Mit Missionary Equipment": {"item_name": "Scope Projector"},
	"Mit Missionary Ministry Goal": {"goal_name": "Scope Goal", "measure": "Baptisms", "target": 10},
	"Mit Missionary Vaccination": {"vaccine": "Typhoid", "given_on": "2026-01-15"},
	"Mit Missionary Household Bill": {
		"bill_name": "Scope Rent",
		"bill_type": "Rent",
		"next_due_date": "2026-03-01",
	},
	"Mit Contacts Gift in Kind": {"gift": "Scope Gift"},
	"Mit Contacts Household": {"household_name": "Scope Household"},
	"Mit Prayer Request": {"request_title": "Scope Request"},
	"Mit Prayer Update": {"update_title": "Scope Update"},
	"Mit Prayer Praise Report": {"praise_title": "Scope Praise", "story": "Scope story."},
	"Mit Prayer Commitment": {"person_name": "Scope Person", "frequency": "Daily"},
	"Mit Prayer Calendar": {"month": "2026-03-01"},
	"Mit Correspondence Mailing List": {"list_name": "Scope List"},
	"Mit Correspondence Postal Mailing": {"mailing_title": "Scope Mailing"},
	"Mit Correspondence Log": {"subject": "Scope Log"},
}


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str, str]:
	user = f"scope-{key}@example.com"
	# A Frappe without Flow has no Flow User.
	roles = [role for role in ("Missionary", "Flow User") if frappe.db.exists("Role", role)]
	make(
		{
			"doctype": "User",
			"email": user,
			"first_name": f"Scope {key}",
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	)
	organization = make(
		{"doctype": "Mit Directory Organizations", "organization_name": f"Scope Agency {key}"}
	).name
	missionary = make(
		{
			"doctype": "Mit Directory Missionaries",
			"missionary_name": f"Scope Test {key}",
			"user": user,
			"organization": organization,
		}
	).name
	return user, missionary, organization


class TestMissionaryScope(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a, org_a = make_missionary("a")
		cls.user_b, cls.b, org_b = make_missionary("b")
		organizations = {"a": org_a, "b": org_b}
		cls.records = {"a": {}, "b": {}}
		for key, missionary in (("a", cls.a), ("b", cls.b)):
			trip = make({"doctype": "Mit Trips", "trip_name": f"Scope Trip {key}", "missionary": missionary})
			cls.records[key] = {
				"Mit Directory Missionaries": missionary,
				"Mit Directory Organizations": organizations[key],
				"Mit Trips": trip.name,
				"Mit Trips Application": make(
					{
						"doctype": "Mit Trips Application",
						"trip": trip.name,
						"applicant_name": f"Applicant {key}",
						"email": f"applicant-{key}@example.com",
					}
				).name,
				"Mit Trips Participant": make(
					{"doctype": "Mit Trips Participant", "trip": trip.name, "full_name": f"Participant {key}"}
				).name,
				"Mit Stewardship Fund": make(
					{
						"doctype": "Mit Stewardship Fund",
						"fund_name": f"Scope Fund {key}",
						"missionary": missionary,
					}
				).name,
				**{
					doctype: make(
						{
							"doctype": doctype,
							"contact_name": f"Scope {doctype} {key}",
							"missionary": missionary,
						}
					).name
					for doctype in CONTACT_DOCTYPES
				},
				**{
					doctype: make({"doctype": doctype, **fields, "missionary": missionary}).name
					for doctype, fields in MISSIONARY_DOCTYPES.items()
				},
			}
			cls.records[key]["Mit Contacts All"] = frappe.db.get_value(
				"Mit Contacts All",
				{
					"contact_doctype": "Mit Contacts Family",
					"contact": cls.records[key]["Mit Contacts Family"],
				},
			)
		cls.shared_fund = make({"doctype": "Mit Stewardship Fund", "fund_name": "Scope Shared Fund"}).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_lists_show_only_own_records(self):
		frappe.set_user(self.user_a)
		for doctype, own in self.records["a"].items():
			names = set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
			self.assertIn(own, names, doctype)
			self.assertNotIn(self.records["b"][doctype], names, doctype)

	def test_cannot_open_another_missionarys_record(self):
		for doctype, other in self.records["b"].items():
			doc = frappe.get_doc(doctype, other)
			self.assertFalse(frappe.has_permission(doctype, "read", doc=doc, user=self.user_a), doctype)
			own = frappe.get_doc(doctype, self.records["a"][doctype])
			self.assertTrue(frappe.has_permission(doctype, "read", doc=own, user=self.user_a), doctype)

	def test_shared_fund_is_read_only(self):
		frappe.set_user(self.user_a)
		self.assertIn(
			self.shared_fund, frappe.get_list("Mit Stewardship Fund", pluck="name", limit_page_length=0)
		)
		fund = frappe.get_doc("Mit Stewardship Fund", self.shared_fund)
		self.assertTrue(frappe.has_permission("Mit Stewardship Fund", "read", doc=fund, user=self.user_a))
		self.assertFalse(frappe.has_permission("Mit Stewardship Fund", "write", doc=fund, user=self.user_a))

	def test_admin_sees_everything(self):
		for doctype in self.records["a"]:
			names = set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
			self.assertTrue({self.records["a"][doctype], self.records["b"][doctype]} <= names, doctype)

	def test_agent_memory_stays_per_user_on_missionary_agents(self):
		if not frappe.db.exists("DocType", "Flow Agent Memory"):
			self.skipTest("This Frappe has no Flow.")
		memory = frappe.get_doc(
			{"doctype": "Flow Agent Memory", "scope": "Agent", "source": "Agent", "agent": "x"}
		)
		flow_switch.keep_memory_per_user(memory)
		self.assertEqual((memory.scope, memory.user), ("User", "Administrator"))

		manual = frappe.get_doc(
			{"doctype": "Flow Agent Memory", "scope": "Agent", "source": "Manual", "agent": "x"}
		)
		flow_switch.keep_memory_per_user(manual)
		self.assertEqual(manual.scope, "Agent")

	def test_campaign_goes_only_to_own_supporters(self):
		for key, missionary in (("a", self.a), ("b", self.b)):
			make(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": f"Scope Reader {key}",
					"missionary": missionary,
					"email": f"scope-reader-{key}@example.com",
					"consent_email": 1,
				}
			)
		frappe.set_user(self.user_a)
		campaign = frappe.get_doc(
			{"doctype": "Mit Correspondence Email Campaign", "title": "Scope Campaign"}
		).insert()
		recipients = campaign._collect_recipients()
		self.assertIn("scope-reader-a@example.com", recipients)
		self.assertNotIn("scope-reader-b@example.com", recipients)

	def test_only_an_administrator_sets_the_organization(self):
		own, other = (self.records[key]["Mit Directory Organizations"] for key in ("a", "b"))
		frappe.set_user(self.user_a)
		record = frappe.get_doc("Mit Directory Missionaries", self.a)
		record.organization = other
		record.home_country = "Greece"
		record.save()
		self.assertEqual(
			frappe.db.get_value("Mit Directory Missionaries", self.a, ["organization", "home_country"]),
			(own, "Greece"),
		)
		self.assertFalse(frappe.has_permission("Mit Directory Organizations", "create"))
		self.assertFalse(frappe.has_permission("Mit Directory Organizations", "read", other))

	def test_organization_admin_changes_only_the_organization_they_administer(self):
		own, other = (self.records[key]["Mit Directory Organizations"] for key in ("a", "b"))
		admin = make(
			{
				"doctype": "User",
				"email": "scope-organization-admin@example.com",
				"first_name": "Scope Admin",
				"send_welcome_email": 0,
				"roles": [{"role": "Organization Admin"}],
			}
		).name
		frappe.db.set_value("Mit Directory Organizations", own, "admin_user", admin)
		for user in (admin, self.user_a):
			with self.subTest(user=user):
				frappe.set_user(user)
				organization = frappe.get_doc("Mit Directory Organizations", own)
				organization.update({"phone": f"+1 555 {user}", "admin_user": self.user_b})
				organization.save()
				self.assertEqual(
					frappe.db.get_value("Mit Directory Organizations", own, ["phone", "admin_user"]),
					(f"+1 555 {user}", admin),
				)
		frappe.set_user(admin)
		self.assertTrue(frappe.has_permission("Mit Directory Organizations", "read", other))
		self.assertFalse(frappe.has_permission("Mit Directory Organizations", "write", other))

	def test_task_cannot_name_another_missionarys_contact(self):
		frappe.set_user(self.user_a)
		task = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": "Scope Task",
				"missionary": self.a,
				"contact_doctype": "Mit Contacts Family",
				"contact": self.records["b"]["Mit Contacts Family"],
			}
		)
		with self.assertRaises(frappe.PermissionError):
			task.insert()

		task.contact = self.records["a"]["Mit Contacts Family"]
		task.insert()
		self.assertEqual(task.missionary, self.a)

	def test_supporters_of_the_same_name_get_their_own_ids(self):
		names = [
			make(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": "Scope Same Name",
					"missionary": missionary,
				}
			).name
			for missionary in (self.a, self.b)
		]
		self.assertEqual(len(set(names)), 2)
		self.assertTrue(all(name.startswith("SUP-") for name in names), names)
		self.assertTrue(self.a.startswith("MSN-"), self.a)

	def test_referred_by_names_only_own_supporters(self):
		frappe.set_user(self.user_a)
		own, referrer = (
			frappe.get_doc(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": f"Scope Referral {who}",
					"missionary": self.a,
				}
			).insert()
			for who in ("Supporter", "Referrer")
		)
		frappe.set_user("Administrator")
		other = make(
			{"doctype": "Mit Contacts Supporter", "full_name": "Scope Referral Other", "missionary": self.b}
		)
		frappe.set_user(self.user_a)

		def refer(referred_by: str):
			supporter = frappe.get_doc("Mit Contacts Supporter", own.name)
			supporter.referred_by = referred_by
			return supporter.save()

		with self.assertRaises(frappe.PermissionError):
			refer(other.name)
		with self.assertRaises(frappe.ValidationError):
			refer(own.name)
		refer(referrer.name)
		self.assertEqual(
			frappe.get_list("Mit Contacts Supporter", filters={"referred_by": referrer.name}, pluck="name"),
			[own.name],
		)

	def test_missionary_keeps_one_record_of_their_own(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{
					"doctype": "Mit Directory Missionaries",
					"missionary_name": "Scope Second",
					"user": self.user_a,
				}
			).insert()

		own = frappe.get_doc("Mit Directory Missionaries", self.a)
		own.is_verified = 1
		own.save()
		self.assertFalse(frappe.db.get_value("Mit Directory Missionaries", self.a, "is_verified"))

		own = frappe.get_doc("Mit Directory Missionaries", self.a)
		own.user = self.user_b
		with self.assertRaises(frappe.PermissionError):
			own.save()

	def test_missionary_creates_records_under_own_name(self):
		frappe.set_user(self.user_a)
		for doctype, field in (
			("Mit Trips", "trip_name"),
			("Mit Web App Campaign", "campaign_name"),
			("Mit Correspondence Email Campaign", "title"),
			("Mit Stewardship Fund", "fund_name"),
			*((doctype, "contact_name") for doctype in CONTACT_DOCTYPES),
		):
			doc = frappe.get_doc({"doctype": doctype, field: f"Scope New {doctype}"}).insert()
			self.assertEqual(doc.missionary, self.a, doctype)
		for doctype, fields in MISSIONARY_DOCTYPES.items():
			doc = frappe.get_doc({"doctype": doctype, **fields}).insert()
			self.assertEqual(doc.missionary, self.a, doctype)

	def test_new_contact_from_all_is_under_own_name(self):
		frappe.set_user(self.user_a)
		for doctype in ("Mit Contacts Friends", "Mit Contacts Supporter"):
			row = frappe.get_doc(
				{
					"doctype": "Mit Contacts All",
					"contact_doctype": doctype,
					"contact_name": f"Scope All {doctype}",
				}
			).insert()
			self.assertEqual(row.missionary, self.a, doctype)
			self.assertEqual(frappe.db.get_value(doctype, row.contact, "missionary"), self.a, doctype)

		other = frappe.get_doc(
			{
				"doctype": "Mit Contacts All",
				"contact_doctype": "Mit Contacts Friends",
				"contact_name": "Scope All Other",
				"missionary": self.b,
			}
		)
		with self.assertRaises(frappe.PermissionError):
			other.insert()
		self.assertFalse(frappe.db.exists("Mit Contacts Friends", {"contact_name": "Scope All Other"}))

	def test_cannot_create_under_another_missionarys_name(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{"doctype": "Mit Trips", "trip_name": "Scope Other", "missionary": self.b}
			).insert()

	def test_ministry_goal_counts_field_reports(self):
		frappe.set_user(self.user_a)
		goal = frappe.get_doc(
			{
				"doctype": "Mit Missionary Ministry Goal",
				"goal_name": "Scope Baptisms",
				"measure": "Baptisms",
				"target": 20,
				"year": 2031,
			}
		).insert()
		report = frappe.get_doc(
			{
				"doctype": "Mit Missionary Field Report",
				"title": "Scope 2031",
				"report_date": "2031-03-31",
				"baptisms": 4,
			}
		).insert()
		self.assertEqual(frappe.db.get_value(goal.doctype, goal.name, "achieved"), 4)

		report.report_date = "2032-01-31"
		report.save()
		self.assertEqual(frappe.db.get_value(goal.doctype, goal.name, "achieved"), 0)

		report.report_date = "2031-06-30"
		report.save()
		report.delete()
		self.assertEqual(frappe.db.get_value(goal.doctype, goal.name, "achieved"), 0)

	def test_vehicle_next_expiry_is_the_earliest(self):
		frappe.set_user(self.user_a)
		vehicle = frappe.get_doc(
			{
				"doctype": "Mit Missionary Vehicle",
				"vehicle_name": "Scope Van",
				"registration_expiry_date": "2031-05-01",
				"insurance_expiry_date": "2031-02-01",
			}
		).insert()
		self.assertEqual(str(vehicle.next_expiry_date), "2031-02-01")

	def test_home_buttons_keep_to_own_records(self):
		from missionsit.mit_missionary.page.missionary import missionary as home

		other = make(
			{
				"doctype": "Mit Missionary Field Report",
				"title": "Scope Other Report",
				"missionary": self.b,
			}
		)
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.PermissionError):
			home.mark_report_sent(other.name)
		with self.assertRaises(frappe.PermissionError):
			home.verify_missionary(self.a)

		own = frappe.get_doc({"doctype": "Mit Missionary Field Report", "title": "Scope Own Report"}).insert()
		self.assertEqual(home.mark_report_sent(own.name)["status"], "Sent")
		self.assertEqual(
			home.get_home()["headline"].split(":")[0],
			frappe.db.get_value("Mit Directory Missionaries", self.a, "missionary_name"),
		)


class TestLinksInReach(IntegrationTestCase):
	"""A record names only what its user may read, and an older link stays."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a, _ = make_missionary("links-a")
		cls.user_b, cls.b, _ = make_missionary("links-b")
		cls.trips, cls.supporters = {}, {}
		for key, missionary in (("a", cls.a), ("b", cls.b)):
			cls.trips[key] = make(
				{"doctype": "Mit Trips", "trip_name": f"Links Trip {key}", "missionary": missionary}
			).name
			cls.supporters[key] = make(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": f"Links Hidden Name {key}",
					"email": f"links-{key}@example.com",
					"missionary": missionary,
				}
			).name
		cls.project_b = make(
			{"doctype": "Mit Outreach Project", "project_name": "Links Project", "missionary": cls.b}
		).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def setUp(self):
		frappe.db.savepoint("links_in_reach")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="links_in_reach")

	def assert_refused(self, doc):
		"""Saving *doc* is refused, and the message gives nothing of the other missionary's record."""
		frappe.clear_messages()
		with self.assertRaises(frappe.PermissionError) as refused:
			doc.save()
		shown = f"{refused.exception} {frappe.get_message_log()}"
		self.assertNotIn("Links Hidden", shown)
		self.assertNotIn(self.b, shown)

	def test_no_record_names_another_missionarys_supporter(self):
		campaign = make(
			{"doctype": "Mit Web App Campaign", "campaign_name": "Links Campaign", "missionary": self.b}
		).name
		money = {"missionary": self.a, "amount": 10}
		records = (
			{"doctype": "Mit Stewardship Donation", **money, "donation_date": "2026-01-02"},
			{"doctype": "Mit Stewardship Pledge", **money, "start_date": "2026-01-02"},
			{"doctype": "Mit Stewardship Recurring Donation", **money, "start_date": "2026-01-02"},
			{
				"doctype": "Mit Stewardship Giving Statement",
				"missionary": self.a,
				"from_date": "2026-01-01",
				"to_date": "2026-12-31",
			},
			{"doctype": "Mit Correspondence Interaction", "missionary": self.a},
			{"doctype": "Mit Correspondence Ministry Task", "title": "Links Task", "missionary": self.a},
			{"doctype": "Mit Trips Participant", "trip": self.trips["a"]},
		)
		frappe.set_user(self.user_a)
		for record in records:
			self.assert_refused(frappe.get_doc({**record, "supporter": self.supporters["b"]}))
		gift = {**records[0], "supporter": self.supporters["a"]}
		self.assert_refused(frappe.get_doc({**gift, "campaign": campaign}))
		self.assertEqual(frappe.get_doc(gift).insert().supporter, self.supporters["a"])

	def test_trip_takes_only_supporters_of_its_own_missionary(self):
		partner = {"prayer_partners": [{"supporter": self.supporters["b"]}]}
		going = {"doctype": "Mit Trips Participant", "trip": self.trips["a"], "full_name": "Links Going"}
		leader = make(
			{
				"doctype": "User",
				"email": "links-leader@example.com",
				"first_name": "Links Leader",
				"send_welcome_email": 0,
				"roles": [{"role": "Trip Leader"}],
			}
		).name
		for user in (self.user_a, leader):
			frappe.set_user(user)
			self.assert_refused(frappe.get_doc({**going, **partner}))
			typed = {"prayer_partners": [{"partner_name": "Links Typed", "email": "typed@example.com"}]}
			frappe.get_doc({**going, **typed}).insert()

		frappe.set_user("Administrator")
		self.assertRaises(frappe.ValidationError, frappe.get_doc({**going, **partner}).insert)
		unnamed = make({"doctype": "Mit Trips", "trip_name": "Links Unnamed Trip"}).name
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({**going, "trip": unnamed, "supporter": self.supporters["a"]}).insert()
		frappe.get_doc({**going, "trip": unnamed}).insert()

	def test_an_older_link_stays_until_it_is_changed(self):
		task = make(
			{"doctype": "Mit Correspondence Ministry Task", "title": "Links Old", "missionary": self.a}
		)
		participant = make({"doctype": "Mit Trips Participant", "trip": self.trips["a"], "full_name": "Old"})
		for doc in (task, participant):
			frappe.db.set_value(doc.doctype, doc.name, "supporter", self.supporters["b"])
		frappe.set_user(self.user_a)
		for doc in (task, participant):
			doc = frappe.get_doc(doc.doctype, doc.name)
			doc.save()
			self.assertEqual(doc.supporter, self.supporters["b"])

	def test_a_copy_that_is_sent_to_print_names_only_open_records(self):
		def show(**values):
			return get_html_and_style(frappe.as_json({"doctype": "Mit Correspondence Interaction", **values}))

		calls = {
			key: make(
				{
					"doctype": "Mit Correspondence Interaction",
					"missionary": missionary,
					"supporter": self.supporters[key],
				}
			).name
			for key, missionary in (("a", self.a), ("b", self.b))
		}
		frappe.set_user(self.user_a)
		own = {"missionary": self.a, "supporter": self.supporters["a"]}
		for copy in (own, {"name": calls["a"], **own}):
			self.assertIn("Links Hidden Name a", show(**copy)["html"])
		for copy in (
			{"missionary": self.a, "supporter": self.supporters["b"]},
			{"name": calls["a"], "missionary": self.a, "supporter": self.supporters["b"]},
			{"name": calls["b"], "missionary": self.a},
		):
			self.assertRaises(frappe.PermissionError, show, **copy)

	def test_a_todo_is_about_a_record_that_its_user_may_open(self):
		about = {"doctype": "ToDo", "description": "Links ToDo", "reference_type": "Mit Contacts Supporter"}
		frappe.set_user(self.user_a)
		self.assert_refused(frappe.get_doc({**about, "reference_name": self.supporters["b"]}))
		own = frappe.get_doc({**about, "reference_name": self.supporters["a"]}).insert()
		own.reference_name = self.supporters["b"]
		self.assert_refused(own)

		frappe.set_user("Administrator")
		assigned = make({**about, "reference_name": self.supporters["b"], "allocated_to": self.user_a})
		frappe.set_user(self.user_a)
		assigned = frappe.get_doc("ToDo", assigned.name)
		assigned.status = "Closed"
		assigned.save()
		self.assertEqual(assigned.status, "Closed")

	def test_code_that_ignores_permissions_is_not_limited(self):
		frappe.set_user(self.user_a)
		task = make(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": "Links Mixed",
				"missionary": self.a,
				"supporter": self.supporters["b"],
			}
		)
		self.assertTrue(task.name)

	def test_outreach_records_stay_with_their_own_project(self):
		milestone = {"doctype": "Mit Outreach Milestone", "milestone_title": "Links Milestone"}
		partner = {"doctype": "Mit Outreach Partner", "partner_type": "Missionary"}
		decision = make(
			{
				"doctype": "Mit Outreach Decision",
				"person_name": "Links Hidden Person",
				"decision_date": "2026-01-01",
				"missionary": self.b,
			}
		).name
		frappe.set_user(self.user_a)
		own = frappe.get_doc({"doctype": "Mit Outreach Project", "project_name": "Links Own"}).insert().name
		self.assert_refused(frappe.get_doc({**milestone, "project": self.project_b}))
		moved = frappe.get_doc({**milestone, "project": own}).insert()
		moved.project = self.project_b
		self.assert_refused(moved)
		frappe.clear_messages()
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({**partner, "project": own, "partner_missionary": self.b}).insert()
		self.assertNotIn("Scope Test", str(frappe.get_message_log()))
		self.assert_refused(
			frappe.get_doc(
				{
					"doctype": "Mit Outreach Baptism",
					"missionary": self.a,
					"person_name": "Links Typed",
					"baptism_date": "2026-01-02",
					"decision": decision,
				}
			)
		)

		# An admin picks by the ID too, and reads it in the message.
		frappe.set_user("Administrator")
		baptism = frappe.get_doc(
			{
				"doctype": "Mit Outreach Baptism",
				"missionary": self.a,
				"person_name": "Links Typed",
				"baptism_date": "2026-01-02",
				"decision": decision,
			}
		)
		with self.assertRaises(frappe.PermissionError) as refused:
			baptism.insert()
		self.assertIn(decision, str(refused.exception))
		self.assertNotIn("Links Hidden", str(refused.exception))

	def test_a_response_stays_with_the_missionarys_own_need(self):
		needs = {
			key: make(
				{
					"doctype": "Mit Marketplace Need",
					"need_title": f"Links Need {key}",
					"missionary": missionary,
				}
			).name
			for key, missionary in (("a", self.a), ("b", self.b))
		}
		response = make(
			{
				"doctype": "Mit Marketplace Response",
				"need": needs["a"],
				"offered_by": "Links Church",
				"offer": "We can help.",
			}
		)
		frappe.set_user(self.user_a)
		response = frappe.get_doc(response.doctype, response.name)
		response.need = needs["b"]
		response.status = "Accepted"
		self.assert_refused(response)
		self.assertEqual(frappe.db.get_value("Mit Marketplace Need", needs["b"], "status"), "Open")

	def test_furlough_visit_names_only_own_supporters(self):
		frappe.set_user(self.user_a)
		furlough = frappe.get_doc(
			{"doctype": "Mit Furlough", "start_date": "2026-01-01", "end_date": "2026-06-01"}
		).insert()
		visit = {
			"doctype": "Mit Furlough Supporter Visit",
			"furlough": furlough.name,
			"visit_date": "2026-02-01",
		}
		self.assert_refused(frappe.get_doc({**visit, "supporter": self.supporters["b"]}))
		own = frappe.get_doc({**visit, "supporter": self.supporters["a"]}).insert()
		self.assertEqual(own.visit_with, "Links Hidden Name a")
