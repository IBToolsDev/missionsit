// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Prayer Request", {
	setup(frm) {
		frm.set_query("prayer_team", () => ({ filters: { missionary: frm.doc.missionary } }));
	},
});
