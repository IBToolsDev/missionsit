// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Add to the FAQ copies the question and its answer into a draft FAQ question, and opens it.

frappe.ui.form.on("Mit Configs Help Request", {
	refresh(frm) {
		if (frm.is_new() || !frm.doc.answer || frm.doc.faq) return;
		if (!frappe.model.can_create("Mit Configs Faq")) return;
		frm.add_custom_button(__("Add to the FAQ"), async () => {
			if (frm.is_dirty()) await frm.save();
			const faq = await frappe.xcall(
				"missionsit.mit_configs.doctype.mit_configs_help_request.mit_configs_help_request.make_faq",
				{ name: frm.doc.name },
			);
			frappe.set_route("Form", "Mit Configs Faq", faq);
		});
	},
});
