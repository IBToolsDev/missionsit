// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.listview_settings["Mit Trips Activity"] = {
	formatters: {
		// The list's own badge escapes "Children's Lesson" twice, which also loses its translation.
		activity_type(value, df) {
			return frappe.ui.badge.html({
				label: __(value),
				theme: frappe.utils.guess_colour(value),
				css_class: "filterable ellipsis",
				attrs: { "data-filter": `${df.fieldname},=,${value}` },
			});
		},
	},
};
