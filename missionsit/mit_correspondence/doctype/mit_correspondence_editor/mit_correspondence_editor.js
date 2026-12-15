// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Correspondence Editor", {
	refresh(frm) {
		frm.set_intro(
			__(
				"Built-in: Prayer Letter and Email Campaign. After you add or change a doctype below, reload the desk so its forms get the editor.",
			),
		);
		frm.set_query("document_type", "doctypes", () => ({
			filters: { istable: 0, issingle: 0 },
		}));
	},
});
