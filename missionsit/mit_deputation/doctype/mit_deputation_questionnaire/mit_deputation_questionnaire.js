// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Questionnaire: Fill from Past Answers copies your latest answer to each empty question from your other
// questionnaires.

frappe.ui.form.on("Mit Deputation Questionnaire", {
	onload(frm) {
		if (!frm.is_new() || frm.doc.missionary) return;
		frappe.db
			.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
			.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
	},
	refresh(frm) {
		if (frm.is_new() || !(frm.doc.questions || []).some((row) => !(row.answer || "").trim())) return;
		frm.add_custom_button(__("Fill from Past Answers"), () => fillFromPastAnswers(frm));
	},
});

// The reload after it would drop what is not saved, so that is saved first.
function fillFromPastAnswers(frm) {
	const go = () =>
		frm.call("fill_from_past_answers").then(({ message }) => {
			frappe.show_alert({
				message: message
					? __("{0} answers filled in.", [message])
					: __("No past answers match these questions."),
				indicator: message ? "green" : "orange",
			});
			frm.reload_doc();
		});
	if (frm.is_dirty()) frm.save().then(go);
	else go();
}
