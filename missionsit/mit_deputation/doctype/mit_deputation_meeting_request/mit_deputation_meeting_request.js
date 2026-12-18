// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Meeting Request: once the church says yes, Book the visit makes the Church Visit. Log a
// conversation keeps a private note of each call or email, tied to this request.

frappe.ui.form.on("Mit Deputation Meeting Request", {
	onload: setOwnMissionary,
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.church_visit) {
			frm.add_custom_button(__("Open the visit"), () =>
				frappe.set_route("Form", "Mit Deputation Church Visit", frm.doc.church_visit),
			);
		} else if (frm.doc.status !== "Declined") {
			const button = frm.add_custom_button(__("Book the visit"), () => bookVisit(frm));
			if (frm.doc.status === "Accepted") button.removeClass("btn-default").addClass("btn-primary");
		}
		frm.add_custom_button(__("Log a conversation"), () =>
			frappe.new_doc("Mit Deputation Log", {
				log_type: "Contact",
				church: frm.doc.church,
				meeting_request: frm.doc.name,
				contact_name: frm.doc.contact_name,
				contact_role: frm.doc.contact_role,
				contact_method: frm.doc.contact_method,
			}),
		);
	},
	status(frm) {
		if (["Contacted", "Awaiting Reply"].includes(frm.doc.status) && !frm.doc.next_follow_up) {
			frm.set_value("next_follow_up", frappe.datetime.add_days(frappe.datetime.get_today(), 7));
		}
	},
});

function bookVisit(frm) {
	const go = () =>
		frappe
			.xcall(
				"missionsit.mit_deputation.doctype.mit_deputation_meeting_request.mit_deputation_meeting_request.book_visit",
				{ name: frm.doc.name },
			)
			.then((visit) => {
				frappe.show_alert({ message: __("Visit booked"), indicator: "green" });
				frappe.set_route("Form", "Mit Deputation Church Visit", visit);
			});
	if (frm.is_dirty()) frm.save().then(go);
	else go();
}

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
