// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Directory Missionary Team", {
	setup(frm) {
		frm.set_query("missionary", "members", () => ({
			query: "missionsit.mit_directory.doctype.mit_directory_missionary_team.mit_directory_missionary_team.search_team_members",
			filters: { team: frm.is_new() ? null : frm.doc.name },
		}));
	},
});

frappe.ui.form.on("Mit Directory Missionary Team Member", {
	// A new row starts with the user's own name, as every new record does, and the leader is on the team already.
	members_add(frm, doctype, name) {
		frappe.model.set_value(doctype, name, "missionary", null);
	},
});
