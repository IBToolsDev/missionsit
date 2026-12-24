// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Configs Web App Settings", {
	refresh(frm) {
		const accounts = frm.doc.__onload?.stripe_accounts || [];
		// A chosen one that is gone stays in sight, so that somebody sees why nobody can give.
		const chosen = frm.doc.stripe_account;
		if (chosen && !accounts.includes(chosen)) accounts.push(chosen);
		frm.set_df_property("stripe_account", "options", ["", ...accounts]);
	},
});
