// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The missionaries whose field is this country, read when the form opens.
frappe.ui.form.on("Mit Prayer Country", {
	refresh(frm) {
		const missionaries = frm.doc.__onload?.missionaries || [];
		const field = frm.get_field("missionaries_html");
		if (!missionaries.length) {
			field.$wrapper.html(`<p class="text-muted">${__("None of the missionaries you can see has this country as their field.")}</p>`);
			return;
		}
		const rows = missionaries.map(
			(m) =>
				`<li><a href="/app/mit-directory-missionaries/${encodeURIComponent(m.name)}">${frappe.utils.escape_html(
					m.missionary_name
				)}</a> <span class="text-muted">${frappe.utils.escape_html(__(m.status || ""))}</span></li>`
		);
		field.$wrapper.html(`<ul class="list-unstyled">${rows.join("")}</ul>`);
	},
});
