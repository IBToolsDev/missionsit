// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Correspondence Ministry Task", {
	supporter(frm) {
		if (frm.doc.supporter && !frm.doc.missionary) {
			frappe.db.get_value("Mit Contacts Supporter", frm.doc.supporter, "missionary").then(({ message }) => {
				if (message && message.missionary) {
					frm.set_value("missionary", message.missionary);
				}
			});
		}
	},

	contact_doctype(frm) {
		frm.set_value("contact", null);
	},

	contact(frm) {
		if (frm.doc.contact_doctype && frm.doc.contact && !frm.doc.missionary) {
			frappe.db.get_value(frm.doc.contact_doctype, frm.doc.contact, "missionary").then(({ message }) => {
				if (message && message.missionary) {
					frm.set_value("missionary", message.missionary);
				}
			});
		}
	},

	status(frm) {
		if (frm.doc.status === "Completed" && !frm.doc.completed_on) {
			frm.set_value("completed_on", frappe.datetime.now_datetime());
		}
	},
});
