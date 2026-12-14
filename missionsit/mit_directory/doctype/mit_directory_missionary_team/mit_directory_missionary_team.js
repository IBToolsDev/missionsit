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
