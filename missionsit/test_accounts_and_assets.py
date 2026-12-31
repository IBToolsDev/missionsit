# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for where an account opens after sign-in, the Member Signups switch, and that the desk pages load their
scripts, styles and font from this app."""

import os
import re
from glob import glob
from unittest.mock import patch

import frappe
from frappe.apps import get_default_path
from frappe.core.doctype.user.user import sign_up
from frappe.tests import IntegrationTestCase
from frappe.website.utils import get_home_page

from missionsit.api import portal
from missionsit.mit_configs.doctype.mit_configs_web_app_settings.mit_configs_web_app_settings import (
	SETTINGS,
	WEBSITE,
)
from missionsit.patches import read_signups_from_website

WORK = "missions/portal/work"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_user(key: str, *roles: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"landing-{key}@example.com",
			"first_name": key,
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).name


def forget_website_settings() -> None:
	"""Read them again, as the next request does."""
	if hasattr(frappe.local, "website_settings"):
		del frappe.local.website_settings


class TestAccountsAndAssets(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("accounts")
		self.addCleanup(self.put_back)

	def put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="accounts")
		for doctype in (SETTINGS, WEBSITE):
			frappe.clear_document_cache(doctype, doctype)
		forget_website_settings()

	def get_landing(self, user: str) -> str | None:
		"""Where Frappe sends *user* after sign-in: an app's tile first, then their home page."""
		frappe.set_user(user)
		try:
			return get_default_path() or get_home_page()
		finally:
			frappe.set_user("Administrator")

	def test_church_and_agency_accounts_open_on_their_records(self):
		for role in ("Church User", "Agency User"):
			user = make_user(role.split()[0].lower(), role)
			self.assertEqual(self.get_landing(user), WORK, role)
			frappe.set_user(user)
			readable = {row["doctype"] for module in portal.get_modules() for row in module["doctypes"]}
			frappe.set_user("Administrator")
			self.assertIn("Mit Directory Church", readable, role)

	def test_other_accounts_keep_their_own_home(self):
		self.assertIsNone(portal.get_account_home_page("Guest"))
		self.assertNotIn("desk", self.get_landing(make_user("member")))
		missionary = make_user("missionary", "Missionary", "Church User")
		self.assertIsNone(portal.get_account_home_page(missionary))
		self.assertIn("desk/overview", self.get_landing(missionary))

	def test_beside_churchit_only_an_account_with_a_church_opens_there(self):
		member, account = make_user("cit-member", "Church User"), make_user("cit-account", "Church User")
		church = make(
			{"doctype": "Mit Directory Church", "church_name": "Landing Church", "country": "United States"}
		)
		make(
			{
				"doctype": "User Permission",
				"user": account,
				"allow": "Mit Directory Church",
				"for_value": church.name,
			}
		)
		apps = [*frappe.get_installed_apps(), "churchit"]
		with patch("frappe.get_installed_apps", return_value=apps):
			self.assertIsNone(portal.get_account_home_page(member))
			self.assertEqual(portal.get_account_home_page(account), WORK)

	def set_switch(self, on: int):
		settings = frappe.get_doc(SETTINGS)
		settings.enable_signups = on
		settings.save()
		forget_website_settings()

	def test_member_signups_is_the_sites_own_switch(self):
		self.set_switch(1)
		self.assertFalse(frappe.db.get_single_value(WEBSITE, "disable_signup"))
		self.set_switch(0)
		self.assertTrue(frappe.db.get_single_value(WEBSITE, "disable_signup"))
		self.assertRaises(frappe.ValidationError, sign_up, "landing-new@example.com", "New", "")

		website = frappe.get_doc(WEBSITE)
		website.disable_signup = 0
		website.save()
		self.assertTrue(frappe.db.get_single_value(SETTINGS, "enable_signups"))

	def test_the_patch_changes_what_the_switch_says_not_what_the_site_does(self):
		self.set_switch(1)
		frappe.db.set_single_value(WEBSITE, "disable_signup", 1)
		read_signups_from_website.execute()
		self.assertFalse(frappe.db.get_single_value(SETTINGS, "enable_signups"))
		self.assertTrue(frappe.db.get_single_value(WEBSITE, "disable_signup"))

	def test_desk_pages_load_nothing_from_other_websites(self):
		public = frappe.get_app_path("missionsit", "public")
		files = glob(f"{public}/js/*.js") + glob(f"{public}/css/*.css") + glob(f"{public}/vendor/**/*.css")
		loads = re.compile(
			r"""(?:from |import\(|import |url\(|\.src = |\.href = )["'`(]*(https?://[^"'`)]+)"""
		)
		for path in files:
			with open(path) as file:
				text = file.read()
			self.assertEqual(loads.findall(text), [], path)
			self.assertNotIn("esm.sh", text, path)
			for asset in re.findall(r"/assets/missionsit/(vendor/[\w./-]+)", text):
				self.assertTrue(os.path.exists(os.path.join(public, asset)), asset)
