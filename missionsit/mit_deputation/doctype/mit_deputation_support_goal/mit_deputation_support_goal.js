// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Support Goal: progress is worked out from the missionary's pledges and recurring gifts whenever one changes;
// Work out again does it now, and the bar under the title shows how far it has come.

frappe.ui.form.on("Mit Deputation Support Goal", {
	onload: setOwnMissionary,
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.__onload?.left_out) frm.set_intro(frm.doc.__onload.left_out, "orange");
		frm.add_custom_button(__("Work out again"), () => workOutAgain(frm));
		frm.add_custom_button(__("Pledges"), () =>
			frappe.set_route("List", "Mit Stewardship Pledge", { missionary: frm.doc.missionary }),
		);
		const percent = Math.min(100, frm.doc.percent_reached || 0);
		frm.dashboard.add_progress(__("Support raised"), percent, __("{0}% of {1} a month", [
			percent,
			format_currency(frm.doc.monthly_goal, frm.doc.currency),
		]));
	},
});

// The reload after it would drop what is not saved, so that is saved first.
function workOutAgain(frm) {
	const go = () =>
		frappe
			.xcall(
				"missionsit.mit_deputation.doctype.mit_deputation_support_goal.mit_deputation_support_goal.refresh_progress",
				{ name: frm.doc.name },
			)
			.then(() => frm.reload_doc());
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
