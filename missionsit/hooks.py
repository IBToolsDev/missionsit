# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

app_name = "missionsit"
app_title = "MissionsIT"
app_publisher = "MissionsIT"
app_description = "Missionary and ministry fundraising and supporter management."
app_email = "admin@missionsit.com"
app_license = "mit"

add_to_apps_screen = [
	{
		"name": "missionsit",
		"logo": "/assets/frappe/images/frappe-framework-logo.svg",
		"title": "MissionsIT",
		"route": "/desk/overview",
		# Frappe sends an account to its only tile after sign-in, and the desk refuses one without a desk role.
		"has_permission": "frappe.permissions.is_system_user",
	}
]

fixtures = [
	{
		"dt": "Role",
		"filters": [
			[
				"name",
				"in",
				[
					"Missionary",
					"Tentmaker",
					"Organization Admin",
					"Trip Leader",
					"Church User",
					"Agency User",
					"Missions AI User",
					"Member Care",
					"Finance Manager",
					"Directory Manager",
					"Marketplace Manager",
					"Web Manager",
				],
			]
		],
	},
]

# The letter editor (the Editor tab of Configs Settings): a loader on every desk page mounts it on each doctype that has it,
# and the boot tells the loader which doctypes those are.
app_include_css = ["/assets/missionsit/css/desk.css"]
app_include_js = [
	"/assets/missionsit/js/letter_editor.js",
	"/assets/missionsit/js/reader_photos.js",
	"/assets/missionsit/js/overview_menu.js",
]
extend_bootinfo = "missionsit.mit_configs.editor.api.extend_bootinfo"
# PDF links in letters sent before the editor moved out of its doctype folder.
override_whitelisted_methods = {
	"missionsit.mit_configs.doctype.mit_configs_editor.mit_configs_editor.download_pdf": (
		"missionsit.mit_configs.editor.api.download_pdf"
	),
}

# Any doctype can have the letter editor, from this app or another, e.g.
# mit_letter_editor = [{"doctype": "My Letter", "blocks_field": "blocks", "title_field": "title", "outputs": ["email", "pdf"]}]
mit_letter_editor = [
	{
		"doctype": "Mit Trips Update",
		"title_field": "title",
		"date_field": "update_date",
		"cover_field": "cover_image",
		"intro_field": "intro",
		"outputs": ["email", "pdf", "print", "web", "sms"],
		"merge_fields": ["first_name", "full_name"],
		"web_route": "trip-update",
		"editor_fields": ["trip"],
	},
	{
		# A talk or a handout for a church: paper only, with no footer about email.
		"doctype": "Mit Deputation Presentation",
		"title_field": "presentation_name",
		"outputs": ["pdf", "print"],
		"parts": ["head", "give"],
	},
	{
		# The plan for the next term, for the sending church or the board: paper only, signed.
		"doctype": "Mit Furlough Next Term Plan",
		"title_field": "plan_name",
		"outputs": ["pdf", "print"],
		"parts": ["head", "signature"],
	},
	{
		# A report to the sending church or the agency: paper only, so a careful report is not emailed.
		"doctype": "Mit Tentmaker Report",
		"title_field": "report_name",
		"outputs": ["pdf", "print"],
		"parts": ["head", "signature"],
	},
	{
		# A resume for job applications: paper only, with no mission name, logo, signature or give link.
		"doctype": "Mit Tentmaker Resume",
		"title_field": "resume_name",
		"outputs": ["pdf", "print"],
		"parts": [],
	},
]

after_install = "missionsit.setup.after_install"

after_migrate = [
	# A Frappe patch can turn MCP on directly; keep it closed while AI is off (missionsit.ai.switch).
	"missionsit.ai.switch.close_mcp_while_ai_off",
	# On a Frappe with Flow, the privacy label on Flow Model (missionsit.ai.flow_models).
	"missionsit.ai.flow_models.add_privacy_label_field",
	# A doctype that the migrate deleted leaves Blocked from Flow Knowledge.
	"missionsit.ai.flow_switch.forget_missing_blocked_doctypes",
]

after_app_uninstall = "missionsit.ai.flow_switch.forget_missing_blocked_doctypes"

# Church and agency accounts have no desk, so they open on their records in the Member Portal.
get_website_user_home_page = "missionsit.api.portal.get_account_home_page"

website_route_rules = [
	{"from_route": "/donate/<slug>", "to_route": "donate"},
	# A Short Link (mit_web_app_short_link.py).
	{"from_route": "/go/<slug>", "to_route": "go"},
	{"from_route": "/apply/<trip>", "to_route": "apply"},
	# A team member's feedback after a trip; the key is their own (mit_trips_feedback.py).
	{"from_route": "/trip-feedback/<key>", "to_route": "trip_feedback"},
	# A published prayer letter or newsletter (missionsit.mit_configs.editor).
	{"from_route": "/letter/<name>", "to_route": "letter"},
	{"from_route": "/newsletter/<name>", "to_route": "letter"},
	{"from_route": "/trip-update/<name>", "to_route": "letter"},
	# The public web app is a single page app; every path under /missions serves it.
	{"from_route": "/missions/<path:app_path>", "to_route": "missions"},
]

doc_events = {
	# Member Signups in the Web App Settings follows Disable signups here.
	"Website Settings": {
		"on_update": "missionsit.mit_configs.doctype.mit_configs_web_app_settings.mit_configs_web_app_settings.read_signups",
	},
	# A table row stays on its own record (missionsit.missionary_scope).
	"*": {
		"before_validate": "missionsit.missionary_scope.keep_row_on_its_record",
		"validate": "missionsit.reach.keep_in_reach",
		"before_rename": "missionsit.missionary_scope.keep_row_on_its_record",
		"before_discard": "missionsit.missionary_scope.keep_row_on_its_record",
		# Whoever may read a record sees the photos in its editor blocks.
		"on_update": "missionsit.reader_photos.attach_block_photos",
	},
	# Trip money is kept in Stewardship; each trip shows what was spent on it, and a Trip Leader records only
	# trip expenses (mit_trips.py).
	# Gifts and expenses post their own General Ledger lines (missionsit.mit_stewardship.ledger).
	"Mit Stewardship Expense": {
		"before_validate": [
			"missionsit.missionary_scope.fill_own_missionary",
			"missionsit.mit_trips.doctype.mit_trips.mit_trips.fill_trip_missionary",
		],
		"validate": [
			"missionsit.mit_trips.doctype.mit_trips.mit_trips.require_trip_for_trip_leader",
			"missionsit.mit_stewardship.ledger.check_accounts",
		],
		"on_update": [
			"missionsit.mit_trips.doctype.mit_trips.mit_trips.refresh_trip_spent",
			"missionsit.mit_stewardship.ledger.post_expense",
		],
		"on_trash": "missionsit.mit_stewardship.ledger.unpost",
		"after_delete": "missionsit.mit_trips.doctype.mit_trips.mit_trips.refresh_trip_spent",
	},
	"Mit Stewardship Donation": {
		"before_insert": "missionsit.mit_stewardship.doctype.mit_stewardship_donation.mit_stewardship_donation.mark_first_gift",
		"validate": [
			"missionsit.mit_stewardship.ledger.check_accounts",
			"missionsit.mit_web_app.doctype.mit_web_app_fundraiser.mit_web_app_fundraiser.check_gift",
		],
		"on_update": [
			"missionsit.mit_stewardship.ledger.post_donation",
			"missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant.refresh_amount_raised",
			"missionsit.mit_web_app.doctype.mit_web_app_fundraiser.mit_web_app_fundraiser.refresh_for_gift",
			"missionsit.mit_web_app.doctype.mit_web_app_campaign.mit_web_app_campaign.refresh_amount_raised",
			"missionsit.mit_stewardship.doctype.mit_stewardship_agency_statement.mit_stewardship_agency_statement.refresh_for_gift",
			"missionsit.mit_stewardship.doctype.mit_stewardship_donation.mit_stewardship_donation.refresh_thank_you_task",
			"missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you.refresh_for_gift",
		],
		"after_insert": [
			"missionsit.mit_stewardship.doctype.mit_stewardship_donation.mit_stewardship_donation.create_thank_you_task",
			"missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you.make_for_gift",
		],
		"on_trash": [
			"missionsit.mit_stewardship.ledger.unpost",
			"missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you.remove_for_gift",
		],
		"after_delete": [
			"missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant.refresh_amount_raised",
			"missionsit.mit_web_app.doctype.mit_web_app_fundraiser.mit_web_app_fundraiser.refresh_for_gift",
			"missionsit.mit_web_app.doctype.mit_web_app_campaign.mit_web_app_campaign.refresh_amount_raised",
			"missionsit.mit_stewardship.doctype.mit_stewardship_agency_statement.mit_stewardship_agency_statement.refresh_for_gift",
		],
	},
	"Mit Stewardship Pledge": {
		"on_update": "missionsit.mit_deputation.doctype.mit_deputation_support_goal.mit_deputation_support_goal.refresh_for_pledge",
		"after_delete": "missionsit.mit_deputation.doctype.mit_deputation_support_goal.mit_deputation_support_goal.refresh_for_pledge",
	},
	# Flow, Frappe's AI agents: the master switch and its rules (missionsit.ai.flow_switch,
	# missionsit.ai.flow_models). A Frappe without Flow never runs them.
	# AI apps over Frappe's MCP server (missionsit.ai.switch): closed while AI is off, for AI roles only,
	# and System Managers hear of each new connection.
	"System Settings": {
		"validate": "missionsit.ai.switch.refuse_mcp_while_ai_off",
	},
	"OAuth Client": {
		"before_insert": "missionsit.ai.switch.limit_new_app_to_ai_roles",
	},
	"OAuth Bearer Token": {
		"after_insert": "missionsit.ai.switch.tell_system_managers_of_new_ai_app",
	},
	# Pictures pasted into a letter are for its readers (missionsit.reader_photos).
	"Mit Correspondence Prayer Letter": {
		"before_validate": "missionsit.reader_photos.store_pasted_pictures",
	},
	"Mit Trips Update": {
		"before_validate": "missionsit.reader_photos.store_pasted_pictures",
	},
	# A Missionary's new record is under their own name (missionsit.missionary_scope).
	"Mit Trips": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Email": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Deputation Presentation": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Deputation Schedule": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Directory Access Request": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Newsletter": {
		"before_validate": [
			"missionsit.missionary_scope.fill_own_missionary",
			"missionsit.reader_photos.store_pasted_pictures",
		],
	},
	"Mit Correspondence Bulletin Insert": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Prayer Card": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Campaign": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Furlough": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Budget": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship General Ledger": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Account": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Fund Transfer": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Reimbursement": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Giving Statement": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Reconciliation": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Agency Statement": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Contact Message": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Subscription": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Story": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Gallery": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Campaign Update": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Fundraiser": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Campaign Match": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Short Link": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Web App Endorsement": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Project": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Activity": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Target Area": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Group": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Lesson": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Decision": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Baptism": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Discipleship": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach National Leader": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Training Session": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Distribution": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Outreach Campaign": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	# Each kind of contact also keeps its row in All Contacts (missionsit.mit_contacts.all_contacts).
	"Mit Contacts Business": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Family": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Friends": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Home Team": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Reference": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Household Staff": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Guest": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Gift in Kind": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Contacts Household": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Contacts Associates": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Partners": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Tentmakers": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Missionaries": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Outreach": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts Supporter": {
		"on_update": "missionsit.mit_contacts.all_contacts.sync_row",
		"on_trash": "missionsit.mit_contacts.all_contacts.drop_row",
	},
	"Mit Contacts All": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Document": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Field Report": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Deployment": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Household": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Language": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Training": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Emergency Plan": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Residence": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Vehicle": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Equipment": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Ministry Goal": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Vaccination": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Member Care Check-in": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Household Bill": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Missionary Health Profile": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Request": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Team": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Update": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Praise Report": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Alert": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Commitment": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Calendar": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Point": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Meeting": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Fasting Day": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Prayer Persecuted Church": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Request": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Need": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Review": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Classified": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Wish List": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Marketplace Alert": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Tentmaker Job": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Skills Services": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Job Application": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Work Permit": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Credential": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Contract": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Company": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Income": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Tax Filing": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Resume": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Security Plan": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Report": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Tentmaker Time Log": {
		"before_validate": "missionsit.tentmaker_scope.fill_own_tentmaker",
	},
	"Mit Correspondence Email Campaign": {
		"before_validate": [
			"missionsit.missionary_scope.fill_own_missionary",
			"missionsit.reader_photos.store_pasted_pictures",
		],
	},
	"Mit Correspondence Mailing List": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Postal Mailing": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Greeting Card": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Text Message": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Testimonies": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Correspondence Sending Plan": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Mit Stewardship Fund": {
		"before_validate": "missionsit.missionary_scope.fill_own_missionary",
	},
	"Flow Agent": {
		"validate": "missionsit.ai.flow_switch.check_agent",
	},
	"Flow Session": {
		"before_insert": "missionsit.ai.flow_switch.check_new_session",
	},
	"Flow Run": {
		"before_insert": "missionsit.ai.flow_switch.check_new_run",
	},
	"Flow Agent Memory": {
		"before_insert": "missionsit.ai.flow_switch.keep_memory_per_user",
	},
	"Flow Trigger": {
		"before_validate": "missionsit.ai.flow_switch.check_trigger",
	},
	"Flow Knowledge Source": {
		"validate": "missionsit.ai.flow_switch.check_knowledge_source",
	},
	"Flow Model": {
		"validate": "missionsit.ai.flow_models.stamp_privacy_label",
		"on_update": "missionsit.ai.flow_models.sync_agents_on_model",
	},
}

permission_query_conditions = {
	"Mit Contacts Supporter": "missionsit.reach.conditions",
	"Mit Stewardship Pledge": "missionsit.reach.conditions",
	"Mit Stewardship Donation": "missionsit.reach.conditions",
	"Mit Correspondence Ministry Task": "missionsit.reach.conditions",
	"Mit Correspondence Interaction": "missionsit.reach.conditions",
	"Mit Correspondence Prayer Letter": "missionsit.reach.conditions",
	"Mit Directory Church": "missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church.get_permission_query_conditions",
	"Mit Directory Church Verification": "missionsit.mit_directory.doctype.mit_directory_church_verification.mit_directory_church_verification.get_permission_query_conditions",
	"Mit Web App Missionary Profile Page": "missionsit.reach.conditions",
	"Mit Deputation Church Visit": "missionsit.reach.conditions",
	"Mit Stewardship Donation Page": "missionsit.reach.conditions",
	"Mit Stewardship Recurring Donation": "missionsit.reach.conditions",
	"Mit Directory Missionaries": "missionsit.reach.conditions",
	"Mit Directory Missionary Team": "missionsit.mit_directory.doctype.mit_directory_missionary_team.mit_directory_missionary_team.get_permission_query_conditions",
	"Mit Directory Tentmakers": "missionsit.reach.conditions",
	"Mit Deputation Meeting Request": "missionsit.reach.conditions",
	"Mit Deputation Log": "missionsit.reach.conditions",
	"Mit Deputation Love Offering": "missionsit.reach.conditions",
	"Mit Deputation Route Plan": "missionsit.reach.conditions",
	"Mit Deputation Missions Conference": "missionsit.reach.conditions",
	"Mit Deputation Material": "missionsit.reach.conditions",
	"Mit Deputation Support Goal": "missionsit.reach.conditions",
	"Mit Deputation Questionnaire": "missionsit.reach.conditions",
	# A Missionary reads only their own records of these; only church profiles stay shared (missionsit.reach).
	"Mit Trips": "missionsit.reach.conditions",
	# A private file is listed with the record it is attached to.
	"File": "missionsit.missionary_scope.file_conditions",
	"Mit Correspondence Email": "missionsit.reach.conditions",
	"Mit Deputation Presentation": "missionsit.reach.conditions",
	"Mit Deputation Schedule": "missionsit.reach.conditions",
	"Mit Directory Access Request": "missionsit.reach.conditions",
	"Mit Correspondence Newsletter": "missionsit.reach.conditions",
	"Mit Correspondence Bulletin Insert": "missionsit.reach.conditions",
	"Mit Correspondence Prayer Card": "missionsit.reach.conditions",
	"Mit Trips Update": "missionsit.reach.conditions",
	# A Trip Leader reaches the expenses of the trips they lead.
	"Mit Stewardship Expense": "missionsit.reach.conditions",
	"Mit Trips Report": "missionsit.reach.conditions",
	"Mit Trips Incident": "missionsit.reach.conditions",
	# A furlough's records take its missionary (missionsit.mit_furlough.furlough_record).
	"Mit Furlough": "missionsit.reach.conditions",
	"Mit Stewardship Budget": "missionsit.reach.conditions",
	"Mit Stewardship General Ledger": "missionsit.reach.conditions",
	"Mit Stewardship Account": "missionsit.reach.conditions",
	"Mit Stewardship Fund Transfer": "missionsit.reach.conditions",
	"Mit Stewardship Reimbursement": "missionsit.reach.conditions",
	"Mit Stewardship Giving Statement": "missionsit.reach.conditions",
	"Mit Stewardship Agency Statement": "missionsit.reach.conditions",
	"Mit Stewardship Reconciliation": "missionsit.reach.conditions",
	"Mit Stewardship Online Gift": "missionsit.reach.conditions",
	"Mit Web App Contact Message": "missionsit.reach.conditions",
	"Mit Web App Subscription": "missionsit.reach.conditions",
	"Mit Web App Story": "missionsit.reach.conditions",
	"Mit Web App Gallery": "missionsit.reach.conditions",
	"Mit Web App Campaign Update": "missionsit.reach.conditions",
	"Mit Web App Campaign Match": "missionsit.reach.conditions",
	"Mit Web App Fundraiser": "missionsit.reach.conditions",
	"Mit Web App Short Link": "missionsit.reach.conditions",
	"Mit Web App Endorsement": "missionsit.reach.conditions",
	"Mit Outreach Project": "missionsit.reach.conditions",
	"Mit Outreach Activity": "missionsit.reach.conditions",
	"Mit Outreach Partner": "missionsit.reach.conditions",
	"Mit Outreach Milestone": "missionsit.reach.conditions",
	"Mit Outreach Target Area": "missionsit.reach.conditions",
	"Mit Outreach Group": "missionsit.reach.conditions",
	"Mit Outreach Lesson": "missionsit.reach.conditions",
	"Mit Outreach Decision": "missionsit.reach.conditions",
	"Mit Outreach Follow Up": "missionsit.reach.conditions",
	"Mit Outreach Baptism": "missionsit.reach.conditions",
	"Mit Outreach Discipleship": "missionsit.reach.conditions",
	"Mit Outreach National Leader": "missionsit.reach.conditions",
	"Mit Outreach Training Session": "missionsit.reach.conditions",
	"Mit Outreach Distribution": "missionsit.reach.conditions",
	"Mit Outreach Campaign": "missionsit.reach.conditions",
	"Mit Furlough Housing": "missionsit.reach.conditions",
	"Mit Furlough Vehicle Loan": "missionsit.reach.conditions",
	"Mit Furlough Travel": "missionsit.reach.conditions",
	"Mit Furlough Medical Visit": "missionsit.reach.conditions",
	"Mit Furlough Insurance": "missionsit.reach.conditions",
	"Mit Furlough Debrief": "missionsit.reach.conditions",
	"Mit Furlough Rest": "missionsit.reach.conditions",
	"Mit Furlough Schooling": "missionsit.reach.conditions",
	"Mit Furlough Supporter Visit": "missionsit.reach.conditions",
	"Mit Furlough Review": "missionsit.reach.conditions",
	"Mit Furlough Next Term Plan": "missionsit.reach.conditions",
	"Mit Furlough Shipment": "missionsit.reach.conditions",
	"Mit Furlough Checklist": "missionsit.reach.conditions",
	"Mit Furlough Field Supply": "missionsit.reach.conditions",
	"Mit Trips Feedback": "missionsit.reach.conditions",
	"Mit Web App Campaign": "missionsit.reach.conditions",
	"Mit Contacts Business": "missionsit.reach.conditions",
	"Mit Contacts Family": "missionsit.reach.conditions",
	"Mit Contacts Friends": "missionsit.reach.conditions",
	"Mit Contacts Home Team": "missionsit.reach.conditions",
	"Mit Contacts Reference": "missionsit.reach.conditions",
	"Mit Contacts Household Staff": "missionsit.reach.conditions",
	"Mit Contacts Guest": "missionsit.reach.conditions",
	"Mit Contacts Gift in Kind": "missionsit.reach.conditions",
	"Mit Contacts Household": "missionsit.reach.conditions",
	"Mit Contacts Associates": "missionsit.reach.conditions",
	"Mit Contacts Partners": "missionsit.reach.conditions",
	"Mit Contacts Tentmakers": "missionsit.reach.conditions",
	"Mit Contacts Missionaries": "missionsit.reach.conditions",
	"Mit Contacts Outreach": "missionsit.reach.conditions",
	"Mit Contacts All": "missionsit.mit_contacts.all_contacts.get_permission_query_conditions",
	"Mit Missionary Document": "missionsit.reach.conditions",
	"Mit Missionary Field Report": "missionsit.reach.conditions",
	"Mit Missionary Deployment": "missionsit.reach.conditions",
	"Mit Missionary Household": "missionsit.reach.conditions",
	"Mit Missionary Language": "missionsit.reach.conditions",
	"Mit Missionary Training": "missionsit.reach.conditions",
	"Mit Missionary Emergency Plan": "missionsit.reach.conditions",
	"Mit Missionary Residence": "missionsit.reach.conditions",
	"Mit Missionary Vehicle": "missionsit.reach.conditions",
	"Mit Missionary Equipment": "missionsit.reach.conditions",
	"Mit Missionary Ministry Goal": "missionsit.reach.conditions",
	"Mit Missionary Vaccination": "missionsit.reach.conditions",
	"Mit Missionary Member Care Check-in": "missionsit.reach.conditions",
	"Mit Missionary Household Bill": "missionsit.reach.conditions",
	"Mit Missionary Health Profile": "missionsit.reach.conditions",
	# Marketplace: who reads requests and shared records (missionsit.mit_marketplace.permissions).
	"Mit Marketplace Listing": "missionsit.mit_marketplace.permissions.listing_conditions",
	"Mit Marketplace Request": "missionsit.mit_marketplace.permissions.request_conditions",
	"Mit Marketplace Response": "missionsit.reach.conditions",
	"Mit Marketplace Voucher": "missionsit.reach.conditions",
	"Mit Marketplace Loan": "missionsit.reach.conditions",
	"Mit Marketplace Wish List": "missionsit.reach.conditions",
	"Mit Marketplace Alert": "missionsit.reach.conditions",
	"Mit Tentmaker Job": "missionsit.reach.conditions",
	"Mit Prayer Request": "missionsit.reach.conditions",
	"Mit Prayer Team": "missionsit.reach.conditions",
	"Mit Prayer Update": "missionsit.reach.conditions",
	"Mit Prayer Log": "missionsit.reach.conditions",
	"Mit Prayer Praise Report": "missionsit.reach.conditions",
	"Mit Prayer Alert": "missionsit.reach.conditions",
	"Mit Prayer Commitment": "missionsit.reach.conditions",
	"Mit Prayer Calendar": "missionsit.reach.conditions",
	"Mit Prayer Point": "missionsit.reach.conditions",
	"Mit Prayer Meeting": "missionsit.reach.conditions",
	"Mit Prayer Fasting Day": "missionsit.reach.conditions",
	"Mit Prayer Persecuted Church": "missionsit.reach.conditions",
	"Mit Tentmaker Skills Services": "missionsit.reach.conditions",
	"Mit Tentmaker Job Application": "missionsit.reach.conditions",
	"Mit Tentmaker Work Permit": "missionsit.reach.conditions",
	"Mit Tentmaker Credential": "missionsit.reach.conditions",
	"Mit Tentmaker Contract": "missionsit.reach.conditions",
	"Mit Tentmaker Company": "missionsit.reach.conditions",
	"Mit Tentmaker Income": "missionsit.reach.conditions",
	"Mit Tentmaker Tax Filing": "missionsit.reach.conditions",
	"Mit Tentmaker Resume": "missionsit.reach.conditions",
	"Mit Tentmaker Security Plan": "missionsit.reach.conditions",
	"Mit Tentmaker Report": "missionsit.reach.conditions",
	"Mit Tentmaker Time Log": "missionsit.reach.conditions",
	"Mit Correspondence Email Campaign": "missionsit.reach.conditions",
	"Mit Correspondence Gift Thank You": "missionsit.reach.conditions",
	"Mit Correspondence Mailing List": "missionsit.reach.conditions",
	"Mit Correspondence Postal Mailing": "missionsit.reach.conditions",
	"Mit Correspondence Log": "missionsit.reach.conditions",
	"Mit Correspondence Greeting Card": "missionsit.reach.conditions",
	"Mit Correspondence Text Message": "missionsit.reach.conditions",
	"Mit Correspondence Testimonies": "missionsit.reach.conditions",
	"Mit Correspondence Sending Plan": "missionsit.reach.conditions",
	"Mit Stewardship Fund": "missionsit.reach.conditions",
	"Mit Trips Application": "missionsit.reach.conditions",
	"Mit Trips Participant": "missionsit.reach.conditions",
	"Mit Trips Meeting": "missionsit.reach.conditions",
	"Mit Trips Flight": "missionsit.reach.conditions",
	"Mit Trips Activity": "missionsit.reach.conditions",
	"Mit Trips Local Contact": "missionsit.reach.conditions",
	"Mit Directory Organizations": "missionsit.reach.conditions",
	"Mit Configs Help Request": "missionsit.mit_configs.doctype.mit_configs_help_request.mit_configs_help_request.asked_conditions",
	# While AI is off, no list shows a Flow agent (missionsit.ai.flow_switch).
	"Flow Agent": "missionsit.ai.flow_switch.agent_query_conditions",
}

has_permission = {
	# A record stays with its missionary until somebody who may change it moves it (missionsit.reach).
	"*": "missionsit.missionary_scope.has_stored_permission",
	"Mit Contacts Supporter": "missionsit.reach.has_permission",
	"Mit Stewardship Pledge": "missionsit.reach.has_permission",
	"Mit Stewardship Donation": "missionsit.reach.has_permission",
	"Mit Correspondence Ministry Task": "missionsit.reach.has_permission",
	"Mit Correspondence Interaction": "missionsit.reach.has_permission",
	"Mit Correspondence Prayer Letter": "missionsit.reach.has_permission",
	"Mit Directory Church": "missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church.has_permission",
	"Mit Directory Church Verification": "missionsit.mit_directory.doctype.mit_directory_church_verification.mit_directory_church_verification.has_permission",
	"Mit Web App Missionary Profile Page": "missionsit.reach.has_permission",
	"Mit Deputation Church Visit": "missionsit.reach.has_permission",
	"Mit Stewardship Donation Page": "missionsit.reach.has_permission",
	"Mit Stewardship Recurring Donation": "missionsit.reach.has_permission",
	"Mit Directory Missionaries": "missionsit.reach.has_permission",
	"Mit Directory Missionary Team": "missionsit.mit_directory.doctype.mit_directory_missionary_team.mit_directory_missionary_team.has_permission",
	"Mit Directory Tentmakers": "missionsit.reach.has_permission",
	"Mit Deputation Meeting Request": "missionsit.reach.has_permission",
	"Mit Deputation Log": "missionsit.reach.has_permission",
	"Mit Deputation Love Offering": "missionsit.reach.has_permission",
	"Mit Deputation Route Plan": "missionsit.reach.has_permission",
	"Mit Deputation Missions Conference": "missionsit.reach.has_permission",
	"Mit Deputation Material": "missionsit.reach.has_permission",
	"Mit Deputation Support Goal": "missionsit.reach.has_permission",
	"Mit Deputation Questionnaire": "missionsit.reach.has_permission",
	# A Missionary reads only their own records of these (missionsit.reach).
	"Mit Trips": "missionsit.reach.has_permission",
	"Mit Correspondence Email": "missionsit.reach.has_permission",
	"Mit Deputation Presentation": "missionsit.reach.has_permission",
	"Mit Deputation Schedule": "missionsit.reach.has_permission",
	"Mit Directory Access Request": "missionsit.reach.has_permission",
	"Mit Correspondence Newsletter": "missionsit.reach.has_permission",
	"Mit Correspondence Bulletin Insert": "missionsit.reach.has_permission",
	"Mit Correspondence Prayer Card": "missionsit.reach.has_permission",
	"Mit Trips Update": "missionsit.reach.has_permission",
	"Mit Stewardship Expense": "missionsit.reach.has_permission",
	"Mit Trips Report": "missionsit.reach.has_permission",
	"Mit Trips Incident": "missionsit.reach.has_permission",
	"Mit Furlough": "missionsit.reach.has_permission",
	"Mit Stewardship Budget": "missionsit.reach.has_permission",
	"Mit Stewardship General Ledger": "missionsit.reach.has_permission",
	"Mit Stewardship Account": "missionsit.reach.has_permission",
	"Mit Stewardship Fund Transfer": "missionsit.reach.has_permission",
	"Mit Stewardship Reimbursement": "missionsit.reach.has_permission",
	"Mit Stewardship Giving Statement": "missionsit.reach.has_permission",
	"Mit Stewardship Agency Statement": "missionsit.reach.has_permission",
	"Mit Stewardship Reconciliation": "missionsit.reach.has_permission",
	"Mit Stewardship Online Gift": "missionsit.reach.has_permission",
	"Mit Web App Contact Message": "missionsit.reach.has_permission",
	"Mit Web App Subscription": "missionsit.reach.has_permission",
	"Mit Web App Story": "missionsit.reach.has_permission",
	"Mit Web App Gallery": "missionsit.reach.has_permission",
	"Mit Web App Campaign Update": "missionsit.reach.has_permission",
	"Mit Web App Campaign Match": "missionsit.reach.has_permission",
	"Mit Web App Fundraiser": "missionsit.reach.has_permission",
	"Mit Web App Short Link": "missionsit.reach.has_permission",
	"Mit Web App Endorsement": "missionsit.reach.has_permission",
	"Mit Outreach Project": "missionsit.reach.has_permission",
	"Mit Outreach Activity": "missionsit.reach.has_permission",
	"Mit Outreach Partner": "missionsit.reach.has_permission",
	"Mit Outreach Milestone": "missionsit.reach.has_permission",
	"Mit Outreach Target Area": "missionsit.reach.has_permission",
	"Mit Outreach Group": "missionsit.reach.has_permission",
	"Mit Outreach Lesson": "missionsit.reach.has_permission",
	"Mit Outreach Decision": "missionsit.reach.has_permission",
	"Mit Outreach Follow Up": "missionsit.reach.has_permission",
	"Mit Outreach Baptism": "missionsit.reach.has_permission",
	"Mit Outreach Discipleship": "missionsit.reach.has_permission",
	"Mit Outreach National Leader": "missionsit.reach.has_permission",
	"Mit Outreach Training Session": "missionsit.reach.has_permission",
	"Mit Outreach Distribution": "missionsit.reach.has_permission",
	"Mit Outreach Campaign": "missionsit.reach.has_permission",
	"Mit Furlough Housing": "missionsit.reach.has_permission",
	"Mit Furlough Vehicle Loan": "missionsit.reach.has_permission",
	"Mit Furlough Travel": "missionsit.reach.has_permission",
	"Mit Furlough Medical Visit": "missionsit.reach.has_permission",
	"Mit Furlough Insurance": "missionsit.reach.has_permission",
	"Mit Furlough Debrief": "missionsit.reach.has_permission",
	"Mit Furlough Rest": "missionsit.reach.has_permission",
	"Mit Furlough Schooling": "missionsit.reach.has_permission",
	"Mit Furlough Supporter Visit": "missionsit.reach.has_permission",
	"Mit Furlough Review": "missionsit.reach.has_permission",
	"Mit Furlough Next Term Plan": "missionsit.reach.has_permission",
	"Mit Furlough Shipment": "missionsit.reach.has_permission",
	"Mit Furlough Checklist": "missionsit.reach.has_permission",
	"Mit Furlough Field Supply": "missionsit.reach.has_permission",
	"Mit Trips Feedback": "missionsit.reach.has_permission",
	"Mit Web App Campaign": "missionsit.reach.has_permission",
	"Mit Contacts Business": "missionsit.reach.has_permission",
	"Mit Contacts Family": "missionsit.reach.has_permission",
	"Mit Contacts Friends": "missionsit.reach.has_permission",
	"Mit Contacts Home Team": "missionsit.reach.has_permission",
	"Mit Contacts Reference": "missionsit.reach.has_permission",
	"Mit Contacts Household Staff": "missionsit.reach.has_permission",
	"Mit Contacts Guest": "missionsit.reach.has_permission",
	"Mit Contacts Gift in Kind": "missionsit.reach.has_permission",
	"Mit Contacts Household": "missionsit.reach.has_permission",
	"Mit Contacts Associates": "missionsit.reach.has_permission",
	"Mit Contacts Partners": "missionsit.reach.has_permission",
	"Mit Contacts Tentmakers": "missionsit.reach.has_permission",
	"Mit Contacts Missionaries": "missionsit.reach.has_permission",
	"Mit Contacts Outreach": "missionsit.reach.has_permission",
	"Mit Contacts All": "missionsit.mit_contacts.all_contacts.has_permission",
	"Mit Missionary Document": "missionsit.reach.has_permission",
	"Mit Missionary Field Report": "missionsit.reach.has_permission",
	"Mit Missionary Deployment": "missionsit.reach.has_permission",
	"Mit Missionary Household": "missionsit.reach.has_permission",
	"Mit Missionary Language": "missionsit.reach.has_permission",
	"Mit Missionary Training": "missionsit.reach.has_permission",
	"Mit Missionary Emergency Plan": "missionsit.reach.has_permission",
	"Mit Missionary Residence": "missionsit.reach.has_permission",
	"Mit Missionary Vehicle": "missionsit.reach.has_permission",
	"Mit Missionary Equipment": "missionsit.reach.has_permission",
	"Mit Missionary Ministry Goal": "missionsit.reach.has_permission",
	"Mit Missionary Vaccination": "missionsit.reach.has_permission",
	"Mit Missionary Member Care Check-in": "missionsit.reach.has_permission",
	"Mit Missionary Household Bill": "missionsit.reach.has_permission",
	"Mit Missionary Health Profile": "missionsit.reach.has_permission",
	"Mit Marketplace Listing": "missionsit.mit_marketplace.permissions.has_listing_permission",
	"Mit Marketplace Request": "missionsit.mit_marketplace.permissions.has_request_permission",
	"Mit Marketplace Need": "missionsit.mit_marketplace.permissions.has_shared_permission",
	"Mit Marketplace Review": "missionsit.mit_marketplace.permissions.has_shared_permission",
	"Mit Marketplace Classified": "missionsit.mit_marketplace.permissions.has_shared_permission",
	"Mit Marketplace Response": "missionsit.reach.has_permission",
	"Mit Marketplace Voucher": "missionsit.reach.has_permission",
	"Mit Marketplace Loan": "missionsit.reach.has_permission",
	"Mit Marketplace Wish List": "missionsit.reach.has_permission",
	"Mit Marketplace Alert": "missionsit.reach.has_permission",
	"Mit Tentmaker Job": "missionsit.reach.has_permission",
	"Mit Prayer Request": "missionsit.reach.has_permission",
	"Mit Prayer Team": "missionsit.reach.has_permission",
	"Mit Prayer Update": "missionsit.reach.has_permission",
	"Mit Prayer Log": "missionsit.reach.has_permission",
	"Mit Prayer Praise Report": "missionsit.reach.has_permission",
	"Mit Prayer Alert": "missionsit.reach.has_permission",
	"Mit Prayer Commitment": "missionsit.reach.has_permission",
	"Mit Prayer Calendar": "missionsit.reach.has_permission",
	"Mit Prayer Point": "missionsit.reach.has_permission",
	"Mit Prayer Meeting": "missionsit.reach.has_permission",
	"Mit Prayer Fasting Day": "missionsit.reach.has_permission",
	"Mit Prayer Persecuted Church": "missionsit.reach.has_permission",
	"Mit Tentmaker Skills Services": "missionsit.reach.has_permission",
	"Mit Tentmaker Job Application": "missionsit.reach.has_permission",
	"Mit Tentmaker Work Permit": "missionsit.reach.has_permission",
	"Mit Tentmaker Credential": "missionsit.reach.has_permission",
	"Mit Tentmaker Contract": "missionsit.reach.has_permission",
	"Mit Tentmaker Company": "missionsit.reach.has_permission",
	"Mit Tentmaker Income": "missionsit.reach.has_permission",
	"Mit Tentmaker Tax Filing": "missionsit.reach.has_permission",
	"Mit Tentmaker Resume": "missionsit.reach.has_permission",
	"Mit Tentmaker Security Plan": "missionsit.reach.has_permission",
	"Mit Tentmaker Report": "missionsit.reach.has_permission",
	"Mit Tentmaker Time Log": "missionsit.reach.has_permission",
	"Mit Correspondence Email Campaign": "missionsit.reach.has_permission",
	"Mit Correspondence Gift Thank You": "missionsit.reach.has_permission",
	"Mit Correspondence Mailing List": "missionsit.reach.has_permission",
	"Mit Correspondence Postal Mailing": "missionsit.reach.has_permission",
	"Mit Correspondence Log": "missionsit.reach.has_permission",
	"Mit Correspondence Greeting Card": "missionsit.reach.has_permission",
	"Mit Correspondence Text Message": "missionsit.reach.has_permission",
	"Mit Correspondence Testimonies": "missionsit.reach.has_permission",
	"Mit Correspondence Sending Plan": "missionsit.reach.has_permission",
	"Mit Stewardship Fund": "missionsit.reach.has_permission",
	"Mit Trips Application": "missionsit.reach.has_permission",
	"Mit Trips Participant": "missionsit.reach.has_permission",
	"Mit Trips Meeting": "missionsit.reach.has_permission",
	"Mit Trips Flight": "missionsit.reach.has_permission",
	"Mit Trips Activity": "missionsit.reach.has_permission",
	"Mit Trips Local Contact": "missionsit.reach.has_permission",
	"Mit Directory Organizations": "missionsit.reach.has_permission",
	"Mit Configs Help Request": "missionsit.mit_configs.doctype.mit_configs_help_request.mit_configs_help_request.has_asked_permission",
	# The AI switch, public agents and chats open to Everyone (missionsit.ai.flow_switch). Frappe asks
	# Flow's own hooks too, and refuses when any says no.
	"Flow Agent": "missionsit.ai.flow_switch.has_agent_permission",
	"Flow Session": "missionsit.ai.flow_switch.has_session_permission",
	"Flow Knowledge Source": "missionsit.ai.flow_switch.has_knowledge_source_permission",
}

scheduler_events = {
	"hourly": [
		"missionsit.mit_correspondence.doctype.mit_correspondence_email_campaign.email_campaign_scheduler.send_due_campaigns",
	],
	"daily": [
		"missionsit.mit_stewardship.doctype.mit_stewardship_recurring_donation.mit_stewardship_recurring_donation.advance_due_recurring_donations",
		"missionsit.mit_correspondence.doctype.mit_correspondence_sending_plan.mit_correspondence_sending_plan.refresh_sending_plans",
		"missionsit.mit_prayer_wall.doctype.mit_prayer_commitment.mit_prayer_commitment.send_reminders",
		"missionsit.mit_trips.reminders.send_reminders",
		"missionsit.mit_stewardship.online_giving.record_missed_gifts",
	],
}

# The unsubscribe headers of the emails a missionary sends (missionsit.mit_correspondence.unsubscribe).
make_email_body_message = "missionsit.mit_correspondence.unsubscribe.name_list_headers"

# Only System Managers, Organization Admins and Missions AI Users may use Frappe's MCP server
# (missionsit.ai.switch).
auth_hooks = ["missionsit.ai.switch.refuse_mcp_to_other_users"]

# Flow's agents from missionsit, written after each migrate and when a chat model is saved
# (missionsit.ai.flow). A Frappe without Flow never reads this hook.
flow_agents = ["missionsit.ai.flow.agents"]
