// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.views.calendar["Mit Trips Meeting"] = {
	field_map: {
		start: "starts_on",
		end: "ends_on",
		id: "name",
		title: "title",
		allDay: 0,
	},
	filters: ["trip", "meeting_type"],
	get_events_method: "frappe.desk.calendar.get_events",
};
