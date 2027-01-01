// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Choosing a supporter fills in who the visit is with.

frappe.ui.form.on("Mit Furlough Supporter Visit", {
	supporter(frm) {
		if (!frm.doc.supporter) return;
		frappe.db.get_value("Mit Contacts Supporter", frm.doc.supporter, "full_name").then(({ message }) => {
			if (message && message.full_name) frm.set_value("visit_with", message.full_name);
		});
	},
});
