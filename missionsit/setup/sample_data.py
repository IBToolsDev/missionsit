# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Idempotent KJV-themed sample data for the desk homes and the public web app.

Run from pilot: ``pilot -b church-dev frappe --site missionsit.localhost \\
execute missionsit.setup.sample_data.load_sample_data``.

Safe to re-run: each record is made only when it is missing, so a re-run after an update adds
the new sample records and leaves the rest as they are.
"""

import json

import frappe
from frappe.utils import add_days, add_months, getdate, today
from frappe.utils.password import update_password

from missionsit.mit_stewardship.ledger import get_account, get_balance

_ORG = {"organization_name": "Antioch Sending Society", "organization_type": "Mission Board"}

_CHURCHES = [
	{"church_name": "First Baptist Church of Antioch", "pastor_name": "Barnabas", "country": "Syria", "city": "Antioch"},
	{"church_name": "Jerusalem Baptist Church",        "pastor_name": "James",    "country": "Israel", "city": "Jerusalem"},
	{"church_name": "Ephesus Baptist Church",          "pastor_name": "John",     "country": "Greece", "city": "Ephesus"},
	{"church_name": "Berea Baptist Church",            "pastor_name": "Sopater",  "country": "Greece", "city": "Berea"},
	{"church_name": "Philippi Baptist Church",         "pastor_name": "Lydia",    "country": "Greece", "city": "Philippi"},
	{"church_name": "Corinth Baptist Church",          "pastor_name": "Apollos",  "country": "Greece", "city": "Corinth"},
	{"church_name": "Amphipolis Baptist Church",       "pastor_name": "Epaphras", "country": "Greece", "city": "Amphipolis"},
]

_MISSIONARIES = [
	{"missionary_name": "Paul of Tarsus",    "status": "On Field",        "field_country": "Greece",    "sending_church": "First Baptist Church of Antioch", "full_support_target": 5500},
	{"missionary_name": "Timothy Judean",    "status": "On Field",        "field_country": "Greece",    "sending_church": "Ephesus Baptist Church",          "full_support_target": 4200},
	{"missionary_name": "Barnabas Levi",     "status": "Home Assignment", "field_country": "Cyprus",    "sending_church": "First Baptist Church of Antioch", "full_support_target": 4800},
	{"missionary_name": "Silas Antiochan",   "status": "Deputation",      "field_country": "Macedonia", "sending_church": "First Baptist Church of Antioch", "full_support_target": 5000},
	{"missionary_name": "Philip Evangelist", "status": "On Field",        "field_country": "Ethiopia",  "sending_church": "Jerusalem Baptist Church",        "full_support_target": 4500},
]

_SUPPORTERS = [
	("Lydia of Thyatira",    "Lydia",       "Thyatira",    "Paul of Tarsus",     "Partner",       100),
	("Aquila ben Pontus",    "Aquila",      "ben Pontus",  "Paul of Tarsus",     "Partner",       150),
	("Phoebe of Cenchrea",   "Phoebe",      "of Cenchrea", "Timothy Judean",     "Partner",        75),
	("Onesiphorus Ephesian", "Onesiphorus", "Ephesian",    "Timothy Judean",     "Presentation",   50),
	("Gaius of Macedonia",   "Gaius",       "of Macedonia","Barnabas Levi",      "Partner",       125),
	("Jason of Thessalonica","Jason",       "of Thessalonica","Barnabas Levi",   "Appointment",   None),
	("Crispus of Corinth",   "Crispus",     "of Corinth",  "Silas Antiochan",    "Partner",        80),
	("Stephanas of Achaia",  "Stephanas",   "of Achaia",   "Silas Antiochan",    "Contact",       None),
	("Cornelius Centurion",  "Cornelius",   "Centurion",   "Philip Evangelist",  "Partner",       200),
	("Mnason of Cyprus",     "Mnason",      "of Cyprus",   "Philip Evangelist",  "Presentation",   60),
]

# Public trips show on the web app. Ephesus is in a restricted country, so its trip is Private.
_TRIPS = [
	{"trip_name": "Macedonia Call 2026",   "status": "Open",      "destination": "Thessalonica", "country": "Greece",   "visibility": "Public",  "missionary": "Silas Antiochan",   "total_goal": 12000, "start": 60, "end": 74,
		"description": "Come over into Macedonia, and help us. The team teaches the scriptures in homes, serves the churches at Philippi and Berea, and prays with the believers by the river."},
	{"trip_name": "Rome Children's Week",  "status": "Open",      "destination": "Rome",         "country": "Italy",    "visibility": "Public",  "missionary": "Paul of Tarsus",    "total_goal":  9000, "start": 75, "end": 83,
		"description": "Lead a week of Bible stories, songs and games for the children of the church that meets in the house of Priscilla and Aquila."},
	{"trip_name": "Ephesus Outreach",      "status": "Planning",  "destination": "Ephesus",      "country": "Türkiye",  "visibility": "Private", "missionary": "Timothy Judean",    "total_goal":  8500, "start": 90, "end": 97,
		"description": ""},
	{"trip_name": "Melita Relief Team",    "status": "Full",      "destination": "Melita",       "country": "Malta",    "visibility": "Public",  "missionary": "Paul of Tarsus",    "total_goal":  7000, "start": 100, "end": 108,
		"description": "Repair storm damage on the island, visit the sick, and thank the people who shewed us no little kindness."},
	{"trip_name": "Crete Church Work",     "status": "Planning",  "destination": "Crete",        "country": "Greece",   "visibility": "Public",  "missionary": "Timothy Judean",    "total_goal":  8000, "start": 120, "end": 130,
		"description": "Help set in order the things that are wanting: a roof for the meeting house, and training for new elders in every city."},
	{"trip_name": "Ethiopia Scripture Trip", "status": "Open",    "destination": "Addis Ababa",  "country": "Ethiopia", "visibility": "Public",  "missionary": "Philip Evangelist", "total_goal": 11000, "start": 150, "end": 162,
		"description": "Carry Bibles to churches along the desert road, and sit with readers who ask, how can I, except some man should guide me?"},
	{"trip_name": "Cyprus Return Journey", "status": "Completed", "destination": "Salamis",      "country": "Cyprus",   "visibility": "Public",  "missionary": "Barnabas Levi",     "total_goal":  6000, "start": -40, "end": -30,
		"description": "Go again and visit our brethren in every city where we have preached the word of the Lord, and see how they do."},
]

_APPLICANTS = [
	("Luke the Physician",    "luke@example.com",       "Macedonia Call 2026",  "Submitted"),
	("Mark Johanan",          "mark@example.com",       "Macedonia Call 2026",  "Accepted"),
	("Tychicus of Asia",      "tychicus@example.com",   "Macedonia Call 2026",  "Under Review"),
	("Demas Thessalonian",    "demas@example.com",      "Ephesus Outreach",     "Submitted"),
	("Trophimus Ephesian",    "trophimus@example.com",  "Ephesus Outreach",     "Waitlist"),
	("Epaphras of Colossae",  "epaphras@example.com",   "Ephesus Outreach",     "Accepted"),
]

# What every participant must have or do: (name, category, has an expiry date, needs a copy, what to do)
_TRIP_REQUIREMENTS = [
	("Passport",         "Document", 1, 1, "Valid for six months after the trip ends."),
	("Visa",             "Document", 1, 1, "Apply at least eight weeks before the trip."),
	("Vaccinations",     "Health",   0, 1, "Ask your doctor which ones the destination needs."),
	("Signed Waiver",    "Form",     0, 1, "Sign and return the trip waiver."),
	("Background Check", "Form",     0, 0, "Needed to work with children."),
	("Team Training",    "Training", 0, 0, "Come to the three team meetings before the trip."),
	("Trip Payment",     "Payment",  0, 0, "The trip cost, paid by gifts or by you."),
]

# Each trip's map pin, requirements and stops: trip -> ((lat, lng), [requirements],
# [(day from the start, place, what happens, lodging, travel, lat, lng)])
_TRIP_PLANS = {
	"Macedonia Call 2026": ((40.6401, 22.9444), ["Passport", "Visa", "Vaccinations", "Signed Waiver", "Trip Payment"], [
		(0, "Troas", "Sail for Macedonia", "Harbour inn", "Ship", 39.7533, 26.1597),
		(2, "Neapolis", "Land and walk to Philippi", "", "Ship", 40.9369, 24.4128),
		(3, "Philippi", "Prayer by the river; Lydia's household", "Lydia's house", "On foot", 41.0130, 24.2864),
		(9, "Amphipolis", "Pass through", "", "Egnatian Way", 40.8217, 23.8461),
		(10, "Thessalonica", "Three sabbaths in the synagogue", "Jason's house", "Egnatian Way", 40.6401, 22.9444),
		(13, "Berea", "Search the scriptures daily", "Guest house", "By night", 40.5236, 22.2019),
	]),
	"Ephesus Outreach": ((37.9411, 27.3419), ["Passport", "Signed Waiver", "Team Training"], [
		(0, "Ephesus", "Teach daily in the school of Tyrannus", "Aquila's house", "Flight", 37.9411, 27.3419),
		(4, "Smyrna", "Visit the church", "Guest house", "Bus", 38.4237, 27.1428),
		(6, "Miletus", "Meet the Ephesian elders", "Harbour inn", "Bus", 37.5306, 27.2783),
	]),
	"Cyprus Return Journey": ((35.1850, 33.9000), ["Passport", "Signed Waiver"], [
		(0, "Seleucia", "Sail for Cyprus", "", "Ship", 36.1236, 35.9236),
		(1, "Salamis", "Preach in the synagogues", "Mnason's house", "Ship", 35.1850, 33.9000),
		(7, "Paphos", "Meet the proconsul", "Guest house", "Road across the island", 34.7720, 32.4297),
	]),
}

# Who is on each team: (trip, name, status, goal, {requirement: (status, days from the trip's start to expiry)})
_TRIP_TEAM = [
	("Macedonia Call 2026", "Luke the Physician", "Confirmed", 2500, {
		"Passport": ("Approved", 5), "Visa": ("Approved", 400), "Vaccinations": ("Approved", None),
		"Signed Waiver": ("Approved", None), "Trip Payment": ("Approved", None)}),
	("Macedonia Call 2026", "Mark Johanan", "Confirmed", 2500, {
		"Passport": ("Approved", 900), "Visa": ("Submitted", None), "Signed Waiver": ("Approved", None)}),
	("Macedonia Call 2026", "Aquila ben Pontus", "Accepted", 2000, {"Passport": ("Approved", 1200)}),
	("Ephesus Outreach", "Epaphras of Colossae", "Accepted", 1800, {"Passport": ("Approved", 700)}),
	("Ephesus Outreach", "Phoebe of Cenchrea", "Confirmed", 1800, {
		"Passport": ("Approved", 1500), "Signed Waiver": ("Approved", None), "Team Training": ("Submitted", None)}),
	("Cyprus Return Journey", "Gaius of Macedonia", "Completed", 1500, {
		"Passport": ("Approved", 800), "Signed Waiver": ("Approved", None)}),
	("Cyprus Return Journey", "Mnason of Cyprus", "Completed", 1500, {
		"Passport": ("Approved", 600), "Signed Waiver": ("Approved", None)}),
]

# Each trip's budget and payment schedule: trip -> (planned team size,
# [(category, planned, per person, notes)], [(payment, days from today, or "start-N" for N days before the trip, amount)])
_TRIP_BUDGETS = {
	"Macedonia Call 2026": (6, [
		("Flights", 850, 1, "Return to Thessalonica"), ("Lodging", 1800, 0, "Two weeks of guest houses"),
		("Food", 280, 1, "Twenty a day"), ("Ground Travel", 600, 0, "A van along the Egnatian Way"),
		("Insurance", 60, 1, ""), ("Ministry Supplies", 400, 0, "Bibles and tracts"), ("Gifts for Hosts", 200, 0, ""),
	], [("Deposit", -20, 300), ("Second payment", 20, 900), ("Balance", "start-14", 490)]),
	"Ephesus Outreach": (5, [
		("Flights", 700, 1, ""), ("Lodging", 1200, 0, "Aquila's house and a guest house"), ("Food", 150, 1, ""),
		("Ground Travel", 300, 0, "Buses to Smyrna and Miletus"), ("Ministry Supplies", 250, 0, "Lesson books"),
	], [("Deposit", 10, 200), ("Balance", "start-14", 1000)]),
	"Cyprus Return Journey": (2, [
		("Flights", 300, 1, "The ship from Seleucia"), ("Lodging", 500, 0, ""), ("Food", 120, 1, ""),
	], [("Deposit", -70, 200), ("Balance", -54, 470)]),
}

# Gifts toward a team member's trip, from the trip missionary's supporters: (trip, team member, supporter, amount)
_TRIP_GIFTS = [
	("Macedonia Call 2026", "Luke the Physician", "Crispus of Corinth", 1000),
	("Macedonia Call 2026", "Luke the Physician", "Stephanas of Achaia", 690),
	("Macedonia Call 2026", "Mark Johanan", "Crispus of Corinth", 300),
	("Cyprus Return Journey", "Gaius of Macedonia", "Gaius of Macedonia", 670),
	("Cyprus Return Journey", "Mnason of Cyprus", "Jason of Thessalonica", 670),
]

# What a trip cost, kept in Stewardship: (trip, category, amount, days from today, what for)
_TRIP_SPENDING = [
	("Macedonia Call 2026", "Travel", 1200, -10, "Ship deposit, Troas to Neapolis"),
	("Cyprus Return Journey", "Travel", 600, -45, "The ship from Seleucia"),
	("Cyprus Return Journey", "Housing", 500, -40, "Guest houses in Salamis and Paphos"),
	("Cyprus Return Journey", "Ministry", 240, -38, "Bibles in Greek"),
]

# Travel and leaders-only details: team member -> {field: value}; a time is (day from the trip's start, "HH:MM")
_TRIP_TRAVEL = {
	"Luke the Physician": {"arrival_flight": "Aegean A3 612", "arrival_time": (0, "10:30"), "departure_flight": "Aegean A3 613",
		"departure_time": (14, "18:05"), "date_of_birth": "1990-04-12", "passport_number": "X1234567",
		"emergency_contact_name": "Theophilus", "emergency_contact_phone": "+30 555 0101",
		"emergency_contact_relationship": "Friend", "allergies": "Penicillin"},
	"Mark Johanan": {"arrival_flight": "Aegean A3 612", "arrival_time": (0, "10:30"), "dietary_needs": "Vegetarian",
		"date_of_birth": "1998-09-03", "passport_number": "X7654321", "emergency_contact_name": "Mary of Jerusalem",
		"emergency_contact_phone": "+972 555 0102", "emergency_contact_relationship": "Mother"},
	"Aquila ben Pontus": {"emergency_contact_name": "Priscilla", "emergency_contact_phone": "+30 555 0103",
		"emergency_contact_relationship": "Wife", "medications": "Blood pressure tablets, morning"},
}

# News from the trips, written in the editor: (title, trip, written by, days from today, status,
# published on the web, cover, intro, blocks)
_TRIP_UPDATES = [
	("Packing for Macedonia", "Macedonia Call 2026", "Luke the Physician", -4, "Sent", 1, "road",
	 "Two months until we sail from Troas. Here is the plan, and how to pray.",
	 [("Heading", {"heading": "Come over into Macedonia, and help us"}),
	  ("Text", {"content": "<p>Dear {first_name}, thank you for sending us. Six of us sail from Troas in eight weeks, "
	  "and we will walk the Egnatian Way from Philippi to Berea.</p>"}),
	  ("Schedule", {"items": "Day 1 | Sail from Troas\nDay 4 | Philippi\nDay 11 | Thessalonica\nDay 14 | Berea"}),
	  ("Prayer Requests", {"items": "Visas for the whole team\nOpen hearts by the river in Philippi\nSafe travel"}),
	  ("Sign-off", {"content": "<p>In His service,</p>", "heading": "Luke, for the team"})]),
	("Pray for Ephesus", "Ephesus Outreach", None, -1, "Draft", 0, "hills",
	 "Our team is training for three weeks of teaching in Ephesus.",
	 [("Text", {"content": "<p>We meet three times before we go, to pray and to prepare our lessons.</p>"}),
	  ("Prayer Requests", {"items": "A great door and effectual\nPeace where there is opposition"})]),
	("Home from Cyprus", "Cyprus Return Journey", None, -25, "Sent", 1, "harbour",
	 "We are home, and the churches of Cyprus send their greetings.",
	 [("Text", {"content": "<p>From Salamis to Paphos we preached in the synagogues, and the proconsul believed.</p>"}),
	  ("By the Numbers", {"items": "12 | came to faith\n5 | baptized\n9 | services held"}),
	  ("Praises", {"items": "The proconsul at Paphos believed\nEvery team member came home well"})]),
]

# The debrief after a trip: trip -> (status, photo, figures, what the team did, testimonies, lessons)
_TRIP_REPORTS = {
	"Cyprus Return Journey": ("Final", "harbour",
		[("Salvations", 12, ""), ("Baptisms", 5, "In the sea at Salamis"), ("Services Held", 9, ""),
		 ("Bibles Given", 40, "In Greek"), ("People Served", 300, "Meals and medical visits")],
		"<p>The team preached in the synagogues of Salamis, then crossed the island to Paphos.</p>",
		"<p>Sergius Paulus, the proconsul, asked to hear the word of God, and believed.</p>",
		"<p>Plan the crossing to Paphos with more time, and bring more Bibles in Greek.</p>"),
}

# Team meetings: (trip, title, kind, days from today, status, counts toward, who came)
_TRIP_MEETINGS = [
	("Macedonia Call 2026", "Team orientation", "Orientation", -12, "Held", None,
	 ["Luke the Physician", "Mark Johanan", "Aquila ben Pontus"]),
	("Macedonia Call 2026", "Visas and travel night", "Logistics", 10, "Planned", None, []),
	("Ephesus Outreach", "Meet the team", "Training", -20, "Held", "Team Training",
	 ["Epaphras of Colossae", "Phoebe of Cenchrea"]),
	("Ephesus Outreach", "Teaching practice", "Training", -6, "Held", "Team Training", ["Phoebe of Cenchrea"]),
	("Ephesus Outreach", "Prayer and packing", "Training", 14, "Planned", "Team Training", []),
	("Cyprus Return Journey", "Debrief", "Debrief", -25, "Held", None, ["Gaius of Macedonia", "Mnason of Cyprus"]),
]

# Incidents: (trip, team member, type, severity, status, days after the trip's start, where, what happened,
# what was done)
_TRIP_INCIDENTS = [
	("Cyprus Return Journey", "Gaius of Macedonia", "Illness", "Low", "Closed", 0, "On the ship",
	 "Seasick on the crossing from Seleucia.", "Rest and water; well by Salamis."),
	("Cyprus Return Journey", None, "Security", "Medium", "Following Up", 7, "Paphos",
	 "Elymas the sorcerer opposed the team before the proconsul.",
	 "The team stayed together and met only in the proconsul's house."),
]

# A packing list to start trips from: (item, quantity, category, carried for the team)
_PACKING_LIST = ("Mediterranean Summer", "A summer trip around the Mediterranean, by ship and on foot.", [
	("Passport and a copy", 1, "Documents", 0), ("Light clothes for a week", 1, "Clothing", 0),
	("Walking shoes", 1, "Clothing", 0), ("Sun hat", 1, "Clothing", 0), ("Bible", 1, "Ministry", 0),
	("Medicines you take", 1, "Health", 0), ("First aid kit", 1, "Health", 1), ("Water filter", 2, "Gear", 1),
	("Greek tracts", 200, "Ministry", 1),
])

# Host, packing, team gear carriers, duties and rooms of a trip: trip -> (host, gear carriers, duties, rooms)
_TRIP_LOGISTICS = {
	"Macedonia Call 2026": (
		{"host_organization": "The church at Philippi", "host_contact_name": "Lydia of Thyatira",
		 "host_contact_phone": "+30 555 0200", "lodging_address": "Lydia's house, by the river at Philippi",
		 "host_requests": "Bring purple dye samples for the market, and lead a children's hour each evening."},
		{"First aid kit": "Luke the Physician", "Water filter": "Aquila ben Pontus", "Greek tracts": "Mark Johanan"},
		[(3, "Cooking", "Mark Johanan"), (3, "Morning devotions", "Luke the Physician"),
		 (10, "Driving the van", "Aquila ben Pontus"), (10, "Morning devotions", "Mark Johanan")],
		{"Luke the Physician": "Room 1", "Mark Johanan": "Room 1", "Aquila ben Pontus": "Room 2"},
	),
}

# Feedback after a trip: team member -> answers; a team member asked but not answered yet is None
_TRIP_FEEDBACK = {
	"Gaius of Macedonia": {"would_go_again": "Yes", "overall_rating": 5, "preparation_rating": 3,
		"leadership_rating": 5, "host_rating": 5, "highlights": "Seeing the proconsul believe.",
		"improvements": "More time for the crossing to Paphos, and more Bibles in Greek."},
	"Mnason of Cyprus": None,
}

# Who prays for each team member: (team member, supporter, or name and email, how they pray, thanked already)
_TRIP_PRAYER_PARTNERS = [
	("Luke the Physician", "Crispus of Corinth", None, None, "Every Day", 0),
	("Luke the Physician", None, "Theophilus", "theophilus@example.com", "Every Day", 0),
	("Mark Johanan", None, "Mary of Jerusalem", "mary.jerusalem@example.com", "Some Days", 0),
	("Gaius of Macedonia", "Jason of Thessalonica", None, None, "Every Day", 1),
]

# Each trip's emergency plan: trip -> {field: value}, with its phone tree as (caller, calls)
_TRIP_EMERGENCY_PLANS = {
	"Macedonia Call 2026": ({
		"emergency_status": "Ready", "hospital_name": "Hospital of Thessalonica", "hospital_phone": "+30 555 0300",
		"hospital_address": "Near the Egnatian Way, Thessalonica", "embassy_name": "Consulate in Thessalonica",
		"embassy_phone": "+30 555 0301", "police_number": "100", "ambulance_number": "166",
		"insurer": "Pilgrim Travel Cover", "policy_number": "PTC-2026-0612", "insurer_phone": "+1 555 0302",
		"meeting_point": "Jason's house, by the agora", "evacuation_route": "The van to the airport at Thessalonica; Aquila drives.",
	}, [("Luke the Physician", "Mark Johanan"), ("Luke the Physician", "Aquila ben Pontus")]),
	"Ephesus Outreach": ({"emergency_status": "Draft", "hospital_name": "Hospital of Ephesus", "ambulance_number": "112"}, []),
}

# Group bookings: (trip, direction, status, airline, booking reference, ticket by in days from today, fare,
# [(flight, from, to, departs, arrives) with times as (day from the trip's start, "HH:MM")], passengers)
_TRIP_FLIGHTS = [
	("Macedonia Call 2026", "Outbound", "Ticketed", "Aegean", "K7Q2XM", None, 850,
	 [("A3 611", "JFK", "ATH", (-1, "17:40"), (0, "08:50")), ("A3 612", "ATH", "SKG", (0, "09:40"), (0, "10:30"))],
	 ["Luke the Physician", "Mark Johanan"]),
	("Macedonia Call 2026", "Return", "Held", "Aegean", "K7Q3RN", 5, 850,
	 [("A3 613", "SKG", "ATH", (14, "18:05"), (14, "19:00")), ("A3 610", "ATH", "JFK", (14, "21:15"), (15, "02:10"))],
	 ["Luke the Physician", "Mark Johanan"]),
]

# Ministry activities: (trip, title, kind, status, day from the trip's start, where, led by, scripture, plan,
# [(material, quantity, ready)])
_TRIP_ACTIVITIES = [
	("Ephesus Outreach", "Children's hour: the Good Shepherd", "Children's Lesson", "Planned", 1, "Aquila's house",
	 "Phoebe of Cenchrea", "John 10:11", "<p>Sing, tell the story with felt sheep, then colour a shepherd.</p>",
	 [("Felt sheep", 12, 1), ("Crayons", 3, 0)]),
	("Ephesus Outreach", "Mend the meeting room roof", "Work Project", "Ready", 3, "The school of Tyrannus",
	 "Epaphras of Colossae", "", "<p>Replace the broken tiles over the east wall before the rains.</p>",
	 [("Roof tiles", 40, 1), ("Ladder", 1, 1)]),
	("Macedonia Call 2026", "Prayer by the river", "Evangelism", "Ready", 3, "The river outside Philippi",
	 "Luke the Physician", "Acts 16:13", "<p>Meet the women who gather to pray, and speak of Jesus.</p>",
	 [("Gospels of Luke in Greek", 30, 1)]),
]

_PRAYER_LETTERS = [
	("Greetings from Greece",       "Paul of Tarsus",    -14, "Sent"),
	("Sailing for Macedonia",       "Paul of Tarsus",     -3, "Draft"),
	("Timothy's Autumn Update",     "Timothy Judean",    -21, "Sent"),
	("From the Hills of Ephesus",   "Timothy Judean",     -2, "Draft"),
	("Furlough Progress",           "Barnabas Levi",     -30, "Sent"),
	("Cyprus in Our Hearts",        "Barnabas Levi",     -10, "Sent"),
	("Deputation Doors Opening",    "Silas Antiochan",   -45, "Sent"),
	("From Ethiopia with Joy",      "Philip Evangelist", -18, "Sent"),
	("A Year of Grace",             "Silas Antiochan",    -1, "Draft"),
]

# Letter editor sample images: real public-domain and CC0 photos shipped with the app (see CREDITS.md).
_LETTER_IMAGE = "/assets/missionsit/images/sample_letters/{}.jpg"

# What each sample prayer letter says, block by block: title -> (cover image, publish on web, intro,
# blocks as (block type, fields)). Together they use every block type of the letter editor, and the
# {first_name} and {full_name} placeholders that are filled in for each supporter.
_LETTER_BODIES = {
	"Greetings from Greece": ("harbour", 1,
		"Dear {first_name}, grace be unto you, and peace. We have come safely to Greece, and the Lord has gone before us.",
		[("Heading", {"heading": "Landing at Cenchreae"}),
		 ("Text", {"content": "<p>We came into the harbour at Cenchreae at sunset. Phoebe met us at the water and took us to the church that meets in her house. The next morning we walked the road up to Corinth.</p>"}),
		 ("Image", {"image": "harbour", "caption": "The harbour at Cenchreae, the evening we landed"}),
		 ("Text", {"content": "<p>Aquila and Priscilla have taken us in. By day we make tents together in the market; on the sabbath we reason in the synagogue. <b>Crispus, the chief ruler of the synagogue, has believed with all his house.</b></p>"}),
		 ("Two Images", {"image": "market", "image_2": "village", "caption": "The tentmakers' street, and the house next to the synagogue where we now meet"}),
		 ("Praises", {"items": "Safe travel from Athens\nA home and work with Aquila and Priscilla\nCrispus and his household have believed"}),
		 ("Prayer Requests", {"heading": "Please pray with us", "items": "Boldness to speak and not hold our peace\nThe new believers, as opposition grows\nTimothy and Silas, on their way from Macedonia"}),
		 ("Quote", {"content": "<p>Be not afraid, but speak, and hold not thy peace: for I am with thee, and no man shall set on thee to hurt thee: for I have much people in this city.</p>", "caption": "Acts 18:9-10"}),
		 ("Button", {"button_label": "Give to the work in Greece", "button_url": "/donate/paul-in-greece"}),
		 ("Divider", {}),
		 ("Text", {"content": "<p>Thank you, {first_name}, for every prayer and every gift. You are partners with us in the gospel.</p>"})]),
	"Sailing for Macedonia": ("road", 0,
		"Dear {first_name}, a man of Macedonia stood in a vision and said, Come over and help us. We are getting ready.",
		[("Heading", {"heading": "The road north"}),
		 ("Text", {"content": "<p>We plan to sail from Troas to Samothracia and on to Neapolis, then walk the Egnatian Way to Philippi.</p>"}),
		 ("Two Images", {"image": "road", "image_2": "harbour", "caption": "The way we will go"}),
		 ("Prayer Requests", {"items": "A ship and fair winds\nA place of prayer in Philippi\nFunds for the journey"}),
		 ("Text", {"content": "<p>More soon, when we land.</p>"})]),
	"Timothy's Autumn Update": ("hills", 0,
		"Dear {full_name}, greetings from the church in Ephesus.",
		[("Text", {"content": "<p>The church keeps growing. We now meet in three houses, and two brothers are learning to teach.</p>"}),
		 ("Image", {"image": "hills", "caption": "Morning over the hills of Ephesus"}),
		 ("Praises", {"heading": "We thank God for", "items": "Two new elders appointed\nHealing after a long illness"}),
		 ("Prayer Requests", {"items": "Faithful men who shall be able to teach others also\nSound doctrine in a city full of other voices"}),
		 ("Quote", {"content": "<p>And the things that thou hast heard of me among many witnesses, the same commit thou to faithful men.</p>", "caption": "2 Timothy 2:2"})]),
	"From the Hills of Ephesus": ("hills", 0,
		"Dear {first_name}, a short note before winter.",
		[("Heading", {"heading": "A quiet season"}),
		 ("Text", {"content": "<p>This draft is short on purpose, to test a letter with only a few blocks.</p>"}),
		 ("Divider", {}),
		 ("Text", {"content": "<p>With love in Christ.</p>"})]),
	"Furlough Progress": ("village", 0,
		"Dear {first_name}, greetings from home.",
		[("Text", {"content": "<p>The surgery went well, and I am walking further each day. I have visited eleven of our supporting churches so far.</p>"}),
		 ("Image", {"image": "village", "caption": "Sunday at one of our supporting churches"}),
		 ("Prayer Requests", {"items": "Full recovery before the spring\nThe churches still to visit"}),
		 ("Button", {"button_label": "Help send Barnabas back to Cyprus", "button_url": "/donate/barnabas-cyprus"})]),
	"Cyprus in Our Hearts": ("harbour", 0,
		"Dear {first_name}, our hearts are still in Salamis.",
		[("Two Images", {"image": "harbour", "image_2": "village", "caption": "Salamis harbour, and the church in the hills"}),
		 ("Quote", {"content": "<p>And when he was come, and had seen the grace of God, was glad, and exhorted them all.</p>", "caption": "Acts 11:23"})]),
	"Deputation Doors Opening": ("road", 0,
		"Dear {first_name}, the doors keep opening.",
		[("Text", {"content": "<p>This quarter I have presented the work in Macedonia at nine churches.</p>"}),
		 ("Praises", {"items": "Nine churches visited\nFour new monthly partners"}),
		 ("Prayer Requests", {"items": "The support still needed\nThe last churches on the route"}),
		 ("Button", {"button_label": "Partner with Silas", "button_url": "/donate/send-silas"})]),
	"From Ethiopia with Joy": ("class", 1,
		"Dear {first_name}, the Bible classes in Addis Ababa are full.",
		[("Heading", {"heading": "A class under the tree"}),
		 ("Text", {"content": "<p>Thirty-one new believers now meet twice a week under the big tree behind the house. A translator has joined us, an answer to your prayers.</p>"}),
		 ("Image", {"image": "class", "caption": "The Tuesday class"}),
		 ("Two Images", {"image": "market", "image_2": "village", "caption": "The market where we meet people, and a village church to the south"}),
		 ("Praises", {"items": "A translator for the Amharic class\nThirty-one new believers"}),
		 ("Prayer Requests", {"items": "Bibles for every new believer\nSafety on the roads south"}),
		 ("Quote", {"content": "<p>Then Philip opened his mouth, and began at the same scripture, and preached unto him Jesus.</p>", "caption": "Acts 8:35"}),
		 ("Button", {"button_label": "Give for the Bible classes", "button_url": "/donate/addis-classes"})]),
	# Every newer block type, to try them in the editor.
	"A Year of Grace": ("road", 0,
		"Dear {first_name}, look what the Lord has done this year.",
		[("Scripture", {"content": "<p>The LORD hath done great things for us; whereof we are glad.</p>", "caption": "Psalm 126:3"}),
		 ("By the Numbers", {"heading": "This year, by God's grace", "items": "42 | Churches visited\n9 | Baptisms\n310 | Bibles given\n18,000 | Miles driven"}),
		 ("Photo & Text", {"image": "road", "heading": "On the road again", "content": "<p>The old car carried us through nine states. Every church gave us a meal and a bed, and many gave a pledge.</p>", "align": "Left"}),
		 ("Three Photos", {"image": "harbour", "image_2": "hills", "image_3": "village", "caption": "Places the gospel went this year"}),
		 ("Callout", {"heading": "One urgent need", "content": "<p>Our visa interview is on March 3. Please pray that the papers are approved the same day.</p>"}),
		 ("Goal", {"heading": "Monthly support", "percent": 72, "caption": "$3,600 of $5,000 a month pledged", "button_label": "Become a partner", "button_url": "/missions/give"}),
		 ("Schedule", {"heading": "Where we will be", "items": "Jan 12 | First Baptist Church, Dallas TX\nJan 19 | Grace Bible Church, Waco TX\nFeb 2 | Calvary Baptist, Tulsa OK"}),
		 ("Video", {"button_url": "https://example.org/our-year", "image": "road", "button_label": "Watch our year in two minutes", "caption": "Filmed on the road"}),
		 ("Spacer", {}),
		 ("HTML", {"html": "<p style=\"text-align:center;font-size:14px;color:#52525b;\">Write to us at <b>PO Box 12, Antioch</b></p>"}),
		 ("Sign-off", {"content": "<p>With grateful hearts,</p>", "heading": "Silas and family", "image": "class"})]),
}

# The letter editor's look: the organization's default, and the missionaries with a style of their own.
_LETTER_LOOK = {
	"display_name": "Antioch Sending Society",
	"primary_color": "#1f4e79",
	"accent_color": "#2f855a",
	"give_url": "/missions/give",
	"give_label": "Give to the work",
	"footer": "You receive this letter because you pray for our missionaries. Reply to stop receiving it.",
}
_LETTER_STYLES = [
	# (missionary, primary color, accent color, give link, signature)
	("Paul of Tarsus",    "#7c2d12", "#b45309", "/donate/paul-in-greece", "<p>Grace be with you all.<br><b>Paul</b></p>"),
	("Philip Evangelist", "#065f46", "#0e7490", "/donate/addis-classes",  "<p>Rejoicing with you,<br><b>Philip</b></p>"),
]

_TASKS = [
	# (title, task_type, tag, supporter, missionary, status, priority, due_offset)
	("Thank You note to Lydia",  "Thank You",   "Thank",                  "Lydia of Thyatira",     "Paul of Tarsus",    "Open",      "High",   -1),
	("Call Phoebe about Pledge", "Call",        "Follow-up",              "Phoebe of Cenchrea",    "Timothy Judean",    "Open",      "Medium",  3),
	("Challenge Onesiphorus",    "Appointment", "Partnership Challenge",  "Onesiphorus Ephesian",  "Timothy Judean",    "Open",      "Medium",  7),
	("Birthday Note to Gaius",   "Letter",      "Birthday",               "Gaius of Macedonia",    "Barnabas Levi",     "Open",      "Low",     5),
	("Lapsed Follow-up Jason",   "Call",        "Lapsed",                 "Jason of Thessalonica", "Barnabas Levi",     "Open",      "High",   -2),
	("Email Stephanas",          "Email",       "Follow-up",              "Stephanas of Achaia",   "Silas Antiochan",   "Open",      "Medium",  4),
	("Visit Cornelius",          "Visit",       "Follow-up",              "Cornelius Centurion",   "Philip Evangelist", "Open",      "Low",    10),
	("Spring Letter Mailing",    "Letter",      "Other",                  None,                    "Paul of Tarsus",    "Open",      "Medium", 14),
	("Thank Aquila",             "Thank You",   "Thank",                  "Aquila ben Pontus",     "Paul of Tarsus",    "Completed", "High",  -10),
	("Review Mnason Pledge",     "Call",        "Follow-up",              "Mnason of Cyprus",      "Philip Evangelist", "Completed", "Medium", -5),
]

# The people a missionary knows besides supporters, so every Contacts list has someone in it.
# (doctype, missionary, name, type, organization or None, country or None, years old with the birthday
#  this many days from today or None, notes)
_CONTACTS = [
	("Mit Contacts Family",       "Timothy Judean",    "Eunice Judean",            "Parent",            None,                  "Israel",    (60, 9),  "Mother. Prays over every letter he sends."),
	("Mit Contacts Family",       "Timothy Judean",    "Lois Judean",              "Grandparent",       None,                  "Israel",    (82, 34), "Grandmother. Taught him the scriptures as a child."),
	("Mit Contacts Family",       "Barnabas Levi",     "Mary of Jerusalem",        "Sibling",           None,                  "Israel",    None,     "Sister. The church prays at her house."),
	("Mit Contacts Family",       "Barnabas Levi",     "John Mark",                "Other",             None,                  "Israel",    (24, 15), "Nephew. Served on the first journey."),
	("Mit Contacts Friends",      "Paul of Tarsus",    "Luke the Physician",       "Work",              None,                  "Syria",     (50, 21), "Travelling companion and doctor."),
	("Mit Contacts Friends",      "Paul of Tarsus",    "Philemon of Colossae",     "Church",            None,                  None,        None,     "The church meets in his house."),
	("Mit Contacts Friends",      "Timothy Judean",    "Epaphroditus",             "Church",            None,                  "Macedonia", (38, 40), "Brought the gift from Philippi. Was sick nigh unto death."),
	("Mit Contacts Friends",      "Silas Antiochan",   "Judas Barsabas",           "Church",            None,                  "Israel",    None,     "Sent with him from Jerusalem to Antioch."),
	("Mit Contacts Associates",   "Paul of Tarsus",    "James of Jerusalem",       "Pastor",            "Church at Jerusalem", "Israel",    None,     "Agreed that the Gentiles need not keep the law."),
	("Mit Contacts Associates",   "Timothy Judean",    "Titus of Crete",           "Pastor",            None,                  "Greece",    None,     "Setting things in order in Crete."),
	("Mit Contacts Associates",   "Silas Antiochan",   "Apollos of Alexandria",    "Pastor",            "Church at Corinth",   "Greece",    None,     "Mighty in the scriptures."),
	("Mit Contacts Associates",   "Philip Evangelist", "Ananias of Damascus",      "Mentor",            None,                  "Syria",     None,     "Discipled Saul after the Damascus road."),
	("Mit Contacts Business",     "Paul of Tarsus",    "Erastus the Chamberlain",  "Government",        "City of Corinth",     "Greece",    None,     "City treasurer. Helps with permits for meetings."),
	("Mit Contacts Business",     "Barnabas Levi",     "Sergius Paulus",           "Government",        "Proconsul of Cyprus", "Cyprus",    None,     "Believed after hearing the word at Paphos."),
	("Mit Contacts Business",     "Philip Evangelist", "The Treasurer of Candace", "Government",        "Court of Candace",    "Ethiopia",  None,     "Baptized on the desert road to Gaza."),
	("Mit Contacts Outreach",     "Paul of Tarsus",    "Dionysius the Areopagite", "Outreach Event",    None,                  "Greece",    None,     "Believed after the talk on Mars Hill."),
	("Mit Contacts Outreach",     "Paul of Tarsus",    "Damaris of Athens",        "Outreach Event",    None,                  "Greece",    None,     "Believed on Mars Hill with Dionysius."),
	("Mit Contacts Outreach",     "Silas Antiochan",   "The Philippian Jailer",    "Visitation",        None,                  "Macedonia", None,     "Baptized with all his house the same night."),
	("Mit Contacts Partners",     "Paul of Tarsus",    "Church at Philippi",       "Church",            "Church at Philippi",  "Macedonia", None,     "Sent gifts once and again."),
	("Mit Contacts Partners",     "Barnabas Levi",     "Church at Antioch",        "Church",            "Church at Antioch",   "Syria",     None,     "The sending church."),
	("Mit Contacts Partners",     "Timothy Judean",    "Church at Ephesus",        "Church",            "Church at Ephesus",   None,        None,     "Where he serves as pastor."),
	("Mit Contacts Tentmakers",   "Paul of Tarsus",    "Priscilla of Rome",        "Fellow Tentmaker",  "Tentmaking shop",     "Italy",     None,     "Works the shop with Aquila in Corinth."),
	("Mit Contacts Tentmakers",   "Silas Antiochan",   "Simon the Tanner",         "Business Mentor",   "Tannery at Joppa",    "Israel",    None,     "Lodged Peter by the sea side."),
	("Mit Contacts Tentmakers",   "Timothy Judean",    "Tyrannus of Ephesus",      "Network",           "School of Tyrannus",  None,        None,     "Lends his school for daily teaching."),
	("Mit Contacts Missionaries", "Paul of Tarsus",    "Peter of Galilee",         "Instructor",        "Church at Jerusalem", "Israel",    None,     "Gave him the right hand of fellowship."),
	("Mit Contacts Missionaries", "Barnabas Levi",     "Simeon called Niger",      "Fellow Missionary", "Church at Antioch",   "Syria",     None,     "Prayed and laid hands on him when the church sent him out."),
	("Mit Contacts Missionaries", "Silas Antiochan",   "Lucius of Cyrene",         "Former Co-worker",  "Church at Antioch",   "Syria",     None,     "Taught alongside him at Antioch."),
]

# Who introduced each supporter: (supporter, referred by). Both belong to the same missionary.
_REFERRALS = [
	("Aquila ben Pontus", "Lydia of Thyatira"),
	("Onesiphorus Ephesian", "Phoebe of Cenchrea"),
	("Jason of Thessalonica", "Gaius of Macedonia"),
	("Stephanas of Achaia", "Crispus of Corinth"),
	("Mnason of Cyprus", "Cornelius Centurion"),
]

# Dated relative to today so Coming up always has something in each range.
# (supporter, birthday offset in days or None, anniversary offset in days or None)
_OCCASIONS = [
	("Lydia of Thyatira",    2,    None),
	("Gaius of Macedonia",   5,    None),  # matches the "Birthday Note to Gaius" task, so it shows as planned
	("Aquila ben Pontus",    None, 6),
	("Phoebe of Cenchrea",   11,   None),
	("Cornelius Centurion",  None, 19),
	("Crispus of Corinth",   26,   None),
	("Mnason of Cyprus",     None, 48),
]

# (church_name, missionary, day offset, visit_type, status)
_CHURCH_VISITS = [
	("Berea Baptist Church",           "Silas Antiochan", 1,  "Sunday Service",      "Planned"),
	("Philippi Baptist Church",        "Barnabas Levi",   4,  "Furlough Report",     "Planned"),
	("Corinth Baptist Church",         "Silas Antiochan", 12, "Mission Committee",   "Planned"),
	("Ephesus Baptist Church",         "Timothy Judean",  33, "Presentation",        "Planned"),
	("Jerusalem Baptist Church",       "Silas Antiochan", -8, "Meeting with Pastor", "Completed"),
]

# (title, missionary, scheduled day offset)
_EMAIL_CAMPAIGNS = [
	("Christmas Greetings from the Field", "Paul of Tarsus", 9),
]

# (missionary, start offset, end offset)
# (missionary, status, start day offset, end day offset, home base)
_FURLOUGHS = [
	("Paul of Tarsus", "Planned",     52, 230, "Antioch"),
	("Barnabas Levi",  "On Furlough", -60, 120, "Jerusalem"),
]

# (title, missionary, category, status, requested day offset, answered day offset or None, text)
_PRAYER_REQUESTS = [
	("Visa renewal before the new year", "Paul of Tarsus",    "Travel",     "Active",   -12, None,
	 "Pray the residency office approves our renewal before January, so the family can stay through spring."),
	("Open doors in Berea",              "Silas Antiochan",   "Field Work", "Active",    -5, None,
	 "Three families have asked for Bible studies. Pray for wisdom on scheduling and a place to meet."),
	("Recovery after knee surgery",      "Barnabas Levi",     "Health",     "Active",    -2, None,
	 "Pray for healing and patience during home assignment."),
	("Funds for the Macedonia trip",     "Silas Antiochan",   "Support",    "Active",    -1, None,
	 "The team is a third of the way to its goal. Pray for the remaining support to come in."),
	("Safe arrival in Cyprus",           "Barnabas Levi",     "Travel",     "Answered", -40, -31,
	 "Pray for safe travel and that every bag arrives."),
	("A translator in Addis Ababa",      "Philip Evangelist", "Field Work", "Answered", -60, -12,
	 "Pray for a believer fluent in Amharic to help with the new class."),
]


# Prayer teams: (team, missionary, members who are supporters).
_PRAYER_TEAMS = [
	("Corinth prayer team", "Paul of Tarsus", ["Lydia of Thyatira", "Aquila ben Pontus"]),
]

# Prayers logged this week on the wall: (request, hours ago, who prayed or None for a visitor).
_PRAYER_LOGS = [
	("Open doors in Berea",          3,  None),
	("Open doors in Berea",          20, "Lydia of Thyatira"),
	("Open doors in Berea",          50, None),
	("Recovery after knee surgery",  6,  "Gaius of Macedonia"),
	("Recovery after knee surgery",  30, None),
	("Funds for the Macedonia trip", 12, "Aquila ben Pontus"),
]

# Praise reports: (title, missionary, request it answers or None, days ago, shown on the wall, story).
_PRAISE_REPORTS = [
	("Every bag arrived in Salamis", "Barnabas Levi", "Safe arrival in Cyprus", -31, 1,
	 "We landed at Salamis with every bag and the boxes of Bibles. The brothers met us at the harbour."),
	("A translator for the Amharic class", "Philip Evangelist", "A translator in Addis Ababa", -12, 1,
	 "A believer from the treasury of the queen offered to translate. The class starts next week."),
	("A house church in Corinth", "Paul of Tarsus", None, -20, 1,
	 "Justus opened his house next to the synagogue. Crispus and all his house believed, and many of the Corinthians with them."),
]

# A resolved urgent alert: (title, missionary, team, request or None, days ago, message, resolution,
# recipients as (supporter, praying)).
_PRAYER_ALERTS = [
	("Paul and Silas in prison at Philippi", "Paul of Tarsus", "Corinth prayer team", None, -45,
	 "Paul and Silas were beaten and put in the inner prison at Philippi. Pray for their release.",
	 "At midnight an earthquake opened the doors. The jailer and all his house believed and were baptized.",
	 [("Lydia of Thyatira", 1), ("Aquila ben Pontus", 1)]),
]

# Supporters' mailing addresses and how they like to hear from you: (supporter, street, city, country,
# media preference).
_SUPPORTER_ADDRESSES = [
	("Lydia of Thyatira",  "The purple cloth market",   "Thyatira",    "Türkiye", "Paper"),
	("Aquila ben Pontus",  "The tentmakers' street",    "Corinth",     "Greece",  "Both"),
	("Gaius of Macedonia", "By the Egnatian Way",       "Thessalonica","Greece",  "Paper"),
	("Phoebe of Cenchrea", "The harbour church",        "Cenchreae",   "Greece",  "Email"),
]

# Mailing lists: (list, missionary, what it is for, members).
_MAILING_LISTS = [
	("Christmas cards", "Paul of Tarsus", "Everyone who gets a card from Corinth at Christmas.",
	 ["Lydia of Thyatira", "Aquila ben Pontus"]),
]

# Postal mailings, still in draft: (title, missionary, mailing list, what is sent, postage per piece).
_POSTAL_MAILINGS = [
	("Christmas letter from Corinth", "Paul of Tarsus", "Christmas cards", "Card", 1.65),
]

# Thank-yous for the gifts of the last weeks: gifts older than this many days were thanked by card, three
# days after the gift.
_THANKED_AFTER_DAYS = 20

# Prayer commitments: (supporter, missionary, team, frequency, weekday or day of the month).
_PRAYER_COMMITMENTS = [
	("Lydia of Thyatira",  "Paul of Tarsus", "Corinth prayer team", "Weekly",  "Monday"),
	("Aquila ben Pontus",  "Paul of Tarsus", "Corinth prayer team", "Daily",   None),
	("Gaius of Macedonia", "Barnabas Levi",  None,                  "Monthly", 5),
]

# This month's prayer calendar: (missionary, team, intro, days as (day of the month, focus type, focus,
# scripture, details)). Fill from requests then adds the requests shared with the team.
_PRAYER_CALENDARS = [
	("Paul of Tarsus", "Corinth prayer team",
	 "Thank you for praying with us this month. Each day has one thing to bring before the Lord.",
	 [(1,  "City",     "Corinth",                              "Acts 18:9-10", "Many people in this city belong to the Lord."),
	  (2,  "Person",   "Timothy, teaching the church in Ephesus", "1 Timothy 4:12", None),
	  (3,  "Ministry", "Tentmaking with Aquila and Priscilla", "Acts 18:3",    "Work that pays the rent and opens doors."),
	  (4,  "City",     "Ephesus",                              "Acts 19:20",   None),
	  (15, "Person",   "Crispus and his household",            "Acts 18:8",    None),
	  (25, "Other",    "The letters to the churches",          "2 Thessalonians 3:1", None)]),
]


# Published profile pages, so the web app's Missionaries page has people on it.
# (missionary, slug, headline, field summary, bio paragraphs)
_PROFILES = [
	("Paul of Tarsus", "paul-of-tarsus", "Planting churches across Greece",
	 "Paul plants churches in the cities of Greece, teaching in homes and in the marketplace, and trains the men who will lead each church after he moves on.",
	 ["Paul came to Christ on the road to Damascus and has preached Him ever since. He and his team are working through Macedonia and Achaia, a city at a time.",
	  "Pray for open doors, for the new believers in Philippi and Thessalonica, and for the letters he writes to churches he cannot visit."]),
	("Timothy Judean", "timothy-judean", "Pastoring the young church in Ephesus",
	 "Timothy teaches the church in Ephesus, appoints elders, and keeps the doctrine sound in a city full of other voices.",
	 ["Timothy has known the Scriptures from a child, taught by his mother and grandmother. He travelled with Paul before staying on in Ephesus.",
	  "Pray for boldness, for health, and for faithful men who will be able to teach others also."]),
	("Barnabas Levi", "barnabas-levi", "Home on assignment, back to Cyprus in the spring",
	 "Barnabas is home for a season, reporting to the churches that sent him and recovering from surgery before he returns to Cyprus.",
	 ["Barnabas sold his land to give to the church in Jerusalem and has been encouraging believers ever since. He serves in Cyprus, where he was born.",
	  "Pray for a full recovery and for the churches he is visiting while home."]),
	("Silas Antiochan", "silas-antiochan", "Raising support to go to Macedonia",
	 "Silas is on deputation, visiting churches to build the team of partners who will send him to Macedonia.",
	 ["Silas carried the Jerusalem council's letter to Antioch and stayed to teach. He now prepares to take the gospel north into Macedonia.",
	  "Pray for the churches he visits this season and for the support still needed."]),
	("Philip Evangelist", "philip-evangelist", "Teaching new believers in Addis Ababa",
	 "Philip runs Bible classes for new believers in Addis Ababa and travels the roads south to preach in the villages.",
	 ["Philip first went to Ethiopia after meeting a court official on the Gaza road. He has gone back to teach the believers who came to faith there.",
	  "Pray for the translators working beside him and for the village churches."]),
]

# Gift pages, one for each missionary with a profile, and one campaign.
# (missionary, title, slug, goal, allow_recurring)
_GIFT_PAGES = [
	("Paul of Tarsus",    "Support Paul in Greece",           "paul-in-greece",    66000, 1),
	("Timothy Judean",    "Support Timothy in Ephesus",       "timothy-ephesus",   50400, 1),
	("Barnabas Levi",     "Barnabas's return to Cyprus",      "barnabas-cyprus",   12000, 0),
	("Silas Antiochan",   "Send Silas to Macedonia",          "send-silas",        60000, 1),
	("Philip Evangelist", "Bible classes in Addis Ababa",     "addis-classes",      8000, 1),
]

_CAMPAIGNS = [
	# (name, missionary, type, goal, end offset in days, description)
	("A Bible for every new believer", "Philip Evangelist", "Special Project", 5000, 45, "<p>A Bible in Amharic for each new believer in Meroe.</p>"),
	("A meeting place in Corinth",     "Paul of Tarsus",    "Matching",        10000, 60, "<p>Rent and benches for a meeting place near the harbor.</p>"),
	("Run for the Ephesus school",     "Timothy Judean",    "Peer-to-Peer",    2000, 50, "<p>Friends of the evening school run, walk and bake to pay for its books.</p>"),
]

# Gifts given through the gift pages, so their progress bars move.
# (gift page slug, supporter, amount, day offset, campaign or None)
_PAGE_GIFTS = [
	("paul-in-greece",   "Lydia of Thyatira",     500, -20, None),
	("paul-in-greece",   "Aquila ben Pontus",    1200,  -8, None),
	("timothy-ephesus",  "Phoebe of Cenchrea",    250, -12, None),
	("barnabas-cyprus",  "Gaius of Macedonia",   2000, -30, None),
	("barnabas-cyprus",  "Jason of Thessalonica", 750,  -4, None),
	("send-silas",       "Crispus of Corinth",   1500, -15, None),
	("send-silas",       "Stephanas of Achaia",   300,  -2, None),
	("addis-classes",    "Cornelius Centurion",  1000, -10, "A Bible for every new believer"),
	("addis-classes",    "Mnason of Cyprus",      400,  -6, "A Bible for every new believer"),
	("paul-in-greece",   "Phoebe of Cenchrea",    600,  -3, "A meeting place in Corinth"),
]

# Where the sample churches meet, so the Church Directory map has pins: (church, lat, lng)
_CHURCH_PINS = [
	("First Baptist Church of Antioch", 36.2021, 36.1606),
	("Jerusalem Baptist Church",        31.7683, 35.2137),
	("Ephesus Baptist Church",          37.9411, 27.3419),
	("Berea Baptist Church",            40.5240, 22.2020),
	("Philippi Baptist Church",         41.0130, 24.2860),
	("Corinth Baptist Church",          37.9386, 22.9322),
	("Amphipolis Baptist Church",       40.8217, 23.8461),
]

# --- Deputation ---------------------------------------------------------------------------------
# Silas is on deputation, so most of the deputation records are his.

# Places a church offers a visiting missionary: (church, accommodation type, beds, notes)
_ACCOMMODATIONS = [
	("Amphipolis Baptist Church", "Prophet's Chamber", 2, "A room over the fellowship hall, a day's walk from Philippi."),
	("Berea Baptist Church",      "RV Space",          0, "Electric and water by the parsonage."),
]

# Churches a missionary has asked for a visit:
# (church, missionary, status, first contacted offset, next follow-up offset or None,
#  contact name, role, how, requested date offset or None, visit to link (visit_type) or None)
_MEETING_REQUESTS = [
	("Philippi Baptist Church", "Silas Antiochan", "Awaiting Reply", -10, -1,   "Lydia",    "Pastor",            "Email",   26,   None),
	("Ephesus Baptist Church",  "Silas Antiochan", "Accepted",       -6,  None, "Tychicus", "Missions Chairman", "Phone",   19,   None),
	("Corinth Baptist Church",  "Silas Antiochan", "Booked",         -21, None, "Apollos",  "Pastor",            "Letter",  12,   "Mission Committee"),
	("Ephesus Baptist Church",  "Barnabas Levi",   "Contacted",      -2,  3,    "Tychicus", "Missions Chairman", "Email",   None, None),
]

# Notes of conversations: (church, missionary, day offset, summary, how, contact, role, next step, next step offset)
_CONTACT_LOGS = [
	("Philippi Baptist Church",  "Silas Antiochan", -10, "Emailed asking for a Sunday in the new year", "Email",     "Lydia",    "Pastor",
	 "Call if no reply by Friday", -1),
	("Ephesus Baptist Church",   "Silas Antiochan", -3,  "Missions chairman said yes to a Sunday evening", "Phone", "Tychicus", "Missions Chairman",
	 "Send the prayer card and a short bio", 2),
	("Jerusalem Baptist Church", "Silas Antiochan", -8,  "Met Pastor James; the church votes on new support in January", "In Person", "James", "Pastor",
	 "Write after the January business meeting", 40),
]

# Prayer cards and the like: (missionary, name, type, received, reorder when down to, cost each)
_MATERIALS = [
	("Silas Antiochan", "Macedonian Call prayer card", "Prayer Card",   500, 100, 0.18),
	("Silas Antiochan", "Come Over and Help Us DVD",   "DVD",           25,  5,   2.40),
	("Silas Antiochan", "Tabletop display board",      "Display Board", 1,   0,   145.00),
]

# What the completed visit to Jerusalem handed out: (material, quantity)
_JERUSALEM_HANDOUTS = [
	("Macedonian Call prayer card", 40),
	("Come Over and Help Us DVD", 25),
]

# Supporters who give through a church, so a support goal has church pledges to count:
# (supporter, missionary, church, monthly amount, frequency, status)
_CHURCH_PLEDGES = [
	("Antioch Missions Committee", "Silas Antiochan", "First Baptist Church of Antioch", 500, "Monthly",   "Giving"),
	("Berea Missions Fund",        "Silas Antiochan", "Berea Baptist Church",            450, "Quarterly", "Promised"),
]

# (church, missionary, type, amount, received offset, how, received by, thank-you sent,
#  visit to link (visit_type) or None, supporter whose pledge it led to or None)
_LOVE_OFFERINGS = [
	("Jerusalem Baptist Church",        "Silas Antiochan", "Love Offering", 350, -8,  "Check",         "Missionary",    0,
	 "Meeting with Pastor", None),
	("First Baptist Church of Antioch", "Silas Antiochan", "Honorarium",    200, -30, "Bank Transfer", "Missionary",    1,
	 None, "Antioch Missions Committee"),
	("Philippi Baptist Church",         "Barnabas Levi",   "Love Offering", 150, -40, "Check",         "Sending Board", 1,
	 None, None),
]

# (missionary, type, day offset, from, to, miles, rate per mile, amount, visit church, reimbursed by)
_TRAVEL = [
	("Silas Antiochan", "Mileage", -8, "Antioch",   "Jerusalem", 84,   0.70, None,  "Jerusalem Baptist Church", None),
	("Silas Antiochan", "Lodging", -8, None,        "Jerusalem", None, None, 89.00, "Jerusalem Baptist Church", None),
	("Silas Antiochan", "Meals",   -8, None,        "Jerusalem", None, None, 24.50, "Jerusalem Baptist Church", "Jerusalem Baptist Church"),
	("Silas Antiochan", "Fuel",    -2, "Jerusalem", "Berea",     None, None, 61.30, None,                       None),
]

# (conference, church, missionary, status, start offset, days, apply-by offset or None, contact, role, theme)
_CONFERENCES = [
	("Ephesus Missions Conference", "Ephesus Baptist Church",          "Silas Antiochan", "Applied",     60,  4, 10,   "Tychicus", "Missions Chairman",
	 "Into All the World"),
	("Antioch Sending Conference",  "First Baptist Church of Antioch", "Silas Antiochan", "Considering", 120, 3, 12,   "Barnabas", "Pastor",
	 "Separate Me Barnabas and Saul"),
	("Jerusalem Mission Week",      "Jerusalem Baptist Church",        "Barnabas Levi",   "Confirmed",   40,  5, None, "James",    "Pastor",
	 "Unto the Uttermost Part"),
]

# A trip's churches in order: (route, missionary, status, start offset, end offset,
#  stops as (church, day offset, purpose, visit to link (visit_type) or None))
_ROUTES = [
	("Macedonia and Achaia", "Silas Antiochan", "Planning", 1, 14, [
		("Berea Baptist Church",    1,  "Visit", "Sunday Service"),
		("Philippi Baptist Church", 5,  "Visit", None),
		("Corinth Baptist Church",  12, "Visit", "Mission Committee"),
	]),
]

# (missionary, goal, monthly goal, reach-by offset)
_SUPPORT_GOALS = [
	("Silas Antiochan", "Full support for Macedonia", 5000, 180),
]

# Sample missionary requests to show on the public Prayer Wall, and how often each was prayed
# for. "Visa renewal before the new year" stays off the wall, as a request a missionary keeps
# to their team.
_WALL = {
	"Open doors in Berea":          14,
	"Recovery after knee surgery":  27,
	"Funds for the Macedonia trip":  8,
	"Safe arrival in Cyprus":       19,
	"A translator in Addis Ababa":  33,
}

# Requests sent by visitors from the Prayer Wall.
# (title, category, first name or None, status, wall status, prayed, asked offset, answered offset, text)
_VISITOR_PRAYERS = [
	("My mother's surgery on Thursday", "Health", "Ruth", "Active", "Shown", 23, -3, None,
	 "Pray for steady hands for the surgeons, and for peace for our family while we wait."),
	("Work before the rent is due", "Personal", "Andrew", "Active", "Shown", 9, -6, None,
	 "I lost my job last month. Pray that the Lord would provide, and that I would trust Him in the waiting."),
	("Our son has walked away from the faith", "Family", None, "Active", "Shown", 31, -9, None,
	 "He was raised in church and has turned from it. Pray that he would come home."),
	("A church home after our move", "Personal", "Priscilla", "Answered", "Shown", 12, -50, -20,
	 "We moved across the country and knew no one. We found a church that welcomed us the first Sunday."),
	("Wisdom about a call to the field", "Personal", "Stephen", "Active", "Waiting for review", 0, -1, None,
	 "My wife and I believe God may be calling us overseas. Pray for wisdom and for the right next step."),
]

# Free resources for missionaries on the Marketplace. The last waits for review, as a post
# from a visitor would. Example contact details only.
# (title, type, offered by, city, state, country, schedule, contact name, email, phone, website, status, description)
_LISTINGS = [
	("Furnished furlough house", "Housing", "Grace Baptist Church", "Springfield", "Missouri", "United States",
	 "Stays of one to six months, booked a season ahead", "Church office", "office@example.org", "555-0142", None, "Active",
	 "A three-bedroom house beside the church, furnished, with utilities paid. Free to missionary families on furlough or home assignment."),
	("A minivan to borrow on deputation", "Vehicle", "The Harmon family", "Greenville", "South Carolina", "United States",
	 "Up to three months at a time", "Dan Harmon", "harmons@example.org", None, None, "Active",
	 "A seven-seat minivan, insured for any licensed driver. Bring it back with a full tank."),
	("Free dental care for missionary families", "Medical Care", "Bright Smile Dental", "Lancaster", "Pennsylvania", "United States",
	 "Weekdays, by appointment", "Front desk", None, "555-0187", "https://example.org/dental", "Active",
	 "Cleanings, exams, fillings and X-rays at no charge for missionaries and their children while they are home."),
	("A week's rest at Pine Hollow", "Retreat", "Pine Hollow Camp", "Asheville", "North Carolina", "United States",
	 "May to September", "Martha Lane", "rest@example.org", None, None, "Active",
	 "A private cabin for a week, meals included, for missionary couples who need rest. Nothing is asked of you."),
	("Counseling for returning missionaries", "Counseling", "Harbor Counseling", "Denver", "Colorado", "United States",
	 "Online or in person", None, "care@example.org", None, "https://example.org/harbor", "Active",
	 "Up to eight sessions free for missionaries and their children adjusting to life at home or getting ready to go back."),
	("Discipleship books for the field", "Books and Media", "Berean Press", "Nashville", "Tennessee", "United States",
	 "Shipped anywhere", "Orders desk", "books@example.org", None, None, "Active",
	 "Print and digital copies of our discipleship course in English and Spanish, free for use on the field."),
	("Winter coats for a family of four", "Supplies", "Lois Carter", "Columbus", "Ohio", "United States",
	 "Any time this winter", "Lois Carter", "lois@example.org", None, None, "Pending Review",
	 "Two adult and two children's coats, with boots, for a family home from a warm field."),
]


# Marketplace records: (doctype, the field that tells records apart, rows). Links name a sample missionary,
# church, provider, listing, good, event or need by its title. A whole number in a date field is days from
# today. A rating is stars out of 5.
_MARKETPLACE_RECORDS = [
	("Mit Marketplace Provider", "provider_name", [
		{"provider_name": "Grace Baptist Church", "provider_type": "Church", "contact_name": "Church office", "email": "office@example.org", "phone": "555-0142", "country": "United States", "state_province": "Missouri", "city": "Springfield", "description": "A furlough house, a pantry and a dinner each spring for missionaries."},
		{"provider_name": "The Harmon family", "provider_type": "Person", "contact_name": "Dan Harmon", "email": "harmons@example.org", "country": "United States", "state_province": "South Carolina", "city": "Greenville"},
		{"provider_name": "Pine Hollow Camp", "provider_type": "Business", "contact_name": "Martha Lane", "email": "rest@example.org", "country": "United States", "state_province": "North Carolina", "city": "Asheville"},
		{"provider_name": "Berean Press", "provider_type": "Business", "contact_name": "Orders desk", "email": "books@example.org", "country": "United States", "state_province": "Tennessee", "city": "Nashville"},
	]),
	("Mit Marketplace Good", "item_name", [
		{"item_name": "Children's Bibles in Spanish", "category": "Books", "quantity": 20, "condition": "New", "status": "Available", "provider": "Berean Press", "country": "United States", "pickup": "Shipped anywhere"},
		{"item_name": "Folding crib", "category": "Household", "quantity": 1, "condition": "Like New", "status": "Available", "provider": "The Harmon family", "country": "United States", "state_province": "South Carolina", "city": "Greenville", "pickup": "Collect from the Harmons' home"},
	]),
	("Mit Marketplace Event", "event_name", [
		{"event_name": "Missionary appreciation dinner", "event_type": "Dinner", "provider": "Grace Baptist Church", "status": "Open", "start_date": 20, "place": "Fellowship hall", "country": "United States", "city": "Springfield", "capacity": 40},
		{"event_name": "Couples' retreat at Pine Hollow", "event_type": "Retreat", "provider": "Pine Hollow Camp", "status": "Open", "start_date": 60, "end_date": 62, "place": "Pine Hollow Camp", "country": "United States", "city": "Asheville", "capacity": 10},
	]),
	("Mit Marketplace Volunteer", "volunteer_name", [
		{"volunteer_name": "Dan Harmon", "skill": "Repairs", "provider": "The Harmon family", "area_served": "Greenville, South Carolina", "availability": "Saturdays", "email": "harmons@example.org"},
		{"volunteer_name": "Ruth Ellis", "skill": "Childcare", "church": "First Baptist Church of Antioch", "area_served": "Antioch", "availability": "Weekday evenings"},
	]),
	("Mit Marketplace Need", "need_title", [
		{"missionary": "Barnabas Levi",  "need_title": "A car in Jerusalem for the summer", "need_type": "Vehicle", "status": "Open", "from_date": 0, "to_date": 90, "country": "Israel", "city": "Jerusalem", "description": "For visiting churches while home."},
		{"missionary": "Paul of Tarsus", "need_title": "Housing near Antioch for the furlough", "need_type": "Housing", "status": "Open", "from_date": 52, "to_date": 230, "country": "Syria", "city": "Antioch"},
	]),
	("Mit Marketplace Response", "offered_by", [
		{"need": "Housing near Antioch for the furlough", "offered_by": "First Baptist Church of Antioch", "status": "Offered", "offer": "Our mission apartment is free from the spring."},
		{"need": "A car in Jerusalem for the summer", "offered_by": "Mnason of Cyprus", "status": "Accepted", "offer": "My second car, for as long as you need it."},
	]),
	("Mit Marketplace Request", "message", [
		{"missionary": "Paul of Tarsus",  "request_for": "Listing", "listing": "Furnished furlough house", "status": "Requested", "from_date": 52, "to_date": 140, "people": 1, "message": "For the first months of my furlough."},
		{"missionary": "Silas Antiochan", "request_for": "Event", "event": "Missionary appreciation dinner", "status": "Approved", "people": 2, "message": "My wife and I would be glad to come."},
		{"missionary": "Barnabas Levi",   "request_for": "Good", "good": "Children's Bibles in Spanish", "status": "Requested", "people": 1, "message": "Ten would serve the children's class."},
	]),
	("Mit Marketplace Review", "comments", [
		{"missionary": "Silas Antiochan", "listing": "A week's rest at Pine Hollow", "rating": 5, "would_recommend": 1, "used_on": -200, "comments": "Quiet, warm and generous. We came home rested."},
		{"missionary": "Paul of Tarsus",  "listing": "Free dental care for missionary families", "rating": 4, "would_recommend": 1, "used_on": -400, "comments": "Booked a month ahead, but kind and thorough."},
	]),
	("Mit Marketplace Flag", "details", [
		{"listing": "Discipleship books for the field", "reason": "Wrong Details", "status": "Open", "details": "The phone number is out of date."},
	]),
	("Mit Marketplace Voucher", "code", [
		{"kind": "Groceries", "value": 100, "currency": "USD", "provider": "Grace Baptist Church", "missionary": "Barnabas Levi", "given_on": -10, "expires_on": 80, "code": "GRACE-0100"},
		{"kind": "Fuel", "value": 50, "currency": "USD", "provider": "The Harmon family", "expires_on": 120, "code": "FUEL-0050"},
	]),
	("Mit Marketplace Loan", "item_name", [
		{"item_name": "Minivan for a deputation tour", "kind": "Vehicle",   "provider": "The Harmon family",    "listing": "A minivan to borrow on deputation", "missionary": "Silas Antiochan", "status": "Out",      "out_on": -20, "due_on": -3, "condition_out": "Full tank, 84,000 miles.", "handover": "Collect from and return to the Harmons' driveway."},
		{"item_name": "Projector and screen",          "kind": "Equipment", "provider": "Grace Baptist Church", "missionary": "Barnabas Levi",   "status": "Out",      "out_on": -6,  "due_on": 24, "handover": "From the church office, weekdays 9 to 4."},
		{"item_name": "Pack and play crib",            "kind": "Baby Gear", "provider": "The Harmon family",    "missionary": "Paul of Tarsus",  "status": "Returned", "out_on": -90, "due_on": -30, "returned_on": -32, "condition_back": "Clean and complete."},
	]),
	("Mit Marketplace Classified", "classified_title", [
		{"missionary": "Paul of Tarsus",  "classified_title": "Washing machine, 220 V", "kind": "For Sale", "price": 150, "currency": "USD", "status": "Available", "country": "Greece", "city": "Corinth", "description": "Five years old and working well. Yours when I leave for furlough."},
		{"missionary": "Silas Antiochan", "classified_title": "Greek grammar books", "kind": "Give Away", "status": "Available", "country": "Greece", "city": "Berea"},
	]),
	("Mit Marketplace Wish List", "wish_list_title", [
		{"missionary": "Barnabas Levi", "wish_list_title": "For the Cyprus term", "status": "Active", "items": [
			{"item": "Projector for Bible studies", "quantity": 1, "priority": "High"},
			{"item": "Greek children's Bibles", "quantity": 30, "priority": "Medium", "is_given": 1, "given_by": "Gaius of Macedonia"},
			{"item": "Water filter", "quantity": 2, "priority": "High"},
		]},
	]),
	("Mit Marketplace Alert", "alert_name", [
		{"missionary": "Paul of Tarsus",  "alert_name": "Furlough housing in Missouri", "listing_type": "Housing", "country": "United States", "state_province": "Missouri"},
		{"missionary": "Silas Antiochan", "alert_name": "Retreats", "listing_type": "Retreat"},
	]),
]

# A test login for one sample missionary, with the email as the password, to see the desk as a
# Missionary sees it. Load the sample data only on a test site.
# Missionary logins: Paul is on the field and Silas is on deputation. Silas's Directory Access Request
# is approved, so his login opens the church map.
_MISSIONARY_LOGINS = [
	{"missionary": "Paul of Tarsus",  "email": "paul@example.com",  "first_name": "Paul",  "last_name": "of Tarsus"},
	{"missionary": "Silas Antiochan", "email": "silas@example.com", "first_name": "Silas", "last_name": "Antiochan", "directory_access": "Approved"},
]

# The Missionary module's own lists: (doctype, the field that tells records apart, rows). A whole number
# in a date field is a day offset from today, so the expiry warnings always have something to show.
# Training institutions: (name, type, country, city, languages taught).
_TRAINING_INSTITUTIONS = [
	("School of Gamaliel",                "Seminary",                   "Israel",  "Jerusalem", None),
	("School of Tyrannus",                "Bible College",              "Türkiye", "Ephesus",   None),
	("Antioch Missionary Training Center", "Missionary Training Center", "Syria",   "Antioch",   None),
	("Berea Greek Language School",       "Language School",            "Greece",  "Berea",     "Greek"),
	("Meroe Language School",             "Language School",            "Sudan",   "Meroe",     "Ge'ez\nArabic"),
]

# Member care providers: (name, type, specialty, country, city, serves remotely, discount details).
_MEMBER_CARE = [
	("Luke the Physician",   "Doctor",        "Family medicine",               "Greece",  "Philippi",  1, "No charge for missionaries on the field."),
	("Zenas the Lawyer",     "Lawyer",        "Visas and residence permits",   "Greece",  "Heraklion", 1, "Half fee for visa work."),
	("Erastus of Corinth",   "Accountant",    "Missionary taxes and support",  "Greece",  "Corinth",   1, "Free first year of tax filing."),
	("Onesiphorus Care",     "Counselor",     "Rest and refreshment",          "Türkiye", "Ephesus",   1, None),
	("Tychicus Travel",      "Travel Agent",  "Missionary airfares",           "Türkiye", "Ephesus",   0, "Waived booking fees."),
]

# Missionary teams: (team, status, leader, country, city, formed on, purpose, members). Each member is
# (missionary, role, joined on, left on). A whole number is a day offset from today.
# Tentmakers: Aquila and Priscilla made tents at Corinth, and Paul worked with them (Acts 18:3). Paul's
# Tentmaker record links to his Missionary record. A whole number in a date field is a day offset.
_TENTMAKERS = [
	{"tentmaker_name": "Aquila of Pontus",     "trade": "Tentmaker",      "employer": "Aquila and Priscilla Tents", "field_country": "Greece", "city": "Corinth", "home_country": "Italy", "visa_type": "Business visa", "visa_expiry_date": 200},
	{"tentmaker_name": "Priscilla of Corinth", "trade": "Weaving teacher", "employer": "Corinth Weavers' Guild",     "field_country": "Greece", "city": "Corinth", "home_country": "Italy", "visa_type": "Work permit",   "visa_expiry_date": 75},
	{"tentmaker_name": "Paul of Tarsus",       "trade": "Tentmaker",      "employer": "Aquila and Priscilla Tents", "field_country": "Greece", "city": "Corinth", "missionary": "Paul of Tarsus"},
]

# Tentmaker jobs: (tentmaker, job, type, status, employer, country, city, start, end, hours a week, gives a visa).
_TENTMAKER_JOBS = [
	("Aquila of Pontus",     "Tent and awning maker",        "Business",   "Active",  "Aquila and Priscilla Tents", "Greece",  "Corinth", -700, None, 40, 1),
	("Aquila of Pontus",     "Market stall at Ephesus",      "Business",   "Seeking", None,                         "Türkiye", "Ephesus", None, None, 15, 0),
	("Priscilla of Corinth", "Weaving teacher at the guild", "Teaching",   "Active",  "Corinth Weavers' Guild",     "Greece",  "Corinth", -300, 60,   12, 1),
	("Paul of Tarsus",       "Tentmaking with Aquila",       "Employment", "Active",  "Aquila and Priscilla Tents", "Greece",  "Corinth", -600, None, 20, 0),
]

# Tentmaker skills: (tentmaker, skill, category, proficiency, offered as a service).
_TENTMAKER_SKILLS = [
	("Aquila of Pontus",     "Tent making",             "Trade",    "Expert",   1),
	("Aquila of Pontus",     "Leatherwork",             "Trade",    "Advanced", 1),
	("Priscilla of Corinth", "Teaching the scriptures", "Teaching", "Expert",   0),
	("Priscilla of Corinth", "Greek",                   "Language", "Expert",   0),
	("Paul of Tarsus",       "Tent making",             "Trade",    "Advanced", 0),
]

# Tentmaker records: (doctype, the field that tells a tentmaker's records apart, rows). A job, skill,
# company, contract or resume is named by its title and looked up among that tentmaker's records. A whole
# number in a date field is days from today.
_TENTMAKER_RECORDS = [
	("Mit Tentmaker Company", "company_name", [
		{"tentmaker": "Aquila of Pontus", "company_name": "Aquila and Priscilla Tents", "legal_form": "Limited Company", "country": "Greece", "city": "Corinth", "status": "Trading", "registered_on": -900, "registration_number": "COR-1851", "gives_visa": 1, "ownership": 50, "employees": 4, "local_partners": "Priscilla, his wife", "what_it_does": "Makes tents, awnings and leather goods for the market.", "kingdom_purpose": "Work for Paul and new believers, and a shop where people stop to talk."},
		{"tentmaker": "Aquila of Pontus", "company_name": "Ephesus market stall", "legal_form": "Sole Trader", "country": "Türkiye", "city": "Ephesus", "status": "Planning"},
	]),
	("Mit Tentmaker Resume", "resume_name", [
		{"tentmaker": "Aquila of Pontus", "resume_name": "Market work in Ephesus", "status": "Current", "for_country": "Türkiye", "is_closed_country_safe": 1, "blocks": [
			{"block_type": "Heading", "heading": "Aquila of Pontus, tent and awning maker"},
			{"block_type": "Text", "content": "<p><b>Owner, Aquila and Priscilla Tents, Corinth.</b> Tents, awnings and leather goods for the market, with four workers.</p><p><b>Tentmaker, Rome.</b> Ten years at the trade before moving to Greece.</p>"},
			{"block_type": "Text", "content": "<p>Skills: tent making, leatherwork, running a shop. Languages: Greek and Latin.</p>"},
		]},
		{"tentmaker": "Priscilla of Corinth", "resume_name": "Teaching weaving", "status": "Current", "for_country": "Greece", "blocks": [
			{"block_type": "Heading", "heading": "Priscilla of Corinth, weaving teacher"},
			{"block_type": "Text", "content": "<p>Master weaver's certificate, Weavers of Rome. Teacher at the Corinth Weavers' Guild.</p>"},
		]},
	]),
	("Mit Tentmaker Job Application", "position", [
		{"tentmaker": "Aquila of Pontus",     "position": "Stall holder", "employer": "Ephesus Market Board", "country": "Türkiye", "city": "Ephesus", "status": "Applied", "applied_on": -20, "answer_by_date": 10, "would_give_visa": 1, "resume": "Market work in Ephesus"},
		{"tentmaker": "Priscilla of Corinth", "position": "Weaving teacher", "employer": "Corinth Weavers' Guild", "country": "Greece", "city": "Corinth", "status": "Accepted", "applied_on": -330, "answer_by_date": -310, "would_give_visa": 1, "job": "Weaving teacher at the guild"},
	]),
	("Mit Tentmaker Work Permit", "permit_number", [
		{"tentmaker": "Aquila of Pontus",     "permit_type": "Business Visa", "country": "Greece", "permit_number": "GR-BV-2201", "status": "Active", "issued_on": -500, "expiry_date": 200, "company": "Aquila and Priscilla Tents"},
		{"tentmaker": "Priscilla of Corinth", "permit_type": "Work Permit",   "country": "Greece", "permit_number": "GR-WP-7730", "status": "Active", "issued_on": -290, "expiry_date": 75, "renew_by_date": -5, "job": "Weaving teacher at the guild", "sponsor": "Corinth Weavers' Guild"},
	]),
	("Mit Tentmaker Credential", "credential_name", [
		{"tentmaker": "Aquila of Pontus",     "credential_name": "Tentmakers' guild membership", "credential_type": "Membership", "issued_by": "Guild of Corinth", "status": "Active", "issued_on": -800, "expiry_date": 300, "country": "Greece", "is_recognised": 1, "skill": "Tent making"},
		{"tentmaker": "Priscilla of Corinth", "credential_name": "Master weaver's certificate",  "credential_type": "Certificate", "issued_by": "Weavers of Rome", "status": "Active", "issued_on": -2000, "expiry_date": 80, "country": "Greece", "is_recognised": 1},
	]),
	("Mit Tentmaker Contract", "client_name", [
		{"tentmaker": "Aquila of Pontus", "client_name": "Erastus, city treasurer", "service": "Awnings for the market", "skill": "Tent making", "company": "Aquila and Priscilla Tents", "status": "Active", "start_date": -60, "end_date": 30, "rate": 300, "rate_unit": "Project", "currency": "USD"},
		{"tentmaker": "Aquila of Pontus", "client_name": "Synagogue of Corinth", "service": "Repair of the meeting tent", "skill": "Leatherwork", "status": "Completed", "start_date": -200, "end_date": -180, "rate": 15, "rate_unit": "Hour", "currency": "USD"},
	]),
	("Mit Tentmaker Income", "description", [
		{"tentmaker": "Aquila of Pontus",     "description": "Awnings for the market, first half", "income_date": -30, "source_type": "Contract", "contract": "Erastus, city treasurer", "amount": 150, "currency": "USD"},
		{"tentmaker": "Aquila of Pontus",     "description": "Tent sales, last month", "income_date": -20, "source_type": "Company", "company": "Aquila and Priscilla Tents", "amount": 1200, "currency": "USD"},
		{"tentmaker": "Priscilla of Corinth", "description": "Guild salary, last month", "income_date": -18, "source_type": "Job", "job": "Weaving teacher at the guild", "amount": 800, "currency": "USD", "tax_withheld": 120},
	]),
	("Mit Tentmaker Tax Filing", "tax_year", [
		{"tentmaker": "Aquila of Pontus", "country": "Greece", "tax_year": "2026", "status": "Gathering", "due_date": 25, "preparer": "Erastus of Corinth", "care_provider": "Erastus of Corinth"},
		{"tentmaker": "Aquila of Pontus", "country": "Italy",  "tax_year": "2025", "status": "Filed", "due_date": -220, "filed_on": -230, "amount_owed": 0, "currency": "USD"},
	]),
	("Mit Tentmaker Security Plan", "plan_name", [
		{"tentmaker": "Aquila of Pontus", "plan_name": "Corinth", "country": "Greece", "risk_level": "Low", "status": "Active", "reviewed_on": -100, "next_review_date": 265, "public_identity": "We make and sell tents and awnings.", "safe_channels": "Letters carried by friends", "emergency_contact": "Gaius", "check_in": "Weekly"},
		{"tentmaker": "Aquila of Pontus", "plan_name": "Ephesus", "country": "Türkiye", "risk_level": "Medium", "status": "Draft", "public_identity": "We run a stall in the market.", "words_to_avoid": "Church, mission, convert", "check_in": "Daily"},
	]),
	# Weeks of hours, each found by its notes: Aquila logged the last three weeks, Priscilla not last week.
	("Mit Tentmaker Time Log", "notes", [
		{"tentmaker": "Aquila of Pontus",     "week_start_date": -7,  "job": "Tent and awning maker", "job_hours": 38, "ministry_hours": 12, "language_hours": 3, "other_hours": 2, "notes": "Awnings for the market; the church met twice in our house."},
		{"tentmaker": "Aquila of Pontus",     "week_start_date": -14, "job": "Tent and awning maker", "job_hours": 42, "ministry_hours": 9,  "language_hours": 4, "notes": "A busy week at the shop; one new man came to the study."},
		{"tentmaker": "Aquila of Pontus",     "week_start_date": -21, "job": "Tent and awning maker", "job_hours": 35, "ministry_hours": 14, "language_hours": 2, "other_hours": 4, "notes": "Wrote the autumn report."},
		{"tentmaker": "Priscilla of Corinth", "week_start_date": -21, "job": "Weaving teacher at the guild", "job_hours": 30, "ministry_hours": 10, "language_hours": 5, "notes": "Guild classes, and the women's study on the first day."},
	]),
	("Mit Tentmaker Report", "report_name", [
		{"tentmaker": "Aquila of Pontus", "report_name": "Autumn at the tent shop", "period": "Quarterly", "status": "Draft", "report_date": -3, "sent_to": "First Baptist Church of Antioch", "blocks": [
			{"block_type": "Heading", "heading": "The shop and the church in our house"},
			{"block_type": "Text", "content": "<p>Four now work in the shop. The church meets in our house each first day.</p>"},
			{"block_type": "Prayer Requests", "items": "The stall in Ephesus\nStephanas and his household\nThe renewal of our visa"},
		]},
	]),
]

_TENTMAKER_LOGIN = {"tentmaker": "Aquila of Pontus", "email": "aquila@example.com", "first_name": "Aquila", "last_name": "of Pontus"}

_TEAMS = [
	("Macedonia Team", "Active", "Paul of Tarsus", "Greece", "Philippi", -400,
	 "Plant churches in the cities of Macedonia and Achaia.",
	 [("Silas Antiochan", "Member", -400, None), ("Timothy Judean", "Member", -300, None)]),
	("Cyprus Team", "Active", "Barnabas Levi", "Cyprus", "Salamis", -3650,
	 "Preach the word in the synagogues of Cyprus.",
	 [("Paul of Tarsus", "Member", -3650, -3400)]),
]

_MISSIONARY_RECORDS = [
	("Mit Missionary Document", "document_number", [
		{"missionary": "Paul of Tarsus",    "document_type": "Passport",               "document_number": "TRS-0001", "country": "Türkiye",  "issue_date": -1800, "expiry_date": 60},
		{"missionary": "Paul of Tarsus",    "document_type": "Visa",                   "document_number": "GRC-5110", "country": "Greece",   "issue_date": -330,  "expiry_date": 400},
		{"missionary": "Paul of Tarsus",    "document_type": "Ordination Certificate", "document_number": "ANT-1302", "country": "Syria",    "issue_date": -3000},
		{"missionary": "Timothy Judean",    "document_type": "Passport",               "document_number": "LYS-1601", "country": "Türkiye",  "issue_date": -900,  "expiry_date": 900},
		{"missionary": "Timothy Judean",    "document_type": "Residence Permit",       "document_number": "GRC-1702", "country": "Greece",   "issue_date": -320,  "expiry_date": 45},
		{"missionary": "Barnabas Levi",     "document_type": "Passport",               "document_number": "CYP-0436", "country": "Cyprus",   "issue_date": -600,  "expiry_date": 1200},
		{"missionary": "Philip Evangelist", "document_type": "Work Permit",            "document_number": "ETH-0826", "country": "Ethiopia", "issue_date": -375,  "expiry_date": -10},
	]),
	("Mit Missionary Field Report", "title", [
		{"missionary": "Paul of Tarsus",    "title": "Report from Corinth",       "period": "Monthly",   "status": "Sent",  "report_date": -40, "sent_to": "First Baptist Church of Antioch", "salvations": 12, "baptisms": 9, "services_held": 26, "bible_studies": 18, "people_discipled": 7, "churches_planted": 1, "summary": "<p>Crispus, the chief ruler of the synagogue, believed on the Lord with all his house.</p>", "prayer_needs": "Pray that we may be delivered from unreasonable and wicked men."},
		{"missionary": "Paul of Tarsus",    "title": "Report from Ephesus",       "period": "Monthly",   "status": "Draft", "report_date": -5,  "sent_to": "First Baptist Church of Antioch", "salvations": 8,  "baptisms": 12, "services_held": 30, "bible_studies": 24, "people_discipled": 12, "summary": "<p>Disputing daily in the school of one Tyrannus.</p>"},
		{"missionary": "Timothy Judean",    "title": "First quarter at Ephesus",  "period": "Quarterly", "status": "Sent",  "report_date": -20, "sent_to": "Ephesus Baptist Church",          "salvations": 5,  "baptisms": 4, "services_held": 36, "bible_studies": 20, "people_discipled": 9, "prayer_needs": "Pray that no man despise my youth."},
		{"missionary": "Philip Evangelist", "title": "Report from the Gaza road", "period": "Monthly",   "status": "Sent",  "report_date": -60, "sent_to": "Jerusalem Baptist Church",        "salvations": 1,  "baptisms": 1, "services_held": 4,  "summary": "<p>An eunuch of great authority under Candace believed, and went on his way rejoicing.</p>"},
	]),
	("Mit Missionary Deployment", "start_date", [
		{"missionary": "Paul of Tarsus",    "field_country": "Cyprus",   "city": "Paphos",   "role": "Church Planter", "status": "Completed", "start_date": -3650, "end_date": -3400},
		{"missionary": "Paul of Tarsus",    "field_country": "Greece",   "city": "Corinth",  "role": "Church Planter", "status": "Current",   "start_date": -700},
		{"missionary": "Timothy Judean",    "field_country": "Türkiye",  "city": "Ephesus",  "role": "Pastor",         "status": "Current",   "start_date": -500},
		{"missionary": "Barnabas Levi",     "field_country": "Cyprus",   "city": "Salamis",  "role": "Teacher",        "status": "Completed", "start_date": -1500, "end_date": -30},
		{"missionary": "Philip Evangelist", "field_country": "Ethiopia", "city": "Meroe",    "role": "Evangelist",     "status": "Current",   "start_date": -365},
		{"missionary": "Silas Antiochan",   "field_country": "Greece",   "city": "Philippi", "role": "Church Planter", "status": "Planned",   "start_date": 180},
	]),
	("Mit Missionary Household", "member_name", [
		{"missionary": "Philip Evangelist", "member_name": "Hermione of Caesarea", "relationship": "Daughter", "passport_country": "Israel", "schooling": "Home school"},
		{"missionary": "Philip Evangelist", "member_name": "Eutychis of Caesarea", "relationship": "Daughter", "passport_country": "Israel", "schooling": "Home school"},
		{"missionary": "Timothy Judean",    "member_name": "Eunice of Lystra",     "relationship": "Other",    "passport_country": "Türkiye", "notes": "His mother, in whom dwelt unfeigned faith."},
	]),
	("Mit Missionary Language", "language_name", [
		{"missionary": "Paul of Tarsus",    "language_name": "Greek",   "proficiency": "Native",       "is_ministry_language": 1},
		{"missionary": "Paul of Tarsus",    "language_name": "Hebrew",  "proficiency": "Fluent",       "last_tested_on": -4000, "language_school": "School of Gamaliel"},
		{"missionary": "Paul of Tarsus",    "language_name": "Latin",   "proficiency": "Intermediate"},
		{"missionary": "Barnabas Levi",     "language_name": "Greek",   "proficiency": "Native",       "is_ministry_language": 1},
		{"missionary": "Philip Evangelist", "language_name": "Greek",   "proficiency": "Fluent",       "is_ministry_language": 1},
		{"missionary": "Philip Evangelist", "language_name": "Ge'ez",   "proficiency": "Beginner",     "last_tested_on": -90, "language_school": "Meroe Language School"},
	]),
	("Mit Missionary Training", "training_name", [
		{"missionary": "Paul of Tarsus",  "training_name": "Study of the law",           "training_type": "Seminary",        "status": "Completed", "institution": "School of Gamaliel",            "start_date": -5500, "completion_date": -4400},
		{"missionary": "Timothy Judean",  "training_name": "Ministry training with Paul", "training_type": "Cross-Cultural",  "status": "Completed", "institution": "Antioch Missionary Training Center","start_date": -1800, "completion_date": -600},
		{"missionary": "Silas Antiochan", "training_name": "Greek for the field",        "training_type": "Language School", "status": "Planned",   "institution": "Berea Greek Language School","start_date": 30},
	]),
	("Mit Missionary Emergency Plan", "title", [
		{"missionary": "Paul of Tarsus",    "title": "Corinth emergency plan", "reviewed_on": -60, "home_contact_name": "First Baptist Church of Antioch", "field_contact_name": "Aquila and Priscilla", "embassy_name": "Embassy at Athens", "meeting_point": "The house of Justus, next to the synagogue", "evacuation_plan": "<p>Leave by night through Cenchrea and sail for Syria.</p>", "insurer": "Antioch Sending Society"},
		{"missionary": "Philip Evangelist", "title": "Ethiopia emergency plan", "reviewed_on": -400, "home_contact_name": "Jerusalem Baptist Church", "field_contact_name": "The treasurer of Candace", "meeting_point": "The water on the desert road to Gaza", "evacuation_plan": "<p>Return to Azotus, then to Caesarea.</p>"},
	]),
	("Mit Missionary Residence", "city", [
		{"missionary": "Paul of Tarsus",    "city": "Corinth", "country": "Greece",   "is_current": 1, "is_registered": 1, "moved_in_on": -700,  "address": "The house of Aquila and Priscilla, by the tentmakers' street",        "landlord_name": "Aquila ben Pontus", "lease_end_date": 75,  "rent": 300, "currency": "EUR"},
		{"missionary": "Paul of Tarsus",    "city": "Ephesus", "country": "Türkiye",  "is_current": 0, "is_registered": 0, "moved_in_on": -1500, "moved_out_on": -720, "address": "Near the school of Tyrannus", "landlord_name": "Tyrannus"},
		{"missionary": "Timothy Judean",    "city": "Ephesus", "country": "Türkiye",  "is_current": 1, "is_registered": 1, "moved_in_on": -500,  "address": "Upper room near the harbour",                                         "lease_end_date": 400, "rent": 250, "currency": "EUR"},
		{"missionary": "Philip Evangelist", "city": "Meroe",   "country": "Ethiopia", "is_current": 1, "is_registered": 0, "moved_in_on": -365,  "address": "Guest house of the treasurer of Candace",                             "lease_end_date": 20},
	]),
	("Mit Missionary Vehicle", "vehicle_name", [
		{"missionary": "Paul of Tarsus",    "vehicle_name": "Toyota Hilux",        "plate_number": "COR-316",  "ownership": "Owned",  "country": "Greece",   "model_year": 2018, "registration_expiry_date": 200, "insurance_expiry_date": 30,  "inspection_due_date": 120, "insurer": "Antioch Sending Society"},
		{"missionary": "Philip Evangelist", "vehicle_name": "Toyota Land Cruiser", "plate_number": "ETH-0826", "ownership": "Agency", "country": "Ethiopia", "model_year": 2015, "registration_expiry_date": 300, "insurance_expiry_date": 280, "notes": "The chariot: the only way to reach the desert road to Gaza."},
	]),
	("Mit Missionary Equipment", "item_name", [
		{"missionary": "Paul of Tarsus",    "item_name": "Projector",           "category": "Video",    "status": "In Use",     "location": "Church in the house of Justus", "value": 450,  "currency": "EUR", "is_insured": 1},
		{"missionary": "Paul of Tarsus",    "item_name": "Printer for tracts",  "category": "Printing", "status": "In Storage", "location": "Troas, with Carpus",            "value": 300,  "currency": "EUR", "cared_for_by": "Carpus of Troas", "notes": "Bring the books, but especially the parchments."},
		{"missionary": "Timothy Judean",    "item_name": "Laptop",              "category": "Computer", "status": "In Use",     "location": "Timothy's home",                "value": 900,  "currency": "EUR"},
		{"missionary": "Philip Evangelist", "item_name": "Generator",           "category": "Power",    "status": "In Use",     "location": "Meeting place by the water",    "value": 1200, "currency": "USD", "is_insured": 1},
	]),
	# No year: a goal falls in the current year, so the Missionary home shows its progress.
	("Mit Missionary Ministry Goal", "goal_name", [
		{"missionary": "Paul of Tarsus",    "goal_name": "Baptize new believers",    "measure": "Baptisms",         "target": 40},
		{"missionary": "Paul of Tarsus",    "goal_name": "Plant churches in Achaia", "measure": "Churches Planted", "target": 2},
		{"missionary": "Timothy Judean",    "goal_name": "Commit to faithful men",   "measure": "People Discipled", "target": 12},
		{"missionary": "Philip Evangelist", "goal_name": "Preach Christ in Ethiopia", "measure": "Salvations",       "target": 10},
	]),
	# Oldest first: a later shot of the same vaccine marks the earlier one's booster done.
	("Mit Missionary Vaccination", "given_on", [
		{"missionary": "Paul of Tarsus",    "vaccine": "Yellow Fever", "given_on": -3000, "given_at": "Antioch clinic"},
		{"missionary": "Paul of Tarsus",    "vaccine": "Tetanus",      "given_on": -3400, "booster_due_date": -50,  "given_at": "Antioch clinic"},
		{"missionary": "Paul of Tarsus",    "vaccine": "Tetanus",      "given_on": -20,   "booster_due_date": 3630, "dose": "Booster", "given_at": "Luke the Physician, Philippi"},
		{"missionary": "Paul of Tarsus",    "vaccine": "Typhoid",      "given_on": -1060, "booster_due_date": 35,   "given_at": "Antioch clinic"},
		{"missionary": "Timothy Judean",    "vaccine": "Hepatitis A",  "given_on": -500,  "booster_due_date": 120,  "dose": "1 of 2"},
		{"missionary": "Philip Evangelist", "vaccine": "Yellow Fever", "given_on": -365,  "given_at": "Caesarea clinic"},
		{"missionary": "Philip Evangelist", "vaccine": "Rabies",       "given_on": -300,  "booster_due_date": 60,   "dose": "3 of 3"},
		{"missionary": "Philip Evangelist", "household_member": "Hermione of Caesarea", "vaccine": "Polio", "given_on": -1500, "booster_due_date": 20},
		{"missionary": "Philip Evangelist", "household_member": "Hermione of Caesarea", "vaccine": "Measles, Mumps and Rubella", "given_on": -2000},
	]),
	# Paul wrote his own profile, so his login sees it. The others were written by member care. Timothy's
	# is past its yearly review, and Eunice has none, so the Missionary home has both to show.
	("Mit Missionary Health Profile", "reviewed_on", [
		{"missionary": "Paul of Tarsus",    "owner": "paul@example.com", "reviewed_on": -30,  "blood_type": "O+", "doctor": "Luke the Physician", "conditions": "Trouble with his eyes; writes with large letters.", "emergency_notes": "A thorn in the flesh. Has been stoned and shipwrecked; old injuries."},
		{"missionary": "Timothy Judean",                                 "reviewed_on": -400, "blood_type": "A+", "conditions": "A weak stomach and often infirmities.", "medications": "A little wine for the stomach's sake."},
		{"missionary": "Philip Evangelist",                              "reviewed_on": -100, "blood_type": "B+", "doctor": "Luke the Physician"},
		{"missionary": "Philip Evangelist", "household_member": "Hermione of Caesarea", "reviewed_on": -101, "blood_type": "B+", "allergies": "Bee stings", "carries_epinephrine": 1},
		{"missionary": "Philip Evangelist", "household_member": "Eutychis of Caesarea", "reviewed_on": -102, "blood_type": "O+", "conditions": "Asthma", "medications": "Inhaler as needed"},
	]),
	# Paul wrote his own check-ins, so his login sees them. The others were written by member care.
	("Mit Missionary Member Care Check-in", "check_in_date", [
		{"missionary": "Paul of Tarsus",    "owner": "paul@example.com", "check_in_date": -200, "next_check_in_date": -110, "check_in_type": "Video",     "care_provider": "Onesiphorus Care", "spiritual": "Thriving", "family": "Steady", "health": "Steady", "ministry_load": "Heavy"},
		{"missionary": "Paul of Tarsus",    "owner": "paul@example.com", "check_in_date": -100, "next_check_in_date": -10,  "check_in_type": "Written",   "care_provider": "Onesiphorus Care", "spiritual": "Steady",   "family": "Steady", "health": "Struggling", "ministry_load": "Heavy", "concerns": "A thorn in the flesh that has not gone away."},
		{"missionary": "Timothy Judean",                                 "check_in_date": -45,  "next_check_in_date": 45,   "check_in_type": "Call",      "care_provider": "Onesiphorus Care", "spiritual": "Thriving", "family": "Thriving", "health": "Struggling", "ministry_load": "Manageable", "follow_up": "Use a little wine for the stomach's sake."},
		{"missionary": "Philip Evangelist",                              "check_in_date": -30,  "next_check_in_date": 14,   "check_in_type": "In Person", "care_provider": "Luke the Physician", "spiritual": "Steady", "family": "Struggling", "health": "Steady", "ministry_load": "Overwhelming", "concerns": "Four daughters and a desert road to cover alone.", "follow_up": "Find a second evangelist for the road to Gaza."},
	]),
	("Mit Missionary Household Bill", "bill_name", [
		{"missionary": "Paul of Tarsus",    "bill_name": "Rent",        "bill_type": "Rent",        "residence": "Corinth", "payee": "Aquila ben Pontus", "amount": 300, "currency": "EUR", "frequency": "Monthly",   "next_due_date": 5,  "payment_method": "Cash"},
		{"missionary": "Paul of Tarsus",    "bill_name": "Electricity", "bill_type": "Electricity", "residence": "Corinth", "payee": "Corinth Power",     "amount": 45,  "currency": "EUR", "frequency": "Monthly",   "next_due_date": 12, "payment_method": "Bank Transfer", "customer_number": "COR-88112"},
		{"missionary": "Paul of Tarsus",    "bill_name": "Internet",    "bill_type": "Internet",    "residence": "Corinth", "payee": "Achaia Net",        "amount": 25,  "currency": "EUR", "frequency": "Monthly",   "next_due_date": 3,  "payment_method": "Card", "is_autopay": 1},
		{"missionary": "Timothy Judean",    "bill_name": "Rent",        "bill_type": "Rent",        "residence": "Ephesus", "amount": 250, "currency": "EUR", "frequency": "Monthly",   "next_due_date": -2, "payment_method": "Bank Transfer"},
		{"missionary": "Philip Evangelist", "bill_name": "Water",       "bill_type": "Water",       "residence": "Meroe",   "amount": 30,  "currency": "USD", "frequency": "Quarterly", "next_due_date": 20, "payment_method": "Mobile Money"},
	]),
]

# Links in _MISSIONARY_RECORDS named the way a person writes them, each looked up among that missionary's
# records: the field, then how to find the record from the missionary and the name.
_MISSIONARY_RECORD_LINKS = {
	"household_member": lambda missionary, name: frappe.db.get_value("Mit Missionary Household", {"missionary": missionary, "member_name": name}),
	"residence": lambda missionary, name: frappe.db.get_value("Mit Missionary Residence", {"missionary": missionary, "city": name}),
	"care_provider": lambda missionary, name: frappe.db.get_value("Mit Directory Member Care Provider", {"provider_name": name}),
	"doctor": lambda missionary, name: frappe.db.get_value("Mit Directory Member Care Provider", {"provider_name": name}),
}

# A sample Member Care login. It reads every member care check-in, but no other missionary records.
_MEMBER_CARE_LOGIN = {"email": "onesiphorus@example.com", "first_name": "Onesiphorus", "last_name": "of Ephesus"}

# One login for each other role, to test the app as that person. Each has the email as the password.
_STAFF_LOGINS = [
	{"role": "Organization Admin",  "email": "org-admin@example.com",   "first_name": "James",     "last_name": "of Jerusalem"},
	{"role": "Finance Manager",     "email": "finance@example.com",     "first_name": "Erastus",   "last_name": "the Treasurer"},
	{"role": "Directory Manager",   "email": "directory@example.com",   "first_name": "Tychicus",  "last_name": "the Messenger"},
	{"role": "Marketplace Manager", "email": "marketplace@example.com", "first_name": "Lydia",     "last_name": "the Merchant"},
	{"role": "Web Manager",         "email": "web@example.com",         "first_name": "Tertius",   "last_name": "the Scribe"},
	{"role": "Trip Leader",         "email": "trip-leader@example.com", "first_name": "Titus",     "last_name": "of Crete", "leads": "Macedonia Call 2026"},
]

# A church account and an agency account, each tied to its own church or organization by a User Permission.
_PROFILE_LOGINS = [
	{"role": "Church User", "email": "church@example.com", "first_name": "Sopater", "last_name": "of Berea", "allow": "Mit Directory Church", "church": "Berea Baptist Church"},
	{"role": "Agency User", "email": "agency@example.com", "first_name": "Judas", "last_name": "Barsabas", "allow": "Mit Directory Organizations"},
]

# A second organization, to check that the admin of one does not see the records of the other.
_OTHER_ORG = {"organization_name": "Alexandria Mission Board", "organization_type": "Mission Board"}
_OTHER_ORG_LOGIN = {"email": "other-admin@example.com", "first_name": "Ananias", "last_name": "of Alexandria"}
_OTHER_ORG_MISSIONARY = {"missionary": "Apollos of Alexandria", "email": "apollos@example.com", "first_name": "Apollos", "last_name": "of Alexandria"}


# Lists that need only their links looked up by name: (doctype, the field that tells a record apart, rows).
# A whole number in a date field is days from today. Links name a sample missionary, supporter, church,
# outreach project, prayer team or deputation schedule, as written elsewhere in this file.
_LIST_RECORDS = [
	("Mit Furlough Checklist", "checklist_name", [
		{"furlough": "Paul of Tarsus", "checklist_name": "Before leaving Corinth", "stage": "Before Leaving the Field", "due_date": 45, "items": [
			{"task": "Hand the Sunday preaching to Apollos", "is_done": 1},
			{"task": "Pay the rent through the summer", "is_done": 1},
			{"task": "Book the flights home"},
			{"task": "Tell the supporters our dates"},
		]},
		{"furlough": "Barnabas Levi", "checklist_name": "Settling in at home", "stage": "While Home", "due_date": -5, "items": [
			{"task": "Open a bank account at home", "is_done": 1},
			{"task": "Get a phone number", "is_done": 1},
			{"task": "Renew the driving licence"},
		]},
	]),
	("Mit Furlough Travel", "from_place", [
		{"furlough": "Barnabas Levi",  "direction": "To Home Country",   "status": "Travelled", "travel_date": -60, "from_place": "Salamis", "to_place": "Jerusalem", "carrier": "Cyprus Air", "travellers": 2, "cost": 900, "currency": "USD"},
		{"furlough": "Barnabas Levi",  "direction": "Back to the Field", "status": "Planning",  "travel_date": 20,  "from_place": "Jerusalem", "to_place": "Paphos", "travellers": 2},
		{"furlough": "Paul of Tarsus", "direction": "To Home Country",   "status": "Planning",  "travel_date": 52,  "from_place": "Corinth", "to_place": "Antioch", "travellers": 1, "baggage": "Two bags of 23 kg each."},
	]),
	("Mit Furlough Housing", "place_name", [
		{"furlough": "Barnabas Levi",  "place_name": "The mission house at Jerusalem", "housing_type": "Mission House", "status": "Moved In", "church": "Jerusalem Baptist Church", "host_name": "Mary, mother of Mark", "move_in_date": -58, "move_out_date": 118, "is_furnished": 1, "bedrooms": 3},
		{"furlough": "Paul of Tarsus", "place_name": "Apartment over the tent shop", "housing_type": "Host Family", "status": "Offered", "host_name": "Aquila ben Pontus", "move_in_date": 53, "move_out_date": 228, "monthly_cost": 300, "currency": "USD", "bedrooms": 1},
	]),
	("Mit Furlough Vehicle Loan", "vehicle", [
		{"furlough": "Barnabas Levi",  "vehicle": "2018 Toyota Sienna", "source": "Church Loan", "status": "In Use", "church": "Jerusalem Baptist Church", "pickup_date": -57, "return_date": 118, "insured_by": "Lender", "mileage_out": 61200},
		{"furlough": "Paul of Tarsus", "vehicle": "A car for the summer", "source": "Car Ministry", "status": "Requested", "pickup_date": 53},
	]),
	("Mit Furlough Insurance", "insurer", [
		{"furlough": "Barnabas Levi", "insurer": "Good Samaritan Health", "insurance_type": "Health", "status": "Active", "policy_number": "GS-40211", "start_date": -60, "end_date": 120, "premium": 420, "currency": "USD", "premium_frequency": "Monthly", "covers": "Barnabas and Mark"},
	]),
	("Mit Furlough Medical Visit", "provider_name", [
		{"furlough": "Barnabas Levi", "visit_type": "Annual Physical",    "person": "Barnabas", "status": "Follow Up Needed", "appointment_date": -30, "provider_name": "Luke the Physician", "care_provider": "Luke the Physician", "follow_up": "Blood test again in six weeks."},
		{"furlough": "Barnabas Levi", "visit_type": "Tropical Screening", "person": "Mark",     "status": "Booked",           "appointment_date": 10,  "provider_name": "Jerusalem travel clinic"},
	]),
	("Mit Furlough Schooling", "child_name", [
		{"furlough": "Barnabas Levi", "child_name": "Mark", "grade": "Grade 10", "status": "Enrolled", "school_name": "Jerusalem Christian Academy", "school_type": "Christian", "start_date": -50, "end_date": 115, "records_needed": "Report cards and shot records from the Salamis school."},
	]),
	("Mit Furlough Supporter Visit", "supporter", [
		{"furlough": "Barnabas Levi", "supporter": "Gaius of Macedonia",    "visit_type": "Meal",   "status": "Done",    "visit_date": -20, "place": "Their home", "outcome": "They will give each month for the next term.", "is_thanked": 1},
		{"furlough": "Barnabas Levi", "supporter": "Jason of Thessalonica", "visit_type": "Coffee", "status": "Planned", "visit_date": 6},
	]),
	("Mit Furlough Debrief", "led_by", [
		{"furlough": "Barnabas Levi", "debrief_type": "Counselor",      "status": "Done",    "debrief_date": -40, "led_by": "Onesiphorus Care", "care_provider": "Onesiphorus Care", "went_well": "The church in Salamis now meets on its own.", "was_hard": "The parting with Paul.", "next_steps": "A second talk before going back.", "follow_up_date": 15},
		{"furlough": "Barnabas Levi", "debrief_type": "Sending Church", "status": "Planned", "debrief_date": 12, "led_by": "The elders at Jerusalem"},
	]),
	("Mit Furlough Review", "reviewers", [
		{"furlough": "Barnabas Levi", "review_with": "Sending Church", "church": "Jerusalem Baptist Church", "status": "Scheduled", "review_date": 14, "reviewers": "James and the elders", "term_summary": "<p>Churches planted in Salamis and Paphos. Mark joins the work next term.</p>"},
	]),
	("Mit Furlough Rest", "rest_name", [
		{"furlough": "Barnabas Levi", "rest_name": "A week by the sea", "rest_type": "Family Holiday", "status": "Done",   "place": "Joppa", "gift_of": "Simon the tanner", "start_date": -45, "end_date": -38},
		{"furlough": "Barnabas Levi", "rest_name": "Marriage retreat",  "rest_type": "Marriage Retreat", "status": "Booked", "place": "Bethany", "start_date": 30, "end_date": 32, "cost": 250, "currency": "USD"},
	]),
	("Mit Furlough Shipment", "shipment_name", [
		{"furlough": "Barnabas Levi", "shipment_name": "Books and school supplies", "method": "Checked Bags", "status": "Buying", "contents": "Greek New Testaments, children's Bibles and school books for Mark.", "weight": 46},
	]),
	# What Barnabas takes back to Cyprus: two things still to buy (one needed soon), a gift not yet thanked, and
	# books already packed in the checked bags.
	("Mit Furlough Field Supply", "item_name", [
		{"furlough": "Barnabas Levi", "item_name": "Laptop for the Bible school", "category": "Electronics", "source": "Buy", "status": "To Buy", "need_by": 10, "cost": 800, "currency": "USD"},
		{"furlough": "Barnabas Levi", "item_name": "School shoes for Mark",        "category": "Clothing",    "source": "Buy", "status": "To Buy", "quantity": 2, "need_by": 100, "cost": 120, "currency": "USD"},
		{"furlough": "Barnabas Levi", "item_name": "Water filter",                 "category": "Household",   "source": "Gift", "status": "Given", "supporter": "Gaius of Macedonia"},
		{"furlough": "Barnabas Levi", "item_name": "Greek New Testaments",         "category": "Ministry",    "source": "Buy", "status": "Packed", "quantity": 40, "cost": 200, "currency": "USD", "shipment": "Books and school supplies"},
	]),
	("Mit Furlough Next Term Plan", "plan_name", [
		{"furlough": "Barnabas Levi", "plan_name": "Cyprus, the next four years", "status": "Draft", "term_start_date": 125, "term_end_date": 1585, "support_needed": 4800, "currency": "USD", "blocks": [
			{"block_type": "Heading", "heading": "Strengthening the churches of Cyprus"},
			{"block_type": "Text", "content": "<p>We go back to train elders in Salamis and Paphos, and to start a church in Kition.</p>"},
			{"block_type": "Prayer Requests", "items": "Elders for each church\nA house in Kition\nMark in his studies"},
		]},
	]),
	("Mit Deputation Schedule", "schedule_name", [
		{"missionary": "Silas Antiochan", "schedule_name": "Ohio churches, winter", "status": "Active", "region": "Ohio", "start_date": -10, "end_date": 60, "target_churches": 12, "notes": "Two churches a week, with Wednesdays kept for travel."},
		{"missionary": "Barnabas Levi",   "schedule_name": "Home assignment visits", "status": "Planning", "region": "Cyprus and Syria", "start_date": 30, "end_date": 120, "target_churches": 8},
	]),
	("Mit Deputation Presentation", "presentation_name", [
		{"missionary": "Silas Antiochan", "presentation_name": "Macedonia: the call", "presentation_type": "Slideshow", "status": "Active", "description": "Twenty minutes for a Sunday evening, with time for questions.", "blocks": [
			{"block_type": "Heading", "heading": "Come over into Macedonia, and help us"},
			{"block_type": "Scripture", "content": "<p>And a vision appeared to Paul in the night; There stood a man of Macedonia, and prayed him, saying, Come over into Macedonia, and help us. (Acts 16:9)</p>"},
			{"block_type": "Text", "content": "<p>Thessalonica has one small church for a city of thousands. We go to preach, teach and train its leaders.</p>"},
			{"block_type": "Prayer Requests", "items": "Churches to join our support team\nA place to live near the agora\nLanguage study in the first year"},
		]},
		{"missionary": "Paul of Tarsus", "presentation_name": "Corinth church plant display", "presentation_type": "Display Board", "status": "Active", "description": "The table display: photos, a map of Achaia and prayer cards.", "blocks": [
			{"block_type": "Heading", "heading": "The church in Corinth"},
			{"block_type": "Text", "content": "<p>Meeting in the house of Justus, next to the synagogue. Pray for the new believers.</p>"},
		]},
	]),
	("Mit Correspondence Email", "subject", [
		{"missionary": "Paul of Tarsus",  "subject": "Thank you for your gift", "email_date": -5, "direction": "Sent", "status": "Sent", "sender": "paul@example.com", "recipient": "lydia@example.com", "supporter": "Lydia of Thyatira", "body": "<p>Your gift came at the right time. Thank you for your fellowship in the gospel.</p>"},
		{"missionary": "Silas Antiochan", "subject": "A Sunday in February", "email_date": -3, "direction": "Received", "status": "Received", "sender": "pastor@berea.example.com", "recipient": "silas@example.com", "church": "Berea Baptist Church", "body": "<p>We would be glad to have you on the second Sunday of February.</p>"},
	]),
	("Mit Correspondence Interaction", "outcome", [
		{"missionary": "Paul of Tarsus",  "supporter": "Lydia of Thyatira",  "interaction_type": "Call",    "date": -7,  "outcome": "She will pray for the Corinth church plant each week.", "next_action": "Send the December letter", "summary": "<p>Called to thank her for her faithful giving.</p>"},
		{"missionary": "Silas Antiochan", "supporter": "Crispus of Corinth", "interaction_type": "Meeting", "date": -14, "outcome": "He will raise his support when the trip is booked.",  "next_action": "Send the trip dates", "summary": "<p>Coffee after church; asked about the Macedonia trip.</p>"},
	]),
	("Mit Directory Church Submission", "church_name", [
		{"church_name": "Thessalonica Baptist Church", "status": "Pending Review", "pastor_name": "Jason", "country": "Greece", "city": "Thessalonica", "service_times": "Sunday 10:00 and 18:00", "submitter_name": "Aristarchus", "submitter_email": "aristarchus@example.com", "source": "Single Submission"},
		{"church_name": "Troas Bible Church", "status": "Rejected", "country": "Türkiye", "city": "Troas", "submitter_name": "Carpus", "submitter_email": "carpus@example.com", "source": "Single Submission", "review_notes": "Not a Baptist church."},
	]),
	("Mit Directory Church Verification", "church", [
		{"church": "Corinth Baptist Church", "verified_on": -20, "verified_by": "Administrator", "verification_method": "Visit", "outcome": "Confirmed Active", "notes": "Met Pastor Apollos after the morning service."},
		{"church": "Berea Baptist Church",   "verified_on": -45, "verified_by": "Administrator", "verification_method": "Phone", "outcome": "Details Changed",  "notes": "The morning service is now at 11:00."},
	]),
	("Mit Configs Faq", "question", [
		{"question": "How do I add my supporters?", "category": "Getting Started", "is_published": 1, "sort_order": 1, "answer": "<p>Open Contacts and choose New supporter. Their gifts, letters and prayer partners all link to them.</p>"},
		{"question": "Where do I keep notes of my calls to churches?", "category": "Deputation", "is_published": 1, "sort_order": 2, "answer": "<p>Open Logs in Deputation and add a Contact log. A Travel log keeps your miles and costs.</p>"},
		{"question": "Who can see my logs?", "category": "Account", "is_published": 1, "sort_order": 3, "answer": "<p>Only you and your admins. The directory's public notes are shared; your logs are not.</p>"},
		{"question": "How do I plan a furlough?", "category": "Furlough", "is_published": 1, "sort_order": 4, "answer": "<p>Open Furlough and choose Plan a furlough, with the dates, your home base and the extra support you need.</p>"},
		{"question": "Can I sell my handcrafts through the app?", "category": "Tentmaking", "is_published": 0, "sort_order": 5, "answer": "<p>Not yet. This answer is still a draft.</p>"},
	]),
	("Mit Outreach Project", "project_name", [
		{"missionary": "Paul of Tarsus",    "project_name": "Corinth church plant",  "project_type": "Church Plant",    "status": "Active",   "church": "Corinth Baptist Church", "country": "Greece",   "city": "Corinth", "start_date": -700, "target_date": 365, "description": "<p>A church meeting in the house of Justus, growing toward its own building and pastor.</p>"},
		{"missionary": "Philip Evangelist", "project_name": "Meroe Bible institute", "project_type": "Bible Institute", "status": "Planning", "country": "Ethiopia", "city": "Meroe", "start_date": 60, "description": "<p>Evening classes to train the men who lead the house churches.</p>"},
	]),
	("Mit Outreach Partner", "role_in_project", [
		{"project": "Corinth church plant", "partner_type": "Church",    "status": "Active", "church": "First Baptist Church of Antioch", "role_in_project": "Sending church",     "start_date": -700},
		{"project": "Corinth church plant", "partner_type": "Supporter", "status": "Active", "supporter": "Aquila ben Pontus",            "role_in_project": "Hosts the meetings", "start_date": -650},
	]),
	("Mit Outreach Activity", "activity_name", [
		{"missionary": "Paul of Tarsus",    "project": "Corinth church plant", "activity_name": "Sunday worship at the house of Justus", "activity_type": "Service",     "frequency": "Weekly",   "activity_date": -3,  "location": "House of Justus", "attendance": 40},
		{"missionary": "Paul of Tarsus",    "project": "Corinth church plant", "activity_name": "Bible study with new believers",       "activity_type": "Bible Study", "frequency": "Weekly",   "activity_date": -1,  "location": "House of Aquila", "attendance": 12},
		{"missionary": "Paul of Tarsus",    "project": "Corinth church plant", "activity_name": "Training for church leaders",          "activity_type": "Training",    "frequency": "Monthly",  "activity_date": -40, "location": "House of Justus", "attendance": 6},
		{"missionary": "Philip Evangelist", "activity_name": "Preaching by the desert road", "activity_type": "Outreach", "frequency": "One-time", "activity_date": -20, "location": "The road to Gaza", "attendance": 25},
	]),
	("Mit Prayer Update", "update_title", [
		{"missionary": "Paul of Tarsus", "update_title": "Corinth: a door opened", "update_date": -6, "status": "Sent",  "prayer_team": "Corinth prayer team", "body": "<p>Crispus, the chief ruler of the synagogue, believed with all his house. Pray for the new believers.</p>"},
		{"missionary": "Paul of Tarsus", "update_title": "Pray for the new believers", "update_date": 0, "status": "Draft", "prayer_team": "Corinth prayer team", "body": "<p>A draft for next week.</p>"},
	]),
	("Mit Prayer Point", "point_title", [
		{"missionary": "Paul of Tarsus",  "point_title": "An open door for the word", "category": "Field Work", "point_text": "That God would open a door for the word, to speak the mystery of Christ.", "scripture": "Colossians 4:3"},
		{"missionary": "Paul of Tarsus",  "point_title": "Boldness to speak",         "category": "Personal",   "point_text": "That utterance may be given, to open my mouth boldly.", "scripture": "Ephesians 6:19"},
		{"missionary": "Silas Antiochan", "point_title": "Bible studies in Berea",    "category": "Field Work", "point_text": "Wisdom for the three families who asked to study the Scriptures.", "prayer_request": "Open doors in Berea"},
	]),
	("Mit Prayer Meeting", "meeting_title", [
		{"missionary": "Paul of Tarsus", "meeting_title": "Tuesday prayer at the house of Justus", "prayer_team": "Corinth prayer team", "starts_on": -6, "repeats": "Weekly", "status": "Planned", "place": "House of Justus", "agenda": "The new believers, and the visa renewal.",
		 "attendees": [{"supporter": "Lydia of Thyatira", "attended": 1}, {"supporter": "Aquila ben Pontus", "attended": 1}]},
		{"missionary": "Timothy Judean", "meeting_title": "Prayer call for the church at Ephesus", "starts_on": 10, "repeats": "Monthly", "status": "Planned", "video_link": "https://meet.example.com/ephesus", "agenda": "The elders, and the young believers."},
	]),
	("Mit Prayer Fasting Day", "fast_title", [
		{"missionary": "Paul of Tarsus", "fast_title": "Fasting for the visa", "prayer_request": "Visa renewal before the new year", "fast_date": 3, "kind": "One Meal", "status": "Planned", "need": "That the residency office approves the renewal before January.", "scripture": "Ezra 8:23",
		 "participants": [{"supporter": "Aquila ben Pontus", "confirmed": 1}, {"participant_name": "Priscilla", "confirmed": 0}]},
	]),
	("Mit Prayer Persecuted Church", "alias", [
		{"missionary": "Paul of Tarsus",    "alias": "The church in Thessalonica", "kind": "Church",   "country": "Greece",  "region": "Macedonia", "situation": "Under Pressure", "since_date": -300, "how_to_pray": "<p>They received the word in much affliction. Pray they stand fast.</p>"},
		{"missionary": "Philip Evangelist", "alias": "Brother K.",                 "kind": "Believer", "country": "Eritrea", "situation": "Imprisoned", "since_date": -400, "last_news": "Still held, and singing hymns with the others.", "last_news_on": -30},
	]),
	("Mit Prayer People Group", "people_name", [
		{"people_name": "Somali",  "country": "Somalia",      "language": "Somali",  "religion": "Islam", "population": 16000000, "is_unreached": 1, "percent_evangelical": 0.1, "bible_status": "Full Bible", "how_to_pray": "<p>For believers to meet safely, and for the Scriptures to be heard on radio and phones.</p>"},
		{"people_name": "Turkmen", "country": "Turkmenistan", "language": "Turkmen", "religion": "Islam", "population": 5000000,  "is_unreached": 1, "percent_evangelical": 0.1, "bible_status": "Unknown"},
	]),
	("Mit Prayer Country", "country", [
		{"country": "Greece",   "restriction": "Open",   "main_religion": "Orthodox Christianity", "percent_evangelical": 0.4, "needs": "<p>For the churches Paul and Timothy serve, and for the new believers in Corinth.</p>"},
		{"country": "Ethiopia", "restriction": "Open",   "main_religion": "Orthodox Christianity", "percent_evangelical": 20,  "needs": "<p>For the Bible institute in Meroe.</p>"},
		{"country": "Somalia",  "restriction": "Closed", "main_religion": "Islam",                 "percent_evangelical": 0.1, "needs": "<p>For the few believers, who meet in secret.</p>"},
	]),
	("Mit Prayer Day", "day_title", [
		{"day_title": "A day for Somalia",        "prayer_date": 12, "repeats_yearly": 1, "focus": "Country",      "country": "Somalia", "prayer_points": "Peace, and a church that meets without fear.", "scripture": "Psalm 67:3"},
		{"day_title": "A day for the Somali people", "prayer_date": 40, "repeats_yearly": 1, "focus": "People Group", "people_group": "Somali", "prayer_points": "That the Scriptures they hear on the radio bear fruit."},
	]),
	# The occasion dates of birthdays come from the supporters (_OCCASIONS); each card is found by its message.
	# Silas answered Corinth's questionnaire; Ephesus asks two of the same questions, so Fill from Past Answers
	# has something to copy.
	("Mit Deputation Questionnaire", "questionnaire_title", [
		{"missionary": "Silas Antiochan", "church": "Corinth Baptist Church", "questionnaire_title": "Corinth doctrinal questionnaire", "status": "Approved", "received_on": -40, "due_on": -26, "sent_on": -28,
		 "questions": [
			{"topic": "Salvation", "question": "How is a person saved?", "answer": "By grace through faith in Christ alone, not of works (Ephesians 2:8-9)."},
			{"topic": "The Bible", "question": "What do you believe about the Bible?", "answer": "It is the inspired, inerrant Word of God, our only rule of faith and practice (2 Timothy 3:16)."},
			{"topic": "Missions", "question": "Who will you report to?", "answer": "To the sending church in Antioch, and to every supporting church by a monthly prayer letter."},
		 ]},
		{"missionary": "Silas Antiochan", "church": "Ephesus Baptist Church", "questionnaire_title": "Ephesus missions committee questions", "status": "Answering", "received_on": -6, "due_on": 4,
		 "questions": [
			{"topic": "Salvation", "question": "How is a person saved?"},
			{"topic": "The Bible", "question": "What do you believe about the Bible?"},
			{"topic": "Finances", "question": "How will support gifts be handled?"},
		 ]},
	]),
	# Local contacts for the trips, found by name; the host and the translator print on the Macedonia Emergency Card.
	("Mit Trips Local Contact", "full_name", [
		{"trip": "Macedonia Call 2026", "full_name": "Pastor Jason Petrou", "contact_role": "Host",       "organization": "Thessalonica Baptist Church", "phone": "+30 2310 000 101", "has_whatsapp": 1, "languages": "Greek and English", "on_emergency_card": 1, "available": "Any time, day or night."},
		{"trip": "Macedonia Call 2026", "full_name": "Maria Kosta",         "contact_role": "Translator", "phone": "+30 690 000 102", "has_whatsapp": 1, "languages": "Greek, English and Albanian", "on_emergency_card": 1, "available": "Every day from 8 to 6.", "cost": 60},
		{"trip": "Macedonia Call 2026", "full_name": "Nikos the driver",    "contact_role": "Driver",     "phone": "+30 690 000 103", "languages": "Greek", "available": "Airport runs and Sundays.", "cost": 90},
		{"trip": "Ephesus Outreach",    "full_name": "Dr. Alexander Demir", "contact_role": "Doctor",     "organization": "Ephesus Family Clinic", "phone": "+90 232 000 104", "languages": "Turkish and English", "on_emergency_card": 1},
	]),
	("Mit Correspondence Greeting Card", "message", [
		{"missionary": "Paul of Tarsus",  "supporter": "Lydia of Thyatira",  "occasion": "Birthday", "send_as": "Card by Post", "status": "To Send", "message": "Happy birthday, Lydia. We thank God for you every time we pray."},
		{"missionary": "Timothy Judean",  "supporter": "Phoebe of Cenchrea", "occasion": "Birthday", "send_as": "Email",        "status": "To Send", "message": "Happy birthday, Phoebe, from all of us in Ephesus."},
		{"missionary": "Silas Antiochan", "supporter": "Crispus of Corinth", "occasion": "Get Well", "occasion_date": -4, "send_as": "Card by Post", "status": "Sent", "message": "We heard you were ill, and we are praying for you to be well soon."},
	]),
	("Mit Correspondence Text Message", "message_title", [
		{"missionary": "Paul of Tarsus", "message_title": "Landed in Corinth", "mailing_list": "Christmas cards", "status": "Sent", "sent_on": -10, "message": "We landed safely in Corinth. Thank you for praying for the trip. Paul"},
		{"missionary": "Paul of Tarsus", "message_title": "Pray for the visa office", "mailing_list": "Christmas cards", "status": "Scheduled", "send_on": 2, "message": "The visa office decides tomorrow. Please pray for favour. Paul"},
	]),
	("Mit Correspondence Testimonies", "testimony_title", [
		{"missionary": "Paul of Tarsus", "testimony_title": "Lydia's household believed", "kind": "Testimony", "testimony_date": -200, "place": "Philippi", "can_share": "Public", "has_consent": 1,
		 "testimony": "<p>By the river on the sabbath, a seller of purple heard the gospel. The Lord opened her heart, and her whole household was baptized.</p>",
		 "uses": [{"used_on": -14, "piece": "Prayer Letter", "used_in": "Greetings from Greece"}]},
		{"missionary": "Paul of Tarsus", "testimony_title": "The ruler of the synagogue", "kind": "Testimony", "testimony_date": -40, "place": "Corinth", "can_share": "Ask First",
		 "testimony": "<p>Crispus, the ruler of the synagogue, believed on the Lord with all his house.</p>"},
		{"missionary": "Timothy Judean", "testimony_title": "A boy who read the Gospel of John", "kind": "Answered Prayer", "testimony_date": -20, "can_share": "Supporters Only",
		 "testimony": "<p>A boy found a Gospel of John on the bus, read it twice, and came to the Bible study to ask about it.</p>"},
	]),
	("Mit Correspondence Sending Plan", "plan_title", [
		{"missionary": "Paul of Tarsus", "plan_title": "Monthly prayer letter",   "piece": "Prayer Letter",  "frequency": "Monthly",   "start_on": -60},
		{"missionary": "Paul of Tarsus", "plan_title": "Christmas cards",         "piece": "Greeting Cards", "occasion": "Christmas", "frequency": "Yearly", "start_on": 3, "mailing_list": "Christmas cards"},
		{"missionary": "Timothy Judean", "plan_title": "Quarterly newsletter",    "piece": "Newsletter",     "frequency": "Quarterly", "start_on": -10},
	]),
	# The Contacts lists that are not a kind of contact on their own. A giver and the members of a
	# household are names in All Contacts.
	("Mit Contacts Home Team", "contact_name", [
		{"missionary": "Paul of Tarsus",  "contact_name": "Tychicus of Asia",  "role": "Stateside Representative", "responsibilities": "Carries his letters and tells the churches how he is doing.", "email": "tychicus@example.com"},
		{"missionary": "Paul of Tarsus",  "contact_name": "Carpus of Troas",   "role": "Mail Forwarding",          "responsibilities": "Keeps the cloak, the books and the parchments until they are sent for."},
		{"missionary": "Paul of Tarsus",  "contact_name": "Tertius the Scribe", "role": "Newsletter",               "responsibilities": "Writes out the letters as they are spoken."},
		{"missionary": "Timothy Judean",  "contact_name": "Epaphras of Colossae", "role": "Prayer Coordinator",    "responsibilities": "Always labouring fervently in prayers for the church.", "holds_power_of_attorney": 1},
	]),
	("Mit Contacts Reference", "contact_name", [
		{"missionary": "Silas Antiochan", "contact_name": "Elders at Jerusalem",              "relationship": "Sent him out with the letter to Antioch", "reference_for": "Agency Application", "status": "Requested", "requested_on": -20, "due_date": 5},
		{"missionary": "Timothy Judean",  "contact_name": "Brethren at Lystra and Iconium", "relationship": "Well reported of by them",                "reference_for": "Church Candidacy",   "requested_on": -900, "received_on": -880},
	]),
	("Mit Contacts Gift in Kind", "gift", [
		{"missionary": "Paul of Tarsus", "gift": "Care package from Philippi", "gift_type": "Care Package", "giver": "Church at Philippi", "received_on": -12, "estimated_value": 150, "currency": "EUR", "notes": "Sent by the hand of Epaphroditus: an odour of a sweet smell."},
		{"missionary": "Paul of Tarsus", "gift": "Cloak kept at Troas",        "gift_type": "Clothing",     "giver_name": "Carpus of Troas", "received_on": -200, "is_thanked": 1, "thanked_on": -190},
	]),
	("Mit Contacts Household", "household_name", [
		{"missionary": "Timothy Judean", "household_name": "The family at Lystra", "salutation": "Dear mother and grandmother", "country": "Türkiye", "mailing_address": "Lystra, Lycaonia", "members": ["Eunice Judean", "Lois Judean"]},
		{"missionary": "Barnabas Levi",  "household_name": "The house of Mary",    "salutation": "Dear Mary and Mark",          "country": "Israel",  "mailing_address": "Jerusalem, near the gate", "members": ["Mary of Jerusalem", "John Mark"]},
	]),
	("Mit Contacts Household Staff", "contact_name", [
		{"missionary": "Philip Evangelist", "contact_name": "Rhoda of Meroe",     "role": "House Helper", "status": "Active", "start_date": -300, "work_days": "Monday to Saturday, mornings", "pay": 120, "currency": "USD", "pay_frequency": "Monthly"},
		{"missionary": "Paul of Tarsus",    "contact_name": "Quartus of Corinth", "role": "Guard",        "status": "Active", "start_date": -500, "work_days": "Nights", "pay": 80, "currency": "EUR", "pay_frequency": "Weekly"},
		{"missionary": "Timothy Judean",    "contact_name": "Tryphena of Ephesus", "role": "Cook",        "status": "Former", "start_date": -400, "end_date": -30},
	]),
	("Mit Contacts Guest", "contact_name", [
		{"missionary": "Paul of Tarsus",    "contact_name": "Titus of Crete",      "guest_type": "Pastor",     "status": "Expected", "arrival_date": 6,   "departure_date": 20,  "room": "Upper room", "travel_details": "Sails from Crete to Cenchrea. Meet him at the harbour."},
		{"missionary": "Timothy Judean",    "contact_name": "Lois of Lystra",      "guest_type": "Family",     "status": "Left",     "arrival_date": -60, "departure_date": -45, "number_of_people": 2, "notes": "Came with his mother Eunice."},
		{"missionary": "Philip Evangelist", "contact_name": "Paul and his company", "guest_type": "Missionary", "status": "Expected", "arrival_date": 40,  "departure_date": 50,  "number_of_people": 8, "room": "The whole house", "dietary_needs": "Agabus eats no meat."},
	]),
	# Resources on the road: places of their own, not at a church, that the church map can pin.
	("Mit Directory Camping RV", "place_name", [
		{"place_name": "Elim Springs RV Park", "place_type": "RV Park",     "city": "Amarillo",   "state_province": "TX", "country": "United States", "latitude": 35.2220, "longitude": -101.8313, "sites": 40, "max_length": 45, "cost_per_night": 35, "electric_hookup": 1, "water_hookup": 1, "sewer_hookup": 1, "dump_station": 1},
		{"place_name": "Mamre Oaks Camp",      "place_type": "Public Land", "city": "Quartzsite", "state_province": "AZ", "country": "United States", "latitude": 33.6639, "longitude": -114.2299, "max_length": 40, "dump_station": 1, "notes": "Free camping for up to 14 days."},
	]),
	("Mit Directory Spring Water", "place_name", [
		{"place_name": "Marah Spring",           "place_type": "Public Drinking Spring", "city": "Asheville",         "state_province": "NC", "country": "United States", "latitude": 35.5951, "longitude": -82.5515, "is_tested": 1, "tested_on": -30, "access": "Pull off on the right past the bridge. The pipe runs all year."},
		{"place_name": "Beersheba Artesian Well", "place_type": "Public Drinking Spring", "city": "Saratoga Springs", "state_province": "NY", "country": "United States", "latitude": 43.0831, "longitude": -73.7846, "access_hours": "Dawn to dusk"},
	]),
	("Mit Directory Food Pantries", "place_name", [
		{"place_name": "Bread of Life Food Pantry", "run_by": "Bread of Life Ministries", "city": "Springfield", "state_province": "MO", "country": "United States", "latitude": 37.2090, "longitude": -93.2923, "open_hours": "Tuesday and Thursday, 9 to 12", "eligibility": "Anyone in need"},
		{"place_name": "Manna House Food Bank",     "run_by": "Manna House",              "city": "Knoxville",   "state_province": "TN", "country": "United States", "latitude": 35.9606, "longitude": -83.9207, "open_hours": "Saturday, 8 to 11", "eligibility": "Families in the county and travelers passing through", "requires_id": 1},
	]),
	("Mit Directory Embassies", "place_name", [
		{"place_name": "United States Embassy Athens", "place_type": "Embassy", "country_represented": "United States", "city": "Athens", "country": "Greece", "latitude": 37.9757, "longitude": 23.7505, "services": "Passports, visas and help for citizens in an emergency", "appointment_required": 1},
	]),
	("Mit Directory Christian Camps", "place_name", [
		{"place_name": "Mount Hermon Bible Camp", "place_type": "Bible Camp", "affiliation": "Independent Baptist", "city": "Asheville", "state_province": "NC", "country": "United States", "latitude": 35.6310, "longitude": -82.4710, "capacity": 220, "season": "Summer, and retreats all year", "hosts_missionaries": 1, "missionary_discount": 1},
	]),
	("Mit Directory Hospitals", "place_name", [
		{"place_name": "Good Samaritan Mission Hospital", "place_type": "Mission Hospital", "city": "Meroe", "country": "Ethiopia", "has_emergency_room": 1, "languages": "Amharic, English", "missionary_discount": 1},
	]),
	("Mit Directory Laundromats", "place_name", [
		{"place_name": "Siloam Wash and Fold", "city": "Amarillo", "state_province": "TX", "country": "United States", "latitude": 35.1990, "longitude": -101.8450, "open_hours": "Every day, 6 to 10", "washers": 30, "dryers": 24, "cost_per_load": 3, "accepts_cards": 1, "has_wifi": 1},
	]),
	("Mit Directory Rest Areas", "place_name", [
		{"place_name": "Bethel Hill Rest Area", "place_type": "Rest Area", "highway": "I-40", "direction": "Eastbound", "city": "Conway", "state_province": "AR", "country": "United States", "latitude": 35.0887, "longitude": -92.4421, "restrooms": 1, "potable_water": 1, "overnight_parking": 1},
	]),
]

# The outreach of Paul in Corinth, Timothy in Ephesus, Silas in Berea and Philip in Meroe, in the order the records link to each other.
_OUTREACH_RECORDS = [
	("Mit Outreach Project", "project_name", [
		{"missionary": "Timothy Judean", "project_name": "Ephesus evening school", "project_type": "School", "status": "Active", "church": "Ephesus Baptist Church", "country": "Türkiye", "city": "Ephesus", "start_date": -220, "target_date": 200, "description": "<p>Reading and Bible classes each evening in the school of Tyrannus.</p>", "notes": "The hall is ours from the fifth to the tenth hour."},
		{"missionary": "Silas Antiochan", "project_name": "Berea youth camp", "project_type": "Camp", "status": "On Hold", "church": "Berea Baptist Church", "country": "Greece", "city": "Berea", "start_date": -120, "target_date": 150, "notes": "Waiting for a new camp site."},
	]),
	("Mit Outreach Partner", "role_in_project", [
		{"project": "Ephesus evening school", "partner_type": "Organization", "status": "Active", "organization": "Antioch Sending Society", "role_in_project": "Pays the rent of the hall", "start_date": -220, "notes": "Renewed each year."},
		{"project": "Ephesus evening school", "partner_type": "Missionary", "status": "Active", "partner_missionary": "Paul of Tarsus", "role_in_project": "Teaches the leaders' class", "start_date": -200},
		{"project": "Berea youth camp", "partner_type": "Church", "status": "Ended", "church": "Berea Baptist Church", "role_in_project": "Lent the camp site", "start_date": -120, "end_date": -30, "notes": "The site was sold."},
	]),
	("Mit Outreach Activity", "activity_name", [
		{"missionary": "Timothy Judean", "project": "Ephesus evening school", "church": "Ephesus Baptist Church", "activity_name": "Evening reading class", "activity_type": "Class", "frequency": "Weekly", "activity_date": -6, "location": "School of Tyrannus", "attendance": 22, "notes": "Four came for the first time."},
		{"missionary": "Timothy Judean", "project": "Ephesus evening school", "church": "Ephesus Baptist Church", "activity_name": "Open day at the school", "activity_type": "Outreach", "frequency": "One-time", "activity_date": -75, "location": "School of Tyrannus", "attendance": 65},
		{"missionary": "Timothy Judean", "church": "Ephesus Baptist Church", "activity_name": "Visits by the theater", "activity_type": "Visitation", "frequency": "Weekly", "activity_date": -130, "location": "The theater quarter", "attendance": 18},
		{"missionary": "Silas Antiochan", "project": "Berea youth camp", "church": "Berea Baptist Church", "activity_name": "Camp work day", "activity_type": "Construction", "frequency": "One-time", "activity_date": -105, "location": "The old camp site", "attendance": 14},
		{"missionary": "Paul of Tarsus", "project": "Corinth church plant", "church": "Corinth Baptist Church", "activity_name": "Harvest supper for the neighbors", "activity_type": "Outreach", "frequency": "Annual", "activity_date": -165, "location": "House of Justus", "attendance": 85},
		{"missionary": "Paul of Tarsus", "project": "Corinth church plant", "church": "Corinth Baptist Church", "activity_name": "Baptism service at the spring", "activity_type": "Service", "frequency": "One-time", "activity_date": -200, "location": "The spring of Peirene", "attendance": 55},
		{"missionary": "Philip Evangelist", "activity_name": "Reading Isaiah with travelers", "activity_type": "Bible Study", "frequency": "Weekly", "activity_date": -250, "location": "The road to Gaza", "attendance": 9},
	]),
	("Mit Outreach Target Area", "area_name", [
		{"missionary": "Paul of Tarsus",    "area_name": "Cenchrea",      "area_type": "Town",         "country": "Greece",   "city": "Cenchrea", "status": "Group Started", "population": 4000, "language": "Greek",   "religion": "Pagan temples", "project": "Corinth church plant", "engaged_on": -300},
		{"missionary": "Paul of Tarsus",    "area_name": "Lechaion port", "area_type": "Neighborhood", "country": "Greece",   "city": "Corinth",  "status": "Engaged",       "population": 2500, "language": "Greek",   "project": "Corinth church plant", "engaged_on": -90},
		{"missionary": "Philip Evangelist", "area_name": "Meroe villages", "area_type": "People Group", "country": "Ethiopia", "city": "Meroe",   "status": "Unreached",     "population": 30000, "language": "Amharic"},
		{"missionary": "Timothy Judean", "area_name": "Theater quarter", "area_type": "Neighborhood", "country": "Türkiye", "state_province": "Izmir", "city": "Ephesus", "status": "Church Planted", "population": 12000, "language": "Greek", "religion": "Worship of Diana", "project": "Ephesus evening school", "engaged_on": -210, "church": "Ephesus Baptist Church", "notes": "<p>The silversmiths are against us, but many come to the evening classes.</p>"},
		{"missionary": "Silas Antiochan", "area_name": "Villages below Berea", "area_type": "Village", "country": "Greece", "state_province": "Macedonia", "city": "Berea", "status": "Engaged", "population": 1800, "language": "Greek", "engaged_on": -60},
	]),
	("Mit Outreach Lesson", "lesson_title", [
		{"missionary": "Paul of Tarsus", "lesson_title": "Who is Jesus?",         "subject": "Evangelism",    "level": "Seeker",       "language": "Greek", "status": "Ready", "series": "First steps", "lesson_number": 1, "scripture": "John 1:1-18", "content": "<p>Read the passage together and ask: who does John say Jesus is?</p>"},
		{"missionary": "Paul of Tarsus", "lesson_title": "Baptism and the church", "subject": "New Believers", "level": "New Believer", "language": "Greek", "status": "Ready", "series": "First steps", "lesson_number": 2, "scripture": "Romans 6:1-11"},
		{"missionary": "Paul of Tarsus", "lesson_title": "The work of an elder",   "subject": "Leadership",    "level": "Leader",       "language": "Greek", "status": "Draft", "scripture": "1 Timothy 3:1-7"},
		{"missionary": "Timothy Judean", "lesson_title": "How to pray", "subject": "Discipleship", "level": "Growing", "language": "Greek", "status": "Ready", "series": "First steps", "lesson_number": 3, "scripture": "Matthew 6:5-15", "link": "https://example.com/lessons/how-to-pray", "content": "<p>Read the Lord's Prayer, then pray it together one line at a time.</p>"},
	]),
	("Mit Outreach National Leader", "leader_name", [
		{"missionary": "Paul of Tarsus", "leader_name": "Stephanas", "role": "Pastor",       "church": "Corinth Baptist Church", "status": "Leading", "training_started_on": -600, "notes": "<p>The firstfruits of Achaia; his household serves the saints.</p>"},
		{"missionary": "Paul of Tarsus", "leader_name": "Phoebe",    "role": "Group Leader", "target_area": "Cenchrea", "status": "Serving", "training_started_on": -250},
		{"missionary": "Timothy Judean", "leader_name": "Tychicus", "role": "Teacher", "church": "Ephesus Baptist Church", "target_area": "Theater quarter", "status": "Training Others", "phone": "+90 232 000 121", "email": "tychicus@example.com", "training_started_on": -500, "notes": "<p>A beloved brother and faithful minister.</p>"},
		{"missionary": "Timothy Judean", "leader_name": "Trophimus", "role": "Evangelist", "church": "Ephesus Baptist Church", "status": "Learning", "phone": "+90 232 000 122", "email": "trophimus.leader@example.com", "training_started_on": -80},
	]),
	("Mit Outreach Group", "group_name", [
		{"missionary": "Paul of Tarsus", "group_name": "Cenchrea house group", "group_type": "House Church", "project": "Corinth church plant", "target_area": "Cenchrea", "status": "Meeting", "meeting_day": "Sunday", "meeting_time": "17:00:00", "place": "Phoebe's house", "national_leader": "Phoebe", "lesson": "Baptism and the church", "started_on": -240, "members": [
			{"member_name": "Phoebe",   "is_believer": 1, "is_baptized": 1, "joined_on": -240},
			{"member_name": "Tertius",  "is_believer": 1, "is_baptized": 0, "joined_on": -120},
			{"member_name": "Quartus",  "is_believer": 0, "is_baptized": 0, "joined_on": -30},
		]},
		{"missionary": "Paul of Tarsus", "group_name": "Dockworkers' Bible study", "group_type": "Men", "project": "Corinth church plant", "target_area": "Lechaion port", "status": "Starting", "meeting_day": "Wednesday", "place": "The fish market", "leader_name": "Gaius", "lesson": "Who is Jesus?", "started_on": -14, "members": [
			{"member_name": "Gaius", "is_believer": 1, "is_baptized": 1, "joined_on": -14},
		]},
		{"missionary": "Timothy Judean", "group_name": "Women's prayer by the river", "group_type": "Women", "project": "Ephesus evening school", "target_area": "Theater quarter", "status": "Meeting", "meeting_day": "Friday", "meeting_time": "09:30:00", "place": "Eunice's house", "leader_name": "Eunice", "lesson": "How to pray", "started_on": -150, "notes": "<p>They bring their neighbors, and the group is ready to become two.</p>", "members": [
			{"member_name": "Eunice", "phone": "+90 232 000 123", "is_believer": 1, "is_baptized": 1, "joined_on": -150},
			{"member_name": "Priscilla", "is_believer": 1, "is_baptized": 1, "joined_on": -140},
			{"member_name": "Damaris", "is_believer": 1, "is_baptized": 0, "joined_on": -45},
		]},
	]),
	("Mit Outreach Campaign", "campaign_name", [
		{"missionary": "Paul of Tarsus",    "campaign_name": "Harbor meetings",          "campaign_type": "Evangelistic Meetings", "project": "Corinth church plant", "target_area": "Lechaion port", "status": "Done",    "start_date": -45, "end_date": -40, "place": "Lechaion harbor square", "attendance": 180, "workers": 12},
		{"missionary": "Paul of Tarsus",    "campaign_name": "Children's week in Cenchrea", "campaign_type": "Vacation Bible School", "project": "Corinth church plant", "target_area": "Cenchrea", "status": "Planned", "start_date": 40, "end_date": 44, "place": "Phoebe's courtyard"},
		{"missionary": "Philip Evangelist", "campaign_name": "Film nights in Meroe",     "campaign_type": "Film Showing", "target_area": "Meroe villages", "status": "Planned", "start_date": 75, "end_date": 78},
		{"missionary": "Timothy Judean", "campaign_name": "Clinic week in the theater quarter", "campaign_type": "Medical Outreach", "project": "Ephesus evening school", "target_area": "Theater quarter", "status": "Done", "start_date": -70, "end_date": -66, "place": "School of Tyrannus", "attendance": 140, "workers": 9, "description": "<p>Free checkups by Luke, with a Gospel for each family.</p>", "notes": "<p>Bring more reading glasses next time.</p>"},
		{"missionary": "Timothy Judean", "campaign_name": "Street meetings at the harbor road", "campaign_type": "Street Evangelism", "target_area": "Theater quarter", "status": "Planned", "start_date": 12, "end_date": 14, "place": "Harbor road"},
	]),
	("Mit Outreach Decision", "person_name", [
		{"missionary": "Paul of Tarsus", "person_name": "Erastus",  "decision_type": "Salvation",    "decision_date": -43, "status": "Discipled",    "follow_up_by": "Stephanas", "campaign": "Harbor meetings", "project": "Corinth church plant", "target_area": "Lechaion port"},
		{"missionary": "Paul of Tarsus", "person_name": "Chloe",    "decision_type": "Salvation",    "decision_date": -42, "status": "Following Up", "follow_up_by": "Phoebe",    "campaign": "Harbor meetings", "project": "Corinth church plant"},
		{"missionary": "Paul of Tarsus", "person_name": "Tertius",  "decision_type": "Salvation",    "decision_date": -110, "status": "Following Up", "group": "Cenchrea house group", "target_area": "Cenchrea"},
		{"missionary": "Paul of Tarsus", "person_name": "Achaicus", "decision_type": "Rededication", "decision_date": -20, "status": "Not Yet", "project": "Corinth church plant"},
		{"missionary": "Timothy Judean", "person_name": "Damaris", "decision_type": "Salvation", "decision_date": -68, "status": "Discipled", "phone": "+90 232 000 124", "follow_up_by": "Eunice", "campaign": "Clinic week in the theater quarter", "group": "Women's prayer by the river", "project": "Ephesus evening school", "target_area": "Theater quarter", "notes": "<p>Came for her son's checkup and stayed to hear the gospel.</p>"},
		{"missionary": "Timothy Judean", "person_name": "Alexander", "decision_type": "Salvation", "decision_date": -67, "status": "Following Up", "phone": "+90 232 000 125", "follow_up_by": "Trophimus", "campaign": "Clinic week in the theater quarter", "project": "Ephesus evening school"},
		{"missionary": "Timothy Judean", "person_name": "Epaenetus", "decision_type": "Call to Ministry", "decision_date": -6, "status": "Not Yet", "phone": "+90 232 000 126", "follow_up_by": "Tychicus", "activity": "Evening reading class", "project": "Ephesus evening school"},
		{"missionary": "Timothy Judean", "person_name": "Demetrius", "decision_type": "Salvation", "decision_date": -74, "status": "Lost Contact", "follow_up_by": "Trophimus", "activity": "Open day at the school", "project": "Ephesus evening school"},
	]),
	("Mit Outreach Follow Up", ("person_name", "result"), [
		{"decision": "Chloe",     "person_name": "Chloe",     "follow_up_date": -30, "method": "Visit",   "result": "Not Home", "next_follow_up_on": -13},
		{"decision": "Chloe",     "person_name": "Chloe",     "follow_up_date": -12, "method": "Visit",   "result": "Wants a Bible Study", "next_follow_up_on": -2, "notes": "<p>Her household wants to read Mark together.</p>"},
		{"decision": "Tertius",   "person_name": "Tertius",   "follow_up_date": -8,  "method": "Call",    "result": "Reached", "done_by": "Phoebe", "next_follow_up_on": 6},
		{"decision": "Erastus",   "person_name": "Erastus",   "follow_up_date": -41, "method": "Meeting", "result": "Reached", "notes": "<p>He asked to be baptized.</p>"},
		{"decision": "Damaris",   "person_name": "Damaris",   "follow_up_date": -66, "method": "Visit",   "result": "Wants a Bible Study"},
		{"decision": "Alexander", "person_name": "Alexander", "follow_up_date": -20, "method": "Message", "result": "Reached", "next_follow_up_on": 2},
		{"decision": "Demetrius", "person_name": "Demetrius", "follow_up_date": -60, "method": "Visit",   "result": "Asked Not to Return", "notes": "<p>His trade is making silver shrines.</p>"},
	]),
	("Mit Outreach Baptism", "person_name", [
		{"missionary": "Paul of Tarsus", "decision": "Erastus", "person_name": "Erastus", "baptism_date": -20, "church": "Corinth Baptist Church", "baptized_by": "Stephanas", "place": "The spring of Peirene", "testimony": "The city treasurer, who heard the gospel at the harbor."},
		{"missionary": "Timothy Judean", "decision": "Damaris", "person_name": "Damaris", "baptism_date": -25, "church": "Ephesus Baptist Church", "baptized_by": "Tychicus", "place": "The river Cayster", "group": "Women's prayer by the river", "testimony": "She heard the gospel at the clinic week.", "notes": "<p>Her whole household came to see it.</p>"},
	]),
	("Mit Outreach Discipleship", "disciple_name", [
		{"missionary": "Paul of Tarsus", "disciple_name": "Erastus", "decision": "Erastus", "national_leader": "Stephanas", "mentor": "Stephanas", "status": "Active", "start_date": -40, "next_meeting_on": 3, "current_lesson": "Baptism and the church", "lessons_done": 4, "lessons_total": 10},
		{"missionary": "Paul of Tarsus", "disciple_name": "Tertius", "decision": "Tertius", "national_leader": "Phoebe", "mentor": "Phoebe", "status": "Active", "start_date": -100, "next_meeting_on": 5, "current_lesson": "Who is Jesus?", "lessons_done": 7, "lessons_total": 10},
		{"missionary": "Timothy Judean", "disciple_name": "Damaris", "decision": "Damaris", "mentor": "Eunice", "status": "Completed", "start_date": -64, "end_date": -8, "current_lesson": "How to pray", "lessons_done": 8, "lessons_total": 8, "notes": "<p>She now helps to lead the women's prayer.</p>"},
		{"missionary": "Timothy Judean", "disciple_name": "Alexander", "decision": "Alexander", "national_leader": "Tychicus", "mentor": "Tychicus", "status": "Active", "start_date": -30, "next_meeting_on": -4, "current_lesson": "How to pray", "lessons_done": 3, "lessons_total": 8},
	]),
	("Mit Outreach Training Session", "session_title", [
		{"missionary": "Paul of Tarsus", "session_title": "Leading a house church", "topic": "Teaching and caring for a group", "session_date": -10, "status": "Held", "place": "House of Justus", "lesson": "The work of an elder", "project": "Corinth church plant", "attendees": [
			{"national_leader": "Stephanas", "attended": 1},
			{"national_leader": "Phoebe",    "attended": 1},
		]},
		{"missionary": "Paul of Tarsus", "session_title": "Following up new believers", "session_date": 20, "status": "Planned", "place": "House of Justus", "project": "Corinth church plant", "attendees": [
			{"national_leader": "Stephanas", "attended": 0},
			{"national_leader": "Phoebe",    "attended": 0},
		]},
		{"missionary": "Timothy Judean", "session_title": "Teaching a reading class", "topic": "Reading and the Gospel of John", "session_date": 9, "status": "Planned", "place": "School of Tyrannus", "lesson": "How to pray", "project": "Ephesus evening school", "notes": "<p>Bring the new primers.</p>", "attendees": [
			{"national_leader": "Tychicus", "attended": 0},
			{"national_leader": "Trophimus", "attended": 0},
		]},
	]),
	("Mit Outreach Distribution", "material", [
		{"missionary": "Paul of Tarsus",    "material": "Gospel of Mark in Greek", "material_type": "Gospel Portion", "quantity": 300, "language": "Greek",   "distribution_date": -44, "place": "Lechaion harbor", "target_area": "Lechaion port", "campaign": "Harbor meetings", "project": "Corinth church plant"},
		{"missionary": "Philip Evangelist", "material": "Isaiah scroll copies",    "material_type": "Book",           "quantity": 40,  "language": "Amharic", "distribution_date": -15, "place": "The road to Gaza"},
		{"missionary": "Timothy Judean", "material": "Gospel of John in Greek", "material_type": "Gospel Portion", "quantity": 120, "language": "Greek", "distribution_date": -68, "place": "School of Tyrannus", "target_area": "Theater quarter", "campaign": "Clinic week in the theater quarter", "project": "Ephesus evening school", "notes": "<p>One for each family at the clinic.</p>"},
	]),
	("Mit Outreach Milestone", "milestone_title", [
		{"project": "Corinth church plant",  "milestone_title": "First baptisms",           "status": "Done",    "target_date": -60, "done_on": -20},
		{"project": "Corinth church plant",  "milestone_title": "Elders appointed",         "status": "Planned", "target_date": 180},
		{"project": "Corinth church plant",  "milestone_title": "A building of our own",    "status": "Late",    "target_date": -30, "description": "The house of Justus is full each first day."},
		{"project": "Meroe Bible institute", "milestone_title": "First evening class",      "status": "Planned", "target_date": 90},
		{"project": "Ephesus evening school", "milestone_title": "Twenty adults reading", "status": "Done", "target_date": -20, "done_on": -15, "description": "Reading the Gospel of John on their own."},
		{"project": "Ephesus evening school", "milestone_title": "A leader for each class", "status": "Planned", "target_date": 70},
	]),
]

# The missionaries' own funds: (fund, missionary). The install makes the shared General Support fund.
_FUNDS = [
	("Field Fund",   "Paul of Tarsus"),
	("Vehicle Fund", "Philip Evangelist"),
]

# This year's budget lines: (missionary, fund, category, amount, notes)
_BUDGETS = [
	("Paul of Tarsus",    "General Support", "Housing",  3600, "Rent in Corinth, twelve months."),
	("Paul of Tarsus",    "Field Fund",      "Ministry", 2400, None),
	("Silas Antiochan",   "General Support", "Travel",   4800, None),
	("Philip Evangelist", "Vehicle Fund",    "Travel",   1500, None),
	("Paul of Tarsus",    "General Support", "Office",   500,  None),
	("Paul of Tarsus",    "General Support", "Family",   900,  None),
	("Timothy Judean",    "General Support", "Ministry", 600,  "Books for the evening school."),
]
# (days ago, missionary, Income or Expense, fund, amount, description)
_LEDGER = [
	(20, "Paul of Tarsus",    "Income",  "General Support", 12,   "Bank interest"),
	(18, "Paul of Tarsus",    "Expense", "General Support", 300,  "Rent in Corinth"),
	(12, "Silas Antiochan",   "Income",  "General Support", 35,   "Love offering at Berea"),
	(10, "Silas Antiochan",   "Expense", "General Support", 210,  "Fuel and lodging on deputation"),
	(5,  "Philip Evangelist", "Expense", "Vehicle Fund",    450,  "New tyres for the Land Cruiser"),
]

# Where the missionaries keep their money, Timothy's fund and gift page, gifts and expenses that name their
# accounts, transfers, claims, statements for Paul's supporters, the agency's statements for Paul's last three
# months, and accounts checked against their statements. A gift names its pledge or recurring gift by its giver.
# Day offsets count from today; a statement's months count back from this one.
_STEWARDSHIP_RECORDS = [
	("Mit Stewardship Account", "account_name", [
		{"missionary": "Paul of Tarsus",  "account_name": "Antioch Sending Society account", "account_type": "Agency", "institution": "Antioch Sending Society", "currency": "USD", "opening_balance": 1500, "opening_date": -200},
		{"missionary": "Paul of Tarsus",  "account_name": "Bank of Corinth",                 "account_type": "Bank",   "institution": "Bank of Corinth", "last_four": "4410", "currency": "USD", "opening_balance": 300, "opening_date": -200},
		{"missionary": "Paul of Tarsus",  "account_name": "Cash at home",                    "account_type": "Cash",   "currency": "USD"},
		{"missionary": "Barnabas Levi",   "account_name": "Bank of Salamis",                 "account_type": "Bank",   "institution": "Bank of Salamis", "currency": "USD", "opening_balance": 800, "opening_date": -100},
		{"missionary": "Timothy Judean", "account_name": "Bank of Ephesus", "account_type": "Bank", "institution": "Bank of Ephesus", "last_four": "0712", "currency": "USD", "opening_balance": 650, "opening_date": -200, "notes": "<p>Eunice can sign for it when Timothy travels.</p>"},
	]),
	("Mit Stewardship Fund", "fund_name", [
		{"missionary": "Timothy Judean", "fund_name": "Evening School Fund", "description": "Books, lamps and rent for the evening school in Ephesus."},
	]),
	("Mit Stewardship Donation Page", "slug", [
		{"missionary": "Timothy Judean", "title": "The evening school in Ephesus", "slug": "evening-school", "is_active": 1, "fund": "Evening School Fund", "goal_amount": 3000, "currency": "USD", "minimum_amount": 5, "allow_recurring": 1, "description": "<p>Help forty adults learn to read the Gospel of John.</p>", "thank_you_message": "<p>Thank you. A student will read because of your gift.</p>"},
	]),
	("Mit Stewardship Recurring Donation", "notes", [
		{"missionary": "Timothy Judean", "supporter": "Phoebe of Cenchrea", "donation_page": "evening-school", "fund": "Evening School Fund", "amount": 25, "currency": "USD", "frequency": "Quarterly", "status": "Active", "start_date": -80, "next_payment_date": 11, "payment_method": "Bank Transfer", "notes": "For the books."},
	]),
	("Mit Stewardship Pledge", "notes", [
		{"missionary": "Timothy Judean", "supporter": "Onesiphorus Ephesian", "fund": "Evening School Fund", "amount": 300, "currency": "USD", "frequency": "One-time", "status": "Ended", "start_date": -190, "end_date": -100, "notes": "A one-time promise for the lamps, given in full."},
	]),
	("Mit Stewardship Donation", "reference", [
		{"missionary": "Paul of Tarsus", "supporter": "Aquila ben Pontus", "pledge": "Aquila ben Pontus", "fund": "General Support", "amount": 150, "currency": "USD", "donation_date": -4, "payment_method": "Bank Transfer", "deposited_to": "Bank of Corinth", "reference": "BOC-1204", "notes": "Sent to the bank here, not through the agency."},
		{"missionary": "Timothy Judean", "supporter": "Phoebe of Cenchrea", "recurring_donation": "Phoebe of Cenchrea", "is_recurring": 1, "fund": "Evening School Fund", "amount": 25, "currency": "USD", "donation_date": -10, "payment_method": "Bank Transfer", "deposited_to": "Bank of Ephesus", "reference": "BOE-0310"},
	]),
	("Mit Stewardship Expense", "description", [
		{"missionary": "Paul of Tarsus", "expense_date": -7, "category": "Housing", "amount": 300, "currency": "USD", "fund": "General Support", "paid_from": "Bank of Corinth", "description": "Rent for the house by the tentmakers' street"},
		{"missionary": "Paul of Tarsus", "expense_date": -7, "category": "Office", "amount": 45, "currency": "USD", "fund": "General Support", "paid_from": "Bank of Corinth", "description": "Paper and ink"},
		{"missionary": "Paul of Tarsus", "expense_date": -5, "category": "Family", "amount": 60, "currency": "USD", "fund": "General Support", "paid_from": "Cash at home", "description": "Food from the market"},
		{"missionary": "Paul of Tarsus", "expense_date": -4, "category": "Ministry", "amount": 40, "currency": "USD", "fund": "Field Fund", "paid_from": "Cash at home", "description": "Bread and oil for the Sunday meal"},
		{"missionary": "Barnabas Levi", "expense_date": -14, "category": "Insurance", "amount": 90, "currency": "USD", "fund": "General Support", "paid_from": "Bank of Salamis", "description": "Health insurance for the quarter"},
		{"missionary": "Timothy Judean", "expense_date": -65, "category": "Office", "amount": 80, "currency": "USD", "fund": "Evening School Fund", "paid_from": "Bank of Ephesus", "description": "Lamps for the evening school"},
		{"missionary": "Timothy Judean", "expense_date": -12, "category": "Ministry", "amount": 95, "currency": "USD", "fund": "Evening School Fund", "paid_from": "Bank of Ephesus", "description": "Primers for the reading class"},
	]),
	("Mit Stewardship Fund Transfer", "reason", [
		{"missionary": "Paul of Tarsus", "transfer_date": -8, "reason": "Money for the month in Corinth", "amount": 400, "currency": "USD", "from_fund": "General Support", "to_fund": "Field Fund", "from_account": "Antioch Sending Society account", "to_account": "Bank of Corinth"},
		{"missionary": "Paul of Tarsus", "transfer_date": -7, "reason": "Cash for the market", "amount": 150, "currency": "USD", "from_account": "Bank of Corinth", "to_account": "Cash at home", "notes": "Drawn at the bank by Aquila."},
	]),
	("Mit Stewardship Reimbursement", "claim_title", [
		{"missionary": "Barnabas Levi",   "claim_title": "Cyprus journey costs", "paid_by": "Agency", "organization": "Antioch Sending Society", "status": "Paid", "sent_on": -30, "paid_on": -12, "currency": "USD", "deposited_to": "Bank of Salamis", "expenses": ["Travel", "Housing"]},
		{"missionary": "Silas Antiochan", "claim_title": "Macedonia travel",      "paid_by": "Church", "church": "First Baptist Church of Antioch", "status": "Draft", "currency": "USD", "expenses": ["Travel"]},
		{"missionary": "Timothy Judean", "claim_title": "Primers for the school", "paid_by": "Other", "payer_name": "Eunice of Lystra", "status": "Sent", "sent_on": -9, "currency": "USD", "notes": "<p>She offered to pay for the first class.</p>", "expenses": ["Ministry"]},
	]),
	("Mit Stewardship Giving Statement", "supporter", [
		{"missionary": "Paul of Tarsus", "supporter": "Aquila ben Pontus", "from_date": -365, "to_date": 0, "status": "Draft", "message": "Thank you for your fellowship in the gospel this year."},
		{"missionary": "Paul of Tarsus", "supporter": "Lydia of Thyatira", "from_date": -365, "to_date": 0, "status": "Sent",  "message": "Your gifts came at the right time. Thank you."},
	]),
	("Mit Stewardship Agency Statement", "from_date", [
		{"missionary": "Paul of Tarsus", "organization": "Antioch Sending Society", "months_back": 1, "status": "Checked",    "support_received": 1700, "admin_fee": 170, "salary_paid": 1000, "currency": "USD"},
		{"missionary": "Paul of Tarsus", "organization": "Antioch Sending Society", "months_back": 2, "status": "Questioned", "support_received": 600, "admin_fee": 60, "salary_paid": 300, "currency": "USD", "notes": "The gifts on this statement are not recorded here yet."},
		{"missionary": "Paul of Tarsus", "organization": "Antioch Sending Society", "months_back": 3, "status": "Received", "support_received": 900, "admin_fee": 90, "salary_paid": 500, "other_deductions": 35, "currency": "USD"},
	]),
	# "off_by" is how far the statement is from the balance here on that day. Paul's agency account has none.
	("Mit Stewardship Reconciliation", "account", [
		{"missionary": "Paul of Tarsus", "account": "Bank of Corinth", "statement_date": -6,  "off_by": 45, "explanation": "The check to Achaia Net is not cashed yet."},
		{"missionary": "Paul of Tarsus", "account": "Cash at home",    "statement_date": -2,  "off_by": 20, "notes": "<p>Counted twice. A gift may not be recorded yet.</p>"},
		{"missionary": "Barnabas Levi",  "account": "Bank of Salamis", "statement_date": -10, "off_by": 0},
	]),
]

# The web app's own pages, menu and banner, what visitors sent in, and what missionaries share there.
# Loaded in this order, so the blocked domain is in place before its message arrives. A record
# with a "missionary" key is looked up per missionary; "photos" are sample letter images.
_WEB_APP_RECORDS = [
	("Mit Web App Blocked Sender", "sender", [
		{"sender": "@spam.example", "reason": "Sent offers through the contact form."},
	]),
	("Mit Web App Page", "route", [
		{"page_title": "About us",         "route": "about",    "is_published": 1, "summary": "Who we are and the missionaries we send.", "cover_image": "road", "content": "<p>We are a fellowship of Baptist churches sending missionaries to plant churches where Christ is not yet named.</p>"},
		{"page_title": "What we believe",  "route": "beliefs",  "is_published": 1, "summary": "The faith once delivered unto the saints.", "content": "<p>We believe the Bible is the inspired Word of God, and that salvation is by grace through faith in Christ alone.</p>"},
		{"page_title": "Start a partnership", "route": "partner", "is_published": 0, "summary": "How a church can take on a missionary.", "content": "<p>A draft for the missions committee to finish.</p>"},
	]),
	("Mit Web App Menu Link", "label", [
		{"label": "About us",         "location": "Header", "position": 1, "link_to": "Page",         "page": "about"},
		{"label": "Give",             "location": "Header", "position": 2, "link_to": "Site Section", "section": "Give"},
		{"label": "What we believe",  "location": "Footer", "position": 1, "link_to": "Page",         "page": "beliefs"},
		{"label": "Church Directory", "location": "Footer", "position": 2, "link_to": "Site Section", "section": "Church Directory"},
		{"label": "Missions conference", "location": "Footer", "position": 3, "link_to": "Address", "url": "https://berea.example.com/missions", "open_in_new_tab": 1},
	]),
	("Mit Web App Announcement", "message", [
		{"message": "Missions conference at Berea this Sunday, 10 AM", "tone": "Notice", "starts_on": -2, "ends_on": 5, "link_label": "Find out more", "link_url": "https://berea.example.com/missions"},
		{"message": "The Bible campaign passed half its goal. Thank you!", "tone": "Celebration", "starts_on": -12, "ends_on": -1},
		{"message": "Run for the Ephesus school: choose who to cheer on", "tone": "Notice", "starts_on": -1, "ends_on": 20},
	]),
	("Mit Web App Contact Message", "email", [
		{"sender_name": "Erastus of Corinth", "email": "erastus@example.com", "subject": "Taking on a missionary", "message": "Our church would like to support a missionary. Where do we start?"},
		{"missionary": "Paul of Tarsus", "sender_name": "Gaius of Corinth", "email": "gaius@example.com", "subject": "A visit in the spring", "message": "Could you report to our church when you are home in the spring?", "status": "Replied", "replied_on": -1},
		{"sender_name": "Best Deals", "email": "deals@spam.example", "subject": "Cheap followers", "message": "Buy followers for your church today."},
		{"missionary": "Timothy Judean", "sender_name": "Phoebe of Cenchrea", "email": "phoebe@example.com", "phone": "+30 555 0170", "supporter": "Phoebe of Cenchrea", "subject": "Books for the school", "message": "May I send a box of primers with the team in the spring?", "notes": "Ask the team what the bags can hold."},
	]),
	("Mit Web App Subscription", "email", [
		{"missionary": "Paul of Tarsus",  "full_name": "Tertius the Scribe", "email": "tertius@example.com", "status": "Confirmed"},
		{"missionary": "Paul of Tarsus",  "full_name": "Erastus of Corinth", "email": "erastus@example.com"},
		{"missionary": "Silas Antiochan", "full_name": "Sopater of Berea",   "email": "sopater@example.com", "status": "Confirmed"},
		{"missionary": "Timothy Judean", "full_name": "Demas of Thessalonica", "email": "demas.reader@example.com", "status": "Unsubscribed", "unsubscribed_on": -5},
	]),
	("Mit Web App Story", "story_title", [
		{"missionary": "Paul of Tarsus",    "story_title": "A household baptized in Corinth", "story_date": -9, "is_published": 1, "has_consent": 1, "project": "Corinth church plant", "cover_image": "harbour", "summary": "Crispus, the ruler of the synagogue, believed with all his house.", "story": "<p>Many of the Corinthians hearing believed, and were baptized.</p>"},
		{"missionary": "Philip Evangelist", "story_title": "The first Bible class in Meroe",  "story_date": -4, "cover_image": "class", "summary": "Twelve men came on the first evening.", "story": "<p>Waiting for the men in the photo to agree before it is shared.</p>"},
		{"missionary": "Timothy Judean", "story_title": "Damaris and her household", "story_date": -6, "is_published": 1, "has_consent": 1, "project": "Ephesus evening school", "decision": "Damaris", "baptism": "Damaris", "cover_image": "village", "summary": "She came for a checkup and stayed to hear the gospel.", "story": "<p>Her whole household came to the river to see her baptized.</p>"},
	]),
	("Mit Web App Gallery", "gallery_title", [
		{"missionary": "Paul of Tarsus",  "gallery_title": "Corinth, this autumn", "gallery_date": -14, "is_published": 1, "description": "The city, the harbour and the market where Paul teaches.", "photos": [("harbour", "The harbour at Cenchreae"), ("market", "The market in Corinth"), ("hills", "The hills above the city")]},
		{"missionary": "Silas Antiochan", "gallery_title": "On the road to Macedonia", "gallery_date": -20, "photos": [("road", "The road out of Antioch"), ("village", "A village where the team stayed")]},
		{"missionary": "Timothy Judean", "gallery_title": "Evenings at the school", "gallery_date": -7, "is_published": 1, "campaign": "Run for the Ephesus school", "trip": "Ephesus Outreach", "description": "The reading class and the street outside.", "photos": [("class", "The reading class"), ("market", "The street by the school")]},
	]),
	("Mit Web App Campaign Update", "update_title", [
		{"campaign": "A Bible for every new believer", "update_title": "The first 100 Bibles are printed", "posted_on": -1, "image": "class", "update": "<p>The printer in Addis Ababa finished the first 100 this week.</p>"},
	]),
	("Mit Web App Campaign Match", "matcher_name", [
		{"campaign": "A meeting place in Corinth", "matcher_name": "A friend in Berea",   "cap": 1000, "match_ratio": 1, "starts_on": -30, "currency": "USD"},
		{"campaign": "A meeting place in Corinth", "matcher_name": "The Antioch elders", "cap": 500,  "match_ratio": 1, "starts_on": -30, "currency": "USD"},
		{"campaign": "A meeting place in Corinth", "matcher_name": "Lydia's household", "supporter": "Lydia of Thyatira", "cap": 300, "match_ratio": 0.5, "starts_on": -10, "currency": "USD", "notes": "She will send it to the bank when the match is met."},
	]),
	("Mit Web App Short Link", "slug", [
		{"missionary": "Paul of Tarsus",  "slug": "paul",       "link_to": "Missionary Profile", "profile_page": "Paul of Tarsus"},
		{"missionary": "Silas Antiochan", "slug": "give-silas", "link_to": "Gift Page",          "donation_page": "send-silas"},
		{"slug": "about", "link_to": "Page", "page": "about"},
		{"missionary": "Timothy Judean", "slug": "run", "link_to": "Campaign", "campaign": "Run for the Ephesus school"},
		{"slug": "conference", "link_to": "Address", "url": "https://berea.example.com/missions"},
	]),
	("Mit Web App Endorsement", "endorser_name", [
		{"missionary": "Paul of Tarsus",  "endorser_name": "Sopater",              "endorser_role": "Pastor",                 "church": "Berea Baptist Church", "status": "Approved", "given_on": -40, "quote": "Paul reasoned with us out of the scriptures, and our church has prayed for him every week since."},
		{"missionary": "Silas Antiochan", "endorser_name": "Jason of Thessalonica", "endorser_role": "Missions committee chair", "given_on": -3, "quote": "Silas stood with us when the city was in an uproar. We commend him to every church."},
		{"missionary": "Timothy Judean", "endorser_name": "John", "endorser_role": "Pastor", "church": "Ephesus Baptist Church", "status": "Approved", "given_on": -15, "photo": "hills", "quote": "Timothy cares for our people as his own family."},
	]),
	("Mit Web App Fundraiser", "fundraiser_name", [
		{"campaign": "Run for the Ephesus school", "fundraiser_name": "The Tuesday reading class", "status": "Active", "started_on": -12, "goal_amount": 500, "currency": "USD", "photo": "class", "message": "<p>We learned to read here. Now we run so that others can.</p>"},
		{"campaign": "Run for the Ephesus school", "fundraiser_name": "Phoebe and friends", "supporter": "Phoebe of Cenchrea", "status": "Active", "started_on": -9, "goal_amount": 300, "currency": "USD", "message": "<p>Five of us will walk from Cenchrea to Corinth.</p>"},
		{"campaign": "Run for the Ephesus school", "fundraiser_name": "The harbor youth", "started_on": -1, "goal_amount": 250, "currency": "USD", "notes": "Call their leader before approving."},
	]),
	("Mit Stewardship Donation", "reference", [
		{"missionary": "Timothy Judean", "supporter": "Phoebe of Cenchrea", "fundraiser": "Phoebe and friends", "fund": "Evening School Fund", "amount": 120, "currency": "USD", "donation_date": -6, "payment_method": "Bank Transfer", "deposited_to": "Bank of Ephesus", "reference": "RUN-0001"},
		{"missionary": "Timothy Judean", "supporter": "Onesiphorus Ephesian", "fundraiser": "The Tuesday reading class", "fund": "Evening School Fund", "amount": 200, "currency": "USD", "donation_date": -4, "payment_method": "Cash", "deposited_to": "Bank of Ephesus", "reference": "RUN-0002"},
		{"missionary": "Timothy Judean", "supporter": "Phoebe of Cenchrea", "fundraiser": "The Tuesday reading class", "fund": "Evening School Fund", "amount": 60, "currency": "USD", "donation_date": -2, "payment_method": "Bank Transfer", "deposited_to": "Bank of Ephesus", "reference": "RUN-0003"},
	]),
]

# What missionaries share about the sample churches: the original listing (Info & Sources), the updates
# added since as (what was found, where from, days ago, by whom), and notes as (note, days ago, by whom).
_CHURCH_SHARED = {
	"Berea Baptist Church": (
		"Pastor: Sopater | Phone: +30 555 0400 | Email: office@berea.example.com | Service times: Sun 10:00 AM | Website: http://www.berea.example.com/",
		[
			("Service times: Sun 11:00 AM", "Called the church office", 45, "silas@example.com"),
			("Website: https://berea.example.com/ | Email: pastor@berea.example.com", "The church website", 12, "paul@example.com"),
		],
		[
			("They search the scriptures daily, and welcome a missionary report on a Wednesday evening.", 30, "silas@example.com"),
			("Ask for Sopater after the service; he books the missions conference. https://berea.example.com/missions", 8, "paul@example.com"),
		],
	),
	"Corinth Baptist Church": (
		"Pastor: Apollos | Phone: +30 555 0600 | Website: www.corinth.example.com",
		[("Phone: +30 555 0611", "A visit after the morning service", 20, "paul@example.com")],
		[],
	),
}


# Questions to the office. asked_by names a login in _MISSIONARY_LOGINS, faq a question in the FAQ.
_HELP_REQUESTS = [
	{"asked_by": "paul@example.com", "question": "How do I share one gift between two funds?", "about": "Stewardship", "asked_on": -1, "details": "A supporter sent one check for General Support and for the Corinth work."},
	{"asked_by": "silas@example.com", "question": "Can two churches share one visit?", "about": "Deputation", "asked_on": -2, "details": "Two churches in Berea want to meet together on the same evening."},
	{"asked_by": "paul@example.com", "question": "Can I sell the tents I make through the app?", "about": "Tentmaker", "asked_on": -9, "status": "Answered", "answer": "<p>Not yet. For now, post them in the Marketplace and take the payment yourself.</p>", "answered_by": "Administrator", "answered_on": -8, "faq": "Can I sell my handcrafts through the app?"},
	{"asked_by": "silas@example.com", "question": "How do I change my password?", "about": "Other", "asked_on": -20, "status": "Closed", "answer": "<p>Open My Settings from your picture, then choose Change Password.</p>", "answered_by": "Administrator", "answered_on": -20},
]


def load_sample_data() -> None:
	"""Create the KJV-themed demo dataset. Safe to re-run."""
	org = _ensure_organization()
	_ensure_churches(org)
	_ensure_missionaries(org)
	_ensure_supporters(org)
	_ensure_pledges()
	_ensure_recurring_donations()
	_ensure_donations()
	_ensure_trips()
	_ensure_trip_applications()
	_ensure_trip_requirements()
	_plan_trips()
	_ensure_trip_team()
	_budget_trips()
	_ensure_trip_gifts()
	_ensure_trip_spending()
	_ensure_trip_travel()
	_ensure_trip_updates()
	_ensure_trip_reports()
	_ensure_trip_meetings()
	_ensure_trip_incidents()
	_ensure_trip_logistics()
	_ensure_trip_feedback()
	_ensure_trip_prayer_partners()
	_ensure_trip_emergency_plans()
	_ensure_trip_flights()
	_ensure_trip_activities()
	_ensure_prayer_letters()
	_ensure_tasks()
	_ensure_occasions()
	_ensure_contacts()
	_ensure_referrals()
	_ensure_church_visits()
	_ensure_email_campaigns()
	_ensure_furloughs()
	_ensure_prayer_requests()
	_ensure_profiles()
	_ensure_gift_pages()
	_ensure_campaigns()
	_ensure_page_gifts()
	_ensure_church_pins()
	_ensure_prayer_wall()
	_ensure_visitor_prayers()
	_ensure_prayer_teams()
	_ensure_prayer_logs()
	_ensure_praise_reports()
	_ensure_prayer_alerts()
	_ensure_supporter_addresses()
	_ensure_gift_thanks()
	_ensure_mailing_lists()
	_ensure_postal_mailings()
	_ensure_prayer_commitments()
	_ensure_prayer_calendars()
	_ensure_listings()
	_ensure_marketplace_records()
	_ensure_accommodations()
	_ensure_meeting_requests()
	_ensure_contact_logs()
	_ensure_materials()
	_ensure_handouts()
	_ensure_church_pledges()
	_ensure_love_offerings()
	_ensure_travel()
	_ensure_conferences()
	_ensure_routes()
	_ensure_support_goals()
	_ensure_directory_lists()
	_ensure_missionary_records()
	_ensure_list_records()
	_ensure_outreach_records()
	_ensure_funds()
	_ensure_stewardship_plans()
	_ensure_stewardship_records()
	_ensure_web_app_records()
	_ensure_teams(org)
	_ensure_tentmakers(org)
	_ensure_missionary_logins()
	_ensure_staff_logins()
	_ensure_other_organization()
	_ensure_help_requests()
	_ensure_church_shared()
	frappe.db.commit()


def _ensure_organization() -> str:
	if not frappe.db.exists("Mit Directory Organizations", _ORG["organization_name"]):
		frappe.get_doc({"doctype": "Mit Directory Organizations", **_ORG}).insert(ignore_permissions=True)
	return _ORG["organization_name"]


def _ensure_churches(org: str) -> None:
	for c in _CHURCHES:
		if frappe.db.exists("Mit Directory Church", {"church_name": c["church_name"]}):
			continue
		frappe.get_doc({"doctype": "Mit Directory Church", "organization": org, **c}).insert(ignore_permissions=True)


def _ensure_missionaries(org: str) -> None:
	for m in _MISSIONARIES:
		if _missionary(m["missionary_name"]):
			continue
		data = {**m, "sending_church": _church_name(m["sending_church"])}
		frappe.get_doc({"doctype": "Mit Directory Missionaries", "organization": org, "support_model": "Deputation", **data}).insert(ignore_permissions=True)


def _church_name(church_name: str) -> str | None:
	"""Resolve a church_name to its CHURCH-##### record name."""
	return frappe.db.get_value("Mit Directory Church", {"church_name": church_name}, "name")


def _missionary(missionary_name: str | None) -> str | None:
	"""Resolve a sample missionary's name to their MSN-##### record name."""
	return missionary_name and frappe.db.get_value(
		"Mit Directory Missionaries", {"missionary_name": missionary_name}, "name"
	)


def _supporter(full_name: str | None) -> str | None:
	"""Resolve a sample supporter's full name to their SUP-##### record name."""
	return full_name and frappe.db.get_value("Mit Contacts Supporter", {"full_name": full_name}, "name")


def _trip(trip_name: str) -> str | None:
	"""Resolve a sample trip's name to its record name."""
	return frappe.db.get_value("Mit Trips", {"trip_name": trip_name})


def _fund(fund_name: str | None) -> str | None:
	"""Resolve a sample fund's name to its record name."""
	return fund_name and frappe.db.get_value("Mit Stewardship Fund", {"fund_name": fund_name})


def _letter(title: str) -> str | None:
	"""Resolve a sample prayer letter's title to its record name."""
	return frappe.db.get_value("Mit Correspondence Prayer Letter", {"title": title})


def _web_campaign(campaign_name: str | None) -> str | None:
	"""Resolve a sample web app campaign's name to its record name."""
	return campaign_name and frappe.db.get_value("Mit Web App Campaign", {"campaign_name": campaign_name})


def _ensure_supporters(org: str) -> None:
	for full, first, last, missionary, stage, _amount in _SUPPORTERS:
		if _supporter(full):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": full,
				"first_name": first,
				"last_name": last,
				"missionary": _missionary(missionary),
				"partnership_stage": stage,
				"status": "Active",
				"organization": org,
			}
		).insert(ignore_permissions=True)


def _ensure_pledges() -> None:
	for full, _f, _l, missionary, _s, amount in _SUPPORTERS:
		if amount is None:
			continue
		if frappe.db.exists(
			"Mit Stewardship Pledge", {"supporter": _supporter(full), "missionary": _missionary(missionary)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Pledge",
				"supporter": _supporter(full),
				"missionary": _missionary(missionary),
				"fund": _fund("General Support"),
				"amount": amount,
				"frequency": "Monthly",
				"status": "Giving",
				"start_date": add_months(today(), -6),
			}
		).insert(ignore_permissions=True)


def _ensure_recurring_donations() -> None:
	recurring_from = ("Lydia of Thyatira", "Aquila ben Pontus", "Cornelius Centurion")
	for full in recurring_from:
		row = next(r for r in _SUPPORTERS if r[0] == full)
		if frappe.db.exists("Mit Stewardship Recurring Donation", {"supporter": _supporter(full)}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Recurring Donation",
				"supporter": _supporter(full),
				"missionary": _missionary(row[3]),
				"fund": _fund("General Support"),
				"amount": row[5],
				"frequency": "Monthly",
				"status": "Active",
				"start_date": add_months(today(), -6),
				"next_payment_date": add_days(today(), 7),
				"payment_method": "Stripe",
			}
		).insert(ignore_permissions=True)


def _ensure_donations() -> None:
	givers = [r for r in _SUPPORTERS if r[5] is not None]
	offsets = (-150, -120, -90, -60, -30, -5)
	for full, _f, _l, missionary, _s, amount in givers:
		for i, offset in enumerate(offsets[:3 if amount < 100 else 4]):
			ref = f"{full}-{offset}"
			if frappe.db.exists("Mit Stewardship Donation", {"reference": ref}):
				continue
			frappe.get_doc(
				{
					"doctype": "Mit Stewardship Donation",
					"supporter": _supporter(full),
					"missionary": _missionary(missionary),
					"fund": _fund("General Support"),
					"amount": amount,
					"donation_date": add_days(today(), offset),
					"payment_method": "Online" if i % 2 == 0 else "Check",
					"reference": ref,
				}
			).insert(ignore_permissions=True)


def _ensure_trips() -> None:
	for t in _TRIPS:
		if _trip(t["trip_name"]):
			_fill_public_trip(t)
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Trips",
				"trip_name": t["trip_name"],
				"status": t["status"],
				"destination": t["destination"],
				"destination_country": t["country"],
				"visibility": t["visibility"],
				"description": t["description"],
				"missionary": _missionary(t["missionary"]),
				"total_goal": t["total_goal"],
				"start_date": add_days(today(), t["start"]),
				"end_date": add_days(today(), t["end"]),
			}
		).insert(ignore_permissions=True)


def _fill_public_trip(t: dict) -> None:
	"""Give a sample trip from before trips had a country its country, visibility and description."""
	trip = frappe.get_doc("Mit Trips", _trip(t["trip_name"]))
	if trip.destination_country:
		return
	trip.update({"destination_country": t["country"], "visibility": t["visibility"]})
	trip.description = trip.description or t["description"]
	trip.save(ignore_permissions=True)


def _ensure_trip_applications() -> None:
	for name, email, trip_name, status in _APPLICANTS:
		trip = _trip(trip_name)
		if frappe.db.exists("Mit Trips Application", {"applicant_name": name, "trip": trip}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Trips Application",
				"trip": trip,
				"applicant_name": name,
				"email": email,
				"status": status,
				"application_date": today(),
			}
		).insert(ignore_permissions=True)


def _ensure_trip_requirements() -> None:
	for name, category, needs_expiry, needs_attachment, description in _TRIP_REQUIREMENTS:
		if not frappe.db.exists("Mit Trips Requirement", name):
			frappe.get_doc(
				{
					"doctype": "Mit Trips Requirement",
					"requirement_name": name,
					"category": category,
					"needs_expiry": needs_expiry,
					"needs_attachment": needs_attachment,
					"description": description,
				}
			).insert(ignore_permissions=True)


def _plan_trips() -> None:
	"""Give each sample trip its map pin, requirements and itinerary, unless it has an itinerary already."""
	for trip_name, ((lat, lng), required, stops) in _TRIP_PLANS.items():
		if not _trip(trip_name):
			continue
		trip = frappe.get_doc("Mit Trips", _trip(trip_name))
		if trip.get("itinerary"):
			continue
		trip.location = trip.location or _geojson(lat, lng)
		for requirement in required:
			trip.append("requirements", {"requirement": requirement})
		for offset, place, activity, lodging, travel, stop_lat, stop_lng in stops:
			trip.append(
				"itinerary",
				{
					"stop_date": add_days(trip.start_date, offset) if trip.start_date else None,
					"place": place,
					"activity": activity,
					"lodging": lodging,
					"travel": travel,
					"location": _geojson(stop_lat, stop_lng),
				},
			)
		trip.save(ignore_permissions=True)


def _ensure_trip_team() -> None:
	"""The sample teams, each person with their trip's requirements at a different stage."""
	for trip_name, name, status, goal, met in _TRIP_TEAM:
		if not _trip(trip_name):
			continue
		if frappe.db.exists("Mit Trips Participant", {"trip": _trip(trip_name), "full_name": name}):
			continue
		start = frappe.db.get_value("Mit Trips", _trip(trip_name), "start_date")
		frappe.get_doc(
			{
				"doctype": "Mit Trips Participant",
				"trip": _trip(trip_name),
				"full_name": name,
				"status": status,
				"fundraising_goal": goal,
				"requirements": [
					{
						"requirement": requirement,
						"status": row_status,
						"expiry_date": add_days(start, days) if days is not None and start else None,
					}
					for requirement, (row_status, days) in met.items()
				],
			}
		).insert(ignore_permissions=True)


def _budget_trips() -> None:
	"""Give each sample trip its budget and payment schedule, unless it has a budget already."""
	for trip_name, (size, lines, payments) in _TRIP_BUDGETS.items():
		if not _trip(trip_name):
			continue
		trip = frappe.get_doc("Mit Trips", _trip(trip_name))
		if trip.get("budget"):
			continue
		trip.team_size = size
		for category, planned, per_person, notes in lines:
			trip.append("budget", {"category": category, "planned": planned, "per_person": per_person, "notes": notes})
		for label, due, amount in payments:
			when = add_days(trip.start_date, -int(due[6:])) if isinstance(due, str) else add_days(today(), due)
			trip.append("payment_schedule", {"label": label, "due_date": when, "amount": amount})
		trip.save(ignore_permissions=True)


def _ensure_trip_gifts() -> None:
	for trip_name, member, giver, amount in _TRIP_GIFTS:
		participant = frappe.db.get_value("Mit Trips Participant", {"trip": _trip(trip_name), "full_name": member})
		ref = f"trip-{participant}-{giver}"
		if not participant or frappe.db.exists("Mit Stewardship Donation", {"reference": ref}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Donation",
				"supporter": _supporter(giver),
				"missionary": frappe.db.get_value("Mit Trips", _trip(trip_name), "missionary"),
				"fund": _fund("General Support"),
				"amount": amount,
				"donation_date": add_days(today(), -15),
				"payment_method": "Online",
				"trip": _trip(trip_name),
				"trip_participant": participant,
				"reference": ref,
			}
		).insert(ignore_permissions=True)


def _ensure_trip_spending() -> None:
	for trip_name, category, amount, offset, what in _TRIP_SPENDING:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Stewardship Expense", {"trip": _trip(trip_name), "description": what}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Expense",
				"missionary": frappe.db.get_value("Mit Trips", _trip(trip_name), "missionary"),
				"trip": _trip(trip_name),
				"category": category,
				"amount": amount,
				"expense_date": add_days(today(), offset),
				"description": what,
			}
		).insert(ignore_permissions=True)


def _ensure_trip_travel() -> None:
	"""Travel and leaders-only details for the sample team, unless they have an emergency contact already."""
	for member, values in _TRIP_TRAVEL.items():
		name = frappe.db.get_value("Mit Trips Participant", {"full_name": member}, ["name", "trip"], as_dict=True)
		if not name or frappe.db.get_value("Mit Trips Participant", name.name, "emergency_contact_name"):
			continue
		start = frappe.db.get_value("Mit Trips", name.trip, "start_date")
		doc = frappe.get_doc("Mit Trips Participant", name.name)
		for field, value in values.items():
			if isinstance(value, tuple):
				value = f"{add_days(start, value[0])} {value[1]}:00" if start else None
			doc.set(field, value)
		doc.save(ignore_permissions=True)


def _ensure_trip_updates() -> None:
	for title, trip_name, writer, offset, status, publish, cover, intro, blocks in _TRIP_UPDATES:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Update", {"title": title, "trip": _trip(trip_name)}
		):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Mit Trips Update",
				"title": title,
				"trip": _trip(trip_name),
				"participant": writer
				and frappe.db.get_value("Mit Trips Participant", {"trip": _trip(trip_name), "full_name": writer}),
				"update_date": add_days(today(), offset),
				"status": status,
				"publish_on_web": publish,
				"cover_image": _LETTER_IMAGE.format(cover),
				"intro": intro,
			}
		)
		for block_type, values in blocks:
			doc.append("blocks", {"block_type": block_type, **values})
		doc.insert(ignore_permissions=True)


def _ensure_trip_reports() -> None:
	for trip_name, (status, photo, figures, summary, testimonies, lessons) in _TRIP_REPORTS.items():
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Report", {"trip": _trip(trip_name)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Trips Report",
				"trip": _trip(trip_name),
				"status": status,
				"report_date": add_days(frappe.db.get_value("Mit Trips", _trip(trip_name), "end_date"), 3),
				"cover_photo": _LETTER_IMAGE.format(photo),
				"figures": [{"measure": m, "value": v, "notes": n} for m, v, n in figures],
				"summary": summary,
				"testimonies": testimonies,
				"lessons": lessons,
			}
		).insert(ignore_permissions=True)


def _ensure_trip_meetings() -> None:
	"""The sample team meetings; Team Training takes three, so no one has met it yet."""
	frappe.db.set_value("Mit Trips Requirement", "Team Training", "meetings_needed", 3)
	for trip_name, title, kind, offset, status, requirement, came in _TRIP_MEETINGS:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Meeting", {"trip": _trip(trip_name), "title": title}
		):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Mit Trips Meeting",
				"trip": _trip(trip_name),
				"title": title,
				"meeting_type": kind,
				"status": status,
				"starts_on": f"{add_days(today(), offset)} 19:00:00",
				"ends_on": f"{add_days(today(), offset)} 20:30:00",
				"place": "The church hall",
				"requirement": requirement,
			}
		)
		for person in frappe.get_all(
			"Mit Trips Participant",
			filters={"trip": _trip(trip_name)},
			fields=["name", "full_name"],
			order_by="full_name",
		):
			doc.append("attendance", {"participant": person.name, "attended": int(person.full_name in came)})
		doc.insert(ignore_permissions=True)


def _ensure_trip_incidents() -> None:
	for trip_name, member, kind, severity, status, day, where, what, done in _TRIP_INCIDENTS:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Incident", {"trip": _trip(trip_name), "description": what}
		):
			continue
		start = frappe.db.get_value("Mit Trips", _trip(trip_name), "start_date")
		frappe.get_doc(
			{
				"doctype": "Mit Trips Incident",
				"trip": _trip(trip_name),
				"participant": member
				and frappe.db.get_value("Mit Trips Participant", {"trip": _trip(trip_name), "full_name": member}),
				"incident_type": kind,
				"severity": severity,
				"status": status,
				"incident_datetime": f"{add_days(start, day)} 15:00:00",
				"place": where,
				"description": what,
				"action_taken": done,
			}
		).insert(ignore_permissions=True)


def _ensure_trip_logistics() -> None:
	"""The sample packing list, and each trip's host, team gear, duties and rooms, unless it has duties."""
	list_name, description, items = _PACKING_LIST
	if not frappe.db.exists("Mit Trips Packing List", list_name):
		frappe.get_doc(
			{
				"doctype": "Mit Trips Packing List",
				"list_name": list_name,
				"description": description,
				"items": [
					{"item": i, "quantity": q, "category": c, "for_team": team} for i, q, c, team in items
				],
			}
		).insert(ignore_permissions=True)
	for trip_name, (host, carriers, duties, rooms) in _TRIP_LOGISTICS.items():
		if not _trip(trip_name):
			continue
		trip = frappe.get_doc("Mit Trips", _trip(trip_name))
		if trip.get("duties"):
			continue
		team = dict(
			frappe.get_all(
				"Mit Trips Participant",
				filters={"trip": _trip(trip_name)},
				fields=["full_name", "name"],
				as_list=True,
			)
		)
		trip.update(host)
		trip.packing_list = list_name
		trip.fill_gear()
		for row in trip.gear:
			row.assigned_to = team.get(carriers.get(row.item))
		for day, duty, member in duties:
			trip.append(
				"duties",
				{"duty_date": add_days(trip.start_date, day), "duty": duty, "participant": team.get(member)},
			)
		trip.save(ignore_permissions=True)
		for member, room in rooms.items():
			if team.get(member):
				frappe.db.set_value("Mit Trips Participant", team[member], "room", room)


def _ensure_trip_feedback() -> None:
	from missionsit.mit_trips.doctype.mit_trips_feedback.mit_trips_feedback import (
		get_feedback_link,
		save_feedback,
	)

	for member, answers in _TRIP_FEEDBACK.items():
		participant = frappe.db.get_value(
			"Mit Trips Participant",
			{"full_name": member},
			["name", "trip", "feedback_requested_on"],
			as_dict=True,
		)
		if not participant or participant.feedback_requested_on:
			continue
		get_feedback_link(participant.name)
		end = frappe.db.get_value("Mit Trips", participant.trip, "end_date")
		frappe.db.set_value(
			"Mit Trips Participant", participant.name, "feedback_requested_on", add_days(end, 1)
		)
		if answers:
			save_feedback(participant, answers)


def _team_member(trip_name: str | None, full_name: str) -> str | None:
	filters = {"full_name": full_name, **({"trip": _trip(trip_name)} if trip_name else {})}
	return frappe.db.get_value("Mit Trips Participant", filters)


def _trip_time(trip_name: str, when: tuple) -> str | None:
	start = frappe.db.get_value("Mit Trips", _trip(trip_name), "start_date")
	return f"{add_days(start, when[0])} {when[1]}:00" if start else None


def _ensure_trip_prayer_partners() -> None:
	"""The sample prayer partners. The sample updates already went out, so they are not sent again."""
	for member, supporter, name, email, prays, thanked in _TRIP_PRAYER_PARTNERS:
		participant = _team_member(None, member)
		supporter = supporter and _supporter(supporter)
		if not participant:
			continue
		doc = frappe.get_doc("Mit Trips Participant", participant)
		if any(
			(row.supporter == supporter) if supporter else (row.partner_name == name)
			for row in doc.prayer_partners
		):
			continue
		doc.append(
			"prayer_partners",
			{
				"supporter": supporter,
				"partner_name": name,
				"email": email,
				"prays": prays,
				"thanked_on": add_days(today(), -20) if thanked else None,
			},
		)
		doc.save(ignore_permissions=True)
	for name in frappe.get_all(
		"Mit Trips Update", filters={"status": "Sent", "partners_emailed_on": ["is", "not set"]}, pluck="name"
	):
		frappe.db.set_value("Mit Trips Update", name, "partners_emailed_on", frappe.utils.now_datetime())


def _ensure_trip_emergency_plans() -> None:
	"""Fill the emergency plan on the sample trips that have none yet."""
	for trip_name, (values, tree) in _TRIP_EMERGENCY_PLANS.items():
		if not _trip(trip_name):
			continue
		trip = frappe.get_doc("Mit Trips", _trip(trip_name))
		if trip.hospital_name:
			continue
		trip.update(values)
		for caller, calls in tree:
			trip.append(
				"phone_tree",
				{"caller": _team_member(trip_name, caller), "calls": _team_member(trip_name, calls)},
			)
		trip.save(ignore_permissions=True)


def _ensure_trip_flights() -> None:
	for trip_name, direction, status, airline, ref, ticket_by, fare, legs, people in _TRIP_FLIGHTS:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Flight", {"booking_reference": ref}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Trips Flight",
				"trip": _trip(trip_name),
				"direction": direction,
				"status": status,
				"airline": airline,
				"booking_reference": ref,
				"ticketing_deadline": add_days(today(), ticket_by) if ticket_by is not None else None,
				"fare_per_person": fare,
				"legs": [
					{
						"flight_number": number,
						"from_airport": origin,
						"to_airport": destination,
						"departs": _trip_time(trip_name, departs),
						"arrives": _trip_time(trip_name, arrives),
					}
					for number, origin, destination, departs, arrives in legs
				],
				"passengers": [{"participant": _team_member(trip_name, person)} for person in people],
			}
		).insert(ignore_permissions=True)


def _ensure_trip_activities() -> None:
	for trip_name, title, kind, status, day, place, leader, scripture, plan, materials in _TRIP_ACTIVITIES:
		if not _trip(trip_name) or frappe.db.exists(
			"Mit Trips Activity", {"trip": _trip(trip_name), "title": title}
		):
			continue
		start = frappe.db.get_value("Mit Trips", _trip(trip_name), "start_date")
		frappe.get_doc(
			{
				"doctype": "Mit Trips Activity",
				"trip": _trip(trip_name),
				"title": title,
				"activity_type": kind,
				"status": status,
				"activity_date": add_days(start, day) if start else None,
				"place": place,
				"leader": _team_member(trip_name, leader),
				"scripture": scripture,
				"plan": plan,
				"materials": [{"item": i, "quantity": q, "ready": r} for i, q, r in materials],
			}
		).insert(ignore_permissions=True)


def _ensure_prayer_letters() -> None:
	for title, missionary, offset, status in _PRAYER_LETTERS:
		if not _letter(title):
			frappe.get_doc(
				{
					"doctype": "Mit Correspondence Prayer Letter",
					"title": title,
					"missionary": _missionary(missionary),
					"letter_date": add_days(today(), offset),
					"status": status,
					"content": f"<p>{title}: a brief update for our prayer partners.</p>",
				}
			).insert(ignore_permissions=True)
		_fill_letter(title)
	_ensure_letter_look()
	_ensure_letter_blocks()
	_ensure_print_pieces()


# Newsletters, bulletin inserts and prayer cards, written in the editor like the letters above:
# (doctype, title, missionary, fields, blocks). A photo field names a sample image.
_PRINT_PIECES = [
	("Mit Correspondence Newsletter", "The Corinth Report", "Paul of Tarsus",
	 {"issue_number": 1, "issue_date": -40, "status": "Sent", "publish_on_web": 1, "cover_image": "market",
	  "intro": "News from the tentmakers' street, and what God is doing in Corinth."},
	 [("Heading", {"heading": "A church in the marketplace"}),
	  ("Text", {"content": "<p>Aquila and Priscilla opened their workshop to us, and the church now meets there on the first day of the week. Crispus, the ruler of the synagogue, believed with all his house.</p>"}),
	  ("By the Numbers", {"items": "18 | months in Corinth\n42 | baptized\n3 | house churches"}),
	  ("Prayer Requests", {"items": "Boldness when we are opposed\nWisdom for the new elders"}),
	  ("Button", {"button_label": "Read the whole story", "button_url": "/missions"})]),
	("Mit Correspondence Newsletter", "The Corinth Report: Spring", "Paul of Tarsus",
	 {"issue_number": 2, "issue_date": -5, "status": "Draft", "cover_image": "harbour",
	  "intro": "Spring in Corinth, and a ship to Ephesus."},
	 [("Text", {"content": "<p>The harbour at Cenchreae is busy again, and we are planning the voyage to Ephesus.</p>"}),
	  ("Schedule", {"items": "April | Leave Cenchreae\nMay | Arrive in Ephesus"}),
	  ("Praises", {"items": "Phoebe's house church is growing"})]),
	("Mit Correspondence Bulletin Insert", "Pray for Corinth this Sunday", "Paul of Tarsus",
	 {"insert_date": 3, "status": "Ready", "cover_image": "village"},
	 [("Text", {"content": "<p>Thank you, church family, for standing with us in prayer. Here is how you can pray this week.</p>"}),
	  ("Prayer Requests", {"items": "Open doors in the synagogue\nHealth for Aquila and Priscilla\nSafe travel to Ephesus"})]),
	("Mit Correspondence Prayer Card", "2027 prayer card", "Paul of Tarsus",
	 {"card_size": "Postcard", "sides": "Front and back", "tagline": "Serving in Corinth, Greece", "front_photo": "harbour"},
	 [("Prayer Requests", {"items": "Boldness to preach\nStrength for the church in Corinth\nOpen doors in Ephesus"}),
	  ("Scripture", {"content": "<p>Brethren, pray for us.</p>", "caption": "1 Thessalonians 5:25"})]),
	("Mit Correspondence Prayer Card", "Wallet card", "Silas Antiochan",
	 {"card_size": "Wallet", "sides": "Front and back", "tagline": "Church planting in Macedonia", "front_photo": "road"},
	 [("Prayer Requests", {"items": "Courage in Philippi\nA home for the new church"})]),
	("Mit Correspondence Prayer Card", "Bookmark", "Timothy Judean",
	 {"card_size": "Bookmark", "sides": "Front only", "tagline": "Teaching in Ephesus", "front_photo": "hills"},
	 []),
]
_PIECE_PHOTOS = ("cover_image", "front_photo")
_PIECE_DATES = ("issue_date", "insert_date")


def _ensure_print_pieces() -> None:
	"""One of each kind of print piece from the editor, unless one with that title is there already."""
	for doctype, title, missionary, fields, blocks in _PRINT_PIECES:
		owner = _missionary(missionary)
		if not owner or frappe.db.exists(doctype, {"title": title, "missionary": owner}):
			continue
		doc = frappe.get_doc({"doctype": doctype, "title": title, "missionary": owner, **fields})
		for key in _PIECE_PHOTOS:
			if doc.get(key):
				doc.set(key, _LETTER_IMAGE.format(doc.get(key)))
		for key in _PIECE_DATES:
			if key in fields:
				doc.set(key, add_days(today(), fields[key]))
		for block_type, values in blocks:
			doc.append("blocks", {"block_type": block_type, **values})
		doc.insert(ignore_permissions=True)


def _fill_letter(title: str) -> None:
	"""Write the letter's blocks with the letter editor, unless it has blocks already."""
	if title not in _LETTER_BODIES:
		return
	letter = frappe.get_doc("Mit Correspondence Prayer Letter", _letter(title))
	if letter.get("blocks"):
		return
	cover, publish, intro, blocks = _LETTER_BODIES[title]
	letter.cover_image = _LETTER_IMAGE.format(cover)
	letter.publish_on_web = publish
	letter.intro = intro
	for block_type, fields in blocks:
		row = {"block_type": block_type, **fields}
		for key in ("image", "image_2", "image_3"):
			if row.get(key):
				row[key] = _LETTER_IMAGE.format(row[key])
		letter.append("blocks", row)
	letter.save(ignore_permissions=True)


def _ensure_letter_look() -> None:
	"""The organization's letter look and the missionaries' own styles, unless a look is set already."""
	settings = frappe.get_single("Mit Configs Settings")
	if settings.display_name:
		return
	settings.update(_LETTER_LOOK)
	for missionary, primary, accent, give_url, signature in _LETTER_STYLES:
		settings.append(
			"styles",
			{
				"missionary": _missionary(missionary),
				"primary_color": primary,
				"accent_color": accent,
				"give_url": give_url,
				"signature": signature,
			},
		)
	settings.save(ignore_permissions=True)


# Saved blocks on the Blocks tab: (label, block type, active, starting content)
_LETTER_BLOCKS = [
	("Give monthly", "Button", 1, {"button_label": "Give monthly", "button_url": "/missions/give"}),
	("Closing blessing", "Quote", 1, {
		"content": "<p>The Lord bless you, and keep you: the Lord make his face shine upon you.</p>",
		"caption": "Numbers 6:24-25",
	}),
	("Monthly prayer list", "Prayer Requests", 0, {
		"heading": "Pray with us this month",
		"items": "Open doors for the gospel\nHealth for the team\nNew believers to grow strong",
	}),
]


# A saved group on the Blocks tab: (label, active, [(block type, starting content), ...])
_LETTER_GROUPS = [
	("Monthly update starter", 1, [
		("Heading", {"heading": "News from the field"}),
		("Text", {"content": "<p>Write what the Lord has done this month.</p>"}),
		("Prayer Requests", {"heading": "Please pray for", "items": "One request\nAnother request"}),
		("Sign-off", {"content": "<p>With grateful hearts,</p>", "heading": "Your names"}),
	]),
]


def _ensure_letter_blocks() -> None:
	"""A few saved blocks on the Blocks tab, unless some are there already."""
	settings = frappe.get_single("Mit Configs Settings")
	if any(not row.is_standard for row in settings.palette):
		return
	settings.add_standard_blocks()  # the standard blocks first, then these
	for label, block_type, active, content in _LETTER_BLOCKS:
		settings.append("palette", {"label": label, "block_type": block_type, "is_active": active, **content})
	_append_letter_groups(settings)
	settings.save(ignore_permissions=True)


def _append_letter_groups(settings) -> None:
	for label, active, blocks in _LETTER_GROUPS:
		key = frappe.generate_hash(length=10)
		settings.append("palette", {"label": label, "is_group": 1, "group_key": key, "is_active": active})
		for block_type, content in blocks:
			settings.append(
				"palette", {"label": block_type, "block_type": block_type, "in_group": key, **content}
			)


def _ensure_tasks() -> None:
	for title, task_type, tag, supporter, missionary, status, priority, due_offset in _TASKS:
		if frappe.db.exists(
			"Mit Correspondence Ministry Task", {"title": title, "missionary": _missionary(missionary)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": title,
				"task_type": task_type,
				"tag": tag,
				"status": status,
				"priority": priority,
				"missionary": _missionary(missionary),
				"supporter": _supporter(supporter),
				"due_date": add_days(today(), due_offset),
			}
		).insert(ignore_permissions=True)


def _ensure_occasions() -> None:
	"""Give supporters birthdays and anniversaries that fall a set number of days from today.
	Only fills dates that are empty, so a real date someone entered is never changed."""
	for full, birthday, anniversary in _OCCASIONS:
		if not _supporter(full):
			continue
		current = frappe.db.get_value(
			"Mit Contacts Supporter", _supporter(full), ["birthday", "anniversary"], as_dict=True
		)
		values = {}
		if birthday is not None and not current.birthday:
			values["birthday"] = add_months(add_days(today(), birthday), -12 * 45)
		if anniversary is not None and not current.anniversary:
			values["anniversary"] = add_months(add_days(today(), anniversary), -12 * 20)
		if values:
			frappe.db.set_value("Mit Contacts Supporter", _supporter(full), values, update_modified=False)


def _ensure_contacts() -> None:
	for i, (doctype, missionary, name, kind, organization, country, born, notes) in enumerate(_CONTACTS):
		missionary = _missionary(missionary)
		if not missionary or frappe.db.exists(doctype, {"contact_name": name, "missionary": missionary}):
			continue
		values = {
			"doctype": doctype,
			"contact_name": name,
			"missionary": missionary,
			"contact_type": kind,
			"country": country,
			"email": "{}@example.com".format(".".join(name.lower().replace("the ", "").split())),
			"phone": f"555-02{i:02d}",
			"notes": notes,
		}
		if organization:
			values["organization_name"] = organization
		if born:
			age, days = born
			values["birthday"] = add_months(add_days(today(), days), -12 * age)
		frappe.get_doc(values).insert(ignore_permissions=True)


def _ensure_referrals() -> None:
	"""Fill Referred By on sample supporters that have none, so a referrer's Connections list someone."""
	for supporter, referrer in _REFERRALS:
		supporter, referrer = _supporter(supporter), _supporter(referrer)
		if (
			supporter
			and referrer
			and not frappe.db.get_value("Mit Contacts Supporter", supporter, "referred_by")
		):
			frappe.db.set_value(
				"Mit Contacts Supporter", supporter, "referred_by", referrer, update_modified=False
			)


def _ensure_church_visits() -> None:
	for church_name, missionary, offset, visit_type, status in _CHURCH_VISITS:
		church = _church_name(church_name)
		if not church:
			continue
		if frappe.db.exists(
			"Mit Deputation Church Visit",
			{"church": church, "missionary": _missionary(missionary), "visit_type": visit_type},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Church Visit",
				"church": church,
				"missionary": _missionary(missionary),
				"visit_date": add_days(today(), offset),
				"visit_type": visit_type,
				"status": status,
			}
		).insert(ignore_permissions=True)


def _ensure_email_campaigns() -> None:
	"""A scheduled campaign for a missionary whose sample supporters gave no email consent, so it shows
	on the calendar but can never email anyone."""
	for title, missionary, offset in _EMAIL_CAMPAIGNS:
		if frappe.db.exists("Mit Correspondence Email Campaign", {"title": title}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Correspondence Email Campaign",
				"title": title,
				"missionary": _missionary(missionary),
				"subject": title,
				"status": "Scheduled",
				"scheduled_date": add_days(today(), offset),
				"content": f"<p>{title}: sample content.</p>",
			}
		).insert(ignore_permissions=True)


def _ensure_furloughs() -> None:
	for missionary, status, start, end, home_base in _FURLOUGHS:
		if frappe.db.exists("Mit Furlough", {"missionary": _missionary(missionary), "status": status}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Furlough",
				"missionary": _missionary(missionary),
				"status": status,
				"furlough_type": "Scheduled",
				"home_base": home_base,
				"start_date": add_days(today(), start),
				"end_date": add_days(today(), end),
			}
		).insert(ignore_permissions=True)


def _ensure_prayer_requests() -> None:
	for title, missionary, category, status, asked, answered, text in _PRAYER_REQUESTS:
		if frappe.db.exists(
			"Mit Prayer Request", {"request_title": title, "missionary": _missionary(missionary)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Request",
				"request_title": title,
				"missionary": _missionary(missionary),
				"category": category,
				"status": status,
				"request_text": text,
				"date_requested": add_days(today(), asked),
				"date_answered": add_days(today(), answered) if answered is not None else None,
			}
		).insert(ignore_permissions=True)


def _ensure_profiles() -> None:
	for missionary, slug, headline, summary, bio in _PROFILES:
		if not _missionary(missionary):
			continue
		if frappe.db.exists("Mit Web App Missionary Profile Page", {"missionary": _missionary(missionary)}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Web App Missionary Profile Page",
				"page_title": missionary,
				"missionary": _missionary(missionary),
				"route": slug,
				"is_published": 1,
				"headline": headline,
				"field_summary": summary,
				"bio": "".join(f"<p>{p}</p>" for p in bio),
			}
		).insert(ignore_permissions=True)


def _ensure_gift_pages() -> None:
	for missionary, title, slug, goal, recurring in _GIFT_PAGES:
		if not _missionary(missionary):
			continue
		if frappe.db.exists("Mit Stewardship Donation Page", {"title": title}) or frappe.db.exists(
			"Mit Stewardship Donation Page", {"slug": slug}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Donation Page",
				"title": title,
				"missionary": _missionary(missionary),
				"slug": slug,
				"is_active": 1,
				"fund": _fund("General Support"),
				"goal_amount": goal,
				"currency": "USD" if frappe.db.exists("Currency", "USD") else None,
				"allow_recurring": recurring,
				"description": f"<p>{title}. Every gift goes to the work.</p>",
			}
		).insert(ignore_permissions=True)


def _ensure_campaigns() -> None:
	for name, missionary, campaign_type, goal, ends, description in _CAMPAIGNS:
		if _web_campaign(name):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Web App Campaign",
				"campaign_name": name,
				"status": "Active",
				"missionary": _missionary(missionary),
				"campaign_type": campaign_type,
				"start_date": today(),
				"end_date": add_days(today(), ends),
				"goal_amount": goal,
				"description": description,
			}
		).insert(ignore_permissions=True)


def _ensure_page_gifts() -> None:
	for slug, supporter, amount, offset, campaign in _PAGE_GIFTS:
		ref = f"web-{slug}-{supporter}"
		if frappe.db.exists("Mit Stewardship Donation", {"reference": ref}):
			continue
		page = frappe.db.get_value(
			"Mit Stewardship Donation Page", {"slug": slug}, ["name", "missionary", "currency"], as_dict=True
		)
		if not page or not _supporter(supporter):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Donation",
				"supporter": _supporter(supporter),
				"missionary": page.missionary,
				"fund": _fund("General Support"),
				"amount": amount,
				"currency": page.currency,
				"donation_date": add_days(today(), offset),
				"payment_method": "Online",
				"donation_page": page.name,
				"campaign": _web_campaign(campaign),
				"reference": ref,
			}
		).insert(ignore_permissions=True)


def _geojson(lat: float, lng: float) -> str:
	"""A Geolocation field's value for one point."""
	return json.dumps(
		{
			"type": "FeatureCollection",
			"features": [
				{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [lng, lat]}}
			],
		}
	)


def _ensure_church_shared() -> None:
	"""The sample churches' original listings, the updates missionaries added since, and public notes."""
	for church_name, (listing, changes, notes) in _CHURCH_SHARED.items():
		name = _church_name(church_name)
		if not name or frappe.db.get_value("Mit Directory Church", name, "info_sources"):
			continue
		# Info & Sources is kept from the import and never changed by a save, so it is written directly.
		frappe.db.set_value("Mit Directory Church", name, "info_sources", listing, update_modified=False)
		church = frappe.get_doc("Mit Directory Church", name)
		for updated_info, source, _days, _user in changes:
			church.append("info_changes", {"updated_info": updated_info, "source": source})
		for note, _days, _user in notes:
			church.append("public_notes", {"note": note})
		church.save(ignore_permissions=True)
		# Who added each update and note, and when, are stamped on save; the sample spreads them out.
		stamps = [
			(row, "added_on", days, user)
			for row, (_i, _s, days, user) in zip(church.info_changes, changes, strict=True)
		]
		stamps += [
			(row, "note_date", days, user)
			for row, (_n, days, user) in zip(church.public_notes, notes, strict=True)
		]
		for row, date_field, days, user in stamps:
			added_by = user if frappe.db.exists("User", user) else "Administrator"
			frappe.db.set_value(
				row.doctype, row.name, {date_field: add_days(today(), -days), "added_by": added_by}
			)


def _ensure_church_pins() -> None:
	"""Put the sample churches on the map. Only fills a church with no location yet, and makes
	it Active only while its status is still the default Unknown."""
	for church_name, lat, lng in _CHURCH_PINS:
		church = frappe.db.get_value(
			"Mit Directory Church", {"church_name": church_name}, ["name", "location", "status"], as_dict=True
		)
		if not church:
			continue
		values = {}
		if not church.location:
			values["location"] = _geojson(lat, lng)
		if church.status == "Unknown":
			values["status"] = "Active"
		if values:
			frappe.db.set_value("Mit Directory Church", church.name, values, update_modified=False)


def _ensure_prayer_wall() -> None:
	"""Show the sample missionaries' requests on the wall. Only changes a request still set to Not
	shown, so a choice someone made in the desk stands."""
	for title, prayed in _WALL.items():
		name = frappe.db.get_value("Mit Prayer Request", {"request_title": title, "wall_status": "Not shown"})
		if name:
			frappe.db.set_value(
				"Mit Prayer Request", name, {"wall_status": "Shown", "prayed_count": prayed}, update_modified=False
			)


def _request(title: str) -> str | None:
	return frappe.db.get_value("Mit Prayer Request", {"request_title": title}, "name")


def _ensure_prayer_teams() -> None:
	for team_name, missionary, members in _PRAYER_TEAMS:
		if frappe.db.exists("Mit Prayer Team", {"team_name": team_name}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Team",
				"team_name": team_name,
				"missionary": _missionary(missionary),
				"is_active": 1,
				"members": [{"supporter": _supporter(m), "role": "Intercessor"} for m in members],
			}
		).insert(ignore_permissions=True)


def _ensure_prayer_logs() -> None:
	"""A week of prayer on the wall. Only for requests with no log yet, so a reload adds none."""
	logged = set(frappe.get_all("Mit Prayer Log", pluck="prayer_request"))
	for title, hours, supporter in _PRAYER_LOGS:
		request = _request(title)
		if not request or request in logged:
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Log",
				"prayer_request": request,
				"prayed_on": frappe.utils.add_to_date(frappe.utils.now_datetime(), hours=-hours),
				"source": "Prayer Wall",
				"supporter": _supporter(supporter),
				"prayed_by_name": supporter,
			}
		).insert(ignore_permissions=True)


def _ensure_praise_reports() -> None:
	for title, missionary, request, days, shown, story in _PRAISE_REPORTS:
		if frappe.db.exists("Mit Prayer Praise Report", {"praise_title": title}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Praise Report",
				"praise_title": title,
				"missionary": _missionary(missionary),
				"prayer_request": _request(request) if request else None,
				"praise_date": add_days(today(), days),
				"show_on_wall": shown,
				"story": f"<p>{story}</p>",
			}
		).insert(ignore_permissions=True)


def _ensure_prayer_alerts() -> None:
	"""A sent and resolved alert, with its recipients, as if it went out. Nothing is emailed."""
	for title, missionary, team, request, days, message, resolution, recipients in _PRAYER_ALERTS:
		team_name = frappe.db.get_value("Mit Prayer Team", {"team_name": team}, "name")
		if not team_name or frappe.db.exists("Mit Prayer Alert", {"alert_title": title}):
			continue
		sent_on = frappe.utils.add_to_date(frappe.utils.now_datetime(), days=days)
		alert = frappe.get_doc(
			{
				"doctype": "Mit Prayer Alert",
				"alert_title": title,
				"missionary": _missionary(missionary),
				"prayer_team": team_name,
				"prayer_request": _request(request) if request else None,
				"urgency": "Critical",
				"status": "Resolved",
				"message": message,
				"sent_on": sent_on,
				"resolved_on": frappe.utils.add_to_date(sent_on, days=1),
				"resolution": resolution,
				"sent_count": len(recipients),
				"praying_count": sum(praying for _s, praying in recipients),
				"recipients": [
					{
						"recipient_name": supporter,
						"supporter": _supporter(supporter),
						"reached_by": "Email",
						"is_praying": praying,
						"praying_on": frappe.utils.add_to_date(sent_on, hours=1) if praying else None,
					}
					for supporter, praying in recipients
				],
			}
		)
		alert.flags.status_change = True
		alert.insert(ignore_permissions=True)


def _ensure_supporter_addresses() -> None:
	for supporter, street, city, country, preference in _SUPPORTER_ADDRESSES:
		name = _supporter(supporter)
		if not name or frappe.db.get_value("Mit Contacts Supporter", name, "address"):
			continue
		address = frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": supporter,
				"address_type": "Personal",
				"address_line1": street,
				"city": city,
				"country": country,
				"links": [{"link_doctype": "Mit Contacts Supporter", "link_name": name}],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value(
			"Mit Contacts Supporter", name, {"address": address.name, "media_preference": preference}
		)


def _ensure_gift_thanks() -> None:
	"""The thank-yous that recording the gifts made; the older ones thanked by card already."""
	for row in frappe.get_all(
		"Mit Correspondence Gift Thank You",
		filters={"status": "To Thank", "donation_date": ["<", add_days(today(), -_THANKED_AFTER_DAYS)]},
		fields=["name", "donation_date"],
	):
		doc = frappe.get_doc("Mit Correspondence Gift Thank You", row.name)
		doc.update(
			{
				"status": "Thanked",
				"thank_by": "Card",
				"thanked_on": add_days(row.donation_date, 3),
				"message": "Thank you for standing with us in the gospel.",
			}
		)
		doc.save(ignore_permissions=True)


def _ensure_mailing_lists() -> None:
	for list_name, missionary, description, members in _MAILING_LISTS:
		if frappe.db.exists("Mit Correspondence Mailing List", {"list_name": list_name}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Correspondence Mailing List",
				"list_name": list_name,
				"missionary": _missionary(missionary),
				"description": description,
				"members": [{"supporter": _supporter(m)} for m in members],
			}
		).insert(ignore_permissions=True)


def _ensure_postal_mailings() -> None:
	for title, missionary, list_name, piece, postage in _POSTAL_MAILINGS:
		mailing_list = frappe.db.get_value("Mit Correspondence Mailing List", {"list_name": list_name}, "name")
		if not mailing_list or frappe.db.exists("Mit Correspondence Postal Mailing", {"mailing_title": title}):
			continue
		mailing = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Postal Mailing",
				"mailing_title": title,
				"missionary": _missionary(missionary),
				"mailing_list": mailing_list,
				"piece": piece,
				"postage_per_piece": postage,
				"currency": "USD",
				"mailing_date": add_days(today(), 7),
			}
		).insert(ignore_permissions=True)
		mailing.flags.ignore_permissions = True
		mailing.get_recipients()


def _ensure_prayer_commitments() -> None:
	for supporter, missionary, team, frequency, day in _PRAYER_COMMITMENTS:
		name = _supporter(supporter)
		if not name or frappe.db.exists("Mit Prayer Commitment", {"supporter": name}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Commitment",
				"missionary": _missionary(missionary),
				"prayer_team": frappe.db.get_value("Mit Prayer Team", {"team_name": team}, "name") if team else None,
				"supporter": name,
				"frequency": frequency,
				"weekday": day if frequency == "Weekly" else None,
				"day_of_month": day if frequency == "Monthly" else 0,
				"start_date": add_days(today(), -60),
			}
		).insert(ignore_permissions=True)


def _ensure_prayer_calendars() -> None:
	"""A calendar for this month, filled from the requests too. Only when the missionary has none yet."""
	month = frappe.utils.getdate(today()).replace(day=1)
	for missionary, team, intro, days in _PRAYER_CALENDARS:
		missionary = _missionary(missionary)
		if not missionary or frappe.db.exists("Mit Prayer Calendar", {"missionary": missionary}):
			continue
		calendar = frappe.get_doc(
			{
				"doctype": "Mit Prayer Calendar",
				"missionary": missionary,
				"prayer_team": frappe.db.get_value("Mit Prayer Team", {"team_name": team}, "name"),
				"month": month,
				"intro": intro,
				"days": [
					{
						"day": add_days(month, day - 1),
						"focus_type": kind,
						"focus": focus,
						"scripture": verse,
						"details": details,
					}
					for day, kind, focus, verse, details in days
				],
			}
		).insert(ignore_permissions=True)
		calendar.flags.ignore_permissions = True
		calendar.fill_from_requests()


def _ensure_visitor_prayers() -> None:
	for title, category, first_name, status, wall, prayed, asked, answered, text in _VISITOR_PRAYERS:
		if frappe.db.exists("Mit Prayer Request", {"request_title": title, "from_web": 1}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Prayer Request",
				"request_title": title,
				"category": category,
				"status": status,
				"request_text": text,
				"date_requested": add_days(today(), asked),
				"date_answered": add_days(today(), answered) if answered is not None else None,
				"share_with_prayer_team": 0,
				"wall_status": wall,
				"prayed_count": prayed,
				"from_web": 1,
				"submitter_name": first_name,
				"show_name": 1 if first_name else 0,
			}
		).insert(ignore_permissions=True)


def _ensure_listings() -> None:
	for (
		title,
		listing_type,
		offered_by,
		city,
		state,
		country,
		schedule,
		contact,
		email,
		phone,
		website,
		status,
		description,
	) in _LISTINGS:
		if frappe.db.exists("Mit Marketplace Listing", {"listing_title": title}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Marketplace Listing",
				"listing_title": title,
				"listing_type": listing_type,
				"status": status,
				"offered_by": offered_by,
				"city": city,
				"state_province": state,
				"country": country if frappe.db.exists("Country", country) else None,
				"schedule": schedule,
				"contact_name": contact,
				"email": email,
				"phone": phone,
				"website": website,
				"description": description,
				"from_web": 1 if status == "Pending Review" else 0,
				"submitter_name": contact if status == "Pending Review" else None,
				"submitter_email": email if status == "Pending Review" else None,
			}
		).insert(ignore_permissions=True)


def _ensure_marketplace_records() -> None:
	"""The sample records in _MARKETPLACE_RECORDS, with each link looked up by name, and each sample
	listing linked to the provider its Offered By names."""
	lookups = {
		"missionary": _missionary,
		"church": _church_name,
		"provider": lambda name: frappe.db.get_value("Mit Marketplace Provider", {"provider_name": name}),
		"listing": lambda name: frappe.db.get_value("Mit Marketplace Listing", {"listing_title": name}),
		"good": lambda name: frappe.db.get_value("Mit Marketplace Good", {"item_name": name}),
		"event": lambda name: frappe.db.get_value("Mit Marketplace Event", {"event_name": name}),
		"need": lambda name: frappe.db.get_value("Mit Marketplace Need", {"need_title": name}),
	}
	for doctype, key, rows in _MARKETPLACE_RECORDS:
		for row in rows:
			if frappe.db.exists(doctype, {key: row[key]}):
				continue
			data = {
				field: lookups[field](value) if field in lookups else _day(field, value)
				for field, value in row.items()
			}
			if any(row.get(field) and not data.get(field) for field in lookups):
				continue
			if "rating" in data:
				data["rating"] = data["rating"] / 5
			frappe.get_doc({"doctype": doctype, **data}).insert(ignore_permissions=True)
	for provider, provider_name in frappe.get_all(
		"Mit Marketplace Provider", fields=["name", "provider_name"], as_list=True
	):
		for listing in frappe.get_all(
			"Mit Marketplace Listing", {"offered_by": provider_name, "provider": ["is", "not set"]}, pluck="name"
		):
			frappe.db.set_value("Mit Marketplace Listing", listing, "provider", provider)


def _ensure_outreach_records() -> None:
	"""The sample records in _OUTREACH_RECORDS, with each link looked up by its title."""
	titles = {
		"project": ("Mit Outreach Project", "project_name"),
		"target_area": ("Mit Outreach Target Area", "area_name"),
		"lesson": ("Mit Outreach Lesson", "lesson_title"),
		"current_lesson": ("Mit Outreach Lesson", "lesson_title"),
		"national_leader": ("Mit Outreach National Leader", "leader_name"),
		"group": ("Mit Outreach Group", "group_name"),
		"campaign": ("Mit Outreach Campaign", "campaign_name"),
		"decision": ("Mit Outreach Decision", "person_name"),
		"activity": ("Mit Outreach Activity", "activity_name"),
	}
	lookups = {"missionary": _missionary, "partner_missionary": _missionary, "church": _church_name}
	for field, (doctype, title) in titles.items():
		lookups[field] = lambda name, doctype=doctype, title=title: frappe.db.get_value(doctype, {title: name})
	for doctype, key, rows in _OUTREACH_RECORDS:
		keys = (key,) if isinstance(key, str) else key
		for row in rows:
			if frappe.db.exists(doctype, {field: row[field] for field in keys}):
				continue
			data = {
				field: lookups[field](value) if field in lookups else _day(field, value)
				for field, value in row.items()
			}
			if any(row.get(field) and not data.get(field) for field in lookups):
				continue
			for table in ("members", "attendees"):
				# New rows, so the constant keeps the names for the next load.
				data[table] = [
					{field: _day(field, value) for field, value in child.items()} for child in data.get(table, [])
				]
				for child in data[table]:
					if child.get("national_leader"):
						child["national_leader"] = lookups["national_leader"](child["national_leader"])
			frappe.get_doc({"doctype": doctype, **data}).insert(ignore_permissions=True)


# --- Deputation ---------------------------------------------------------------------------------


def _visit(church_name: str, missionary: str, visit_type: str | None) -> str | None:
	"""The sample Church Visit for this church, missionary and type."""
	if not visit_type:
		return None
	church = _church_name(church_name)
	if not church:
		return None
	return frappe.db.get_value(
		"Mit Deputation Church Visit",
		{"church": church, "missionary": _missionary(missionary), "visit_type": visit_type},
		"name",
	)


def _ensure_accommodations() -> None:
	for church_name, accommodation_type, beds, notes in _ACCOMMODATIONS:
		church = _church_name(church_name)
		if not church:
			continue
		doc = frappe.get_doc("Mit Directory Church", church)
		if any(a.accommodation_type == accommodation_type for a in doc.accommodations):
			continue
		doc.append(
			"accommodations",
			{"accommodation_type": accommodation_type, "available": 1, "beds": beds or None, "notes": notes},
		)
		doc.save(ignore_permissions=True)


def _ensure_meeting_requests() -> None:
	for (
		church_name,
		missionary,
		status,
		first,
		follow_up,
		contact,
		role,
		method,
		requested,
		visit_type,
	) in _MEETING_REQUESTS:
		church = _church_name(church_name)
		if not church or frappe.db.exists(
			"Mit Deputation Meeting Request", {"church": church, "missionary": _missionary(missionary)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Meeting Request",
				"church": church,
				"missionary": _missionary(missionary),
				"status": status,
				"first_contacted": add_days(today(), first),
				"last_contacted": add_days(today(), first),
				"next_follow_up": add_days(today(), follow_up) if follow_up is not None else None,
				"contact_name": contact,
				"contact_role": role,
				"contact_method": method,
				"requested_date": add_days(today(), requested) if requested is not None else None,
				"visit_type": "Sunday Service" if requested is not None else None,
				"church_visit": _visit(church_name, missionary, visit_type),
			}
		).insert(ignore_permissions=True)


def _ensure_contact_logs() -> None:
	for church_name, missionary, offset, summary, method, contact, role, next_step, next_offset in _CONTACT_LOGS:
		church = _church_name(church_name)
		if not church or frappe.db.exists(
			"Mit Deputation Log",
			{"church": church, "missionary": _missionary(missionary), "summary": summary},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Log",
				"log_type": "Contact",
				"church": church,
				"missionary": _missionary(missionary),
				"summary": summary,
				"log_date": add_days(today(), offset),
				"direction": "Outgoing",
				"contact_method": method,
				"contact_name": contact,
				"contact_role": role,
				"next_step": next_step,
				"next_step_date": add_days(today(), next_offset),
				"meeting_request": frappe.db.get_value(
					"Mit Deputation Meeting Request",
					{"church": church, "missionary": _missionary(missionary)},
					"name",
				),
			}
		).insert(ignore_permissions=True)


def _ensure_materials() -> None:
	for missionary, name, material_type, received, reorder, cost in _MATERIALS:
		if frappe.db.exists(
			"Mit Deputation Material", {"material_name": name, "missionary": _missionary(missionary)}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Material",
				"material_name": name,
				"missionary": _missionary(missionary),
				"material_type": material_type,
				"status": "Active",
				"quantity_received": received,
				"reorder_level": reorder,
				"unit_cost": cost,
			}
		).insert(ignore_permissions=True)


def _ensure_handouts() -> None:
	"""The completed visit to Jerusalem handed out prayer cards and every DVD, so the DVDs show
	as run out on the Deputation home."""
	visit = _visit("Jerusalem Baptist Church", "Silas Antiochan", "Meeting with Pastor")
	if not visit:
		return
	doc = frappe.get_doc("Mit Deputation Church Visit", visit)
	have = {row.material for row in doc.get("materials", [])}
	added = False
	for name, quantity in _JERUSALEM_HANDOUTS:
		material = frappe.db.get_value(
			"Mit Deputation Material",
			{"material_name": name, "missionary": _missionary("Silas Antiochan")},
			"name",
		)
		if material and material not in have:
			doc.append("materials", {"material": material, "quantity": quantity})
			added = True
	if added:
		doc.save(ignore_permissions=True)


def _ensure_church_pledges() -> None:
	for supporter, missionary, church_name, amount, frequency, status in _CHURCH_PLEDGES:
		if not _supporter(supporter):
			frappe.get_doc(
				{
					"doctype": "Mit Contacts Supporter",
					"full_name": supporter,
					"missionary": _missionary(missionary),
					"partnership_stage": "Partner",
					"status": "Active",
					"organization": _ORG["organization_name"],
				}
			).insert(ignore_permissions=True)
		if frappe.db.exists(
			"Mit Stewardship Pledge",
			{"supporter": _supporter(supporter), "missionary": _missionary(missionary)},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Pledge",
				"supporter": _supporter(supporter),
				"missionary": _missionary(missionary),
				"church": _church_name(church_name),
				"fund": _fund("General Support"),
				"amount": amount,
				"frequency": frequency,
				"status": status,
				"start_date": add_months(today(), -2),
			}
		).insert(ignore_permissions=True)


def _ensure_love_offerings() -> None:
	for (
		church_name,
		missionary,
		offering_type,
		amount,
		offset,
		method,
		received_by,
		thanked,
		visit_type,
		pledge_supporter,
	) in _LOVE_OFFERINGS:
		church = _church_name(church_name)
		if not church or frappe.db.exists(
			"Mit Deputation Love Offering",
			{"church": church, "missionary": _missionary(missionary), "offering_type": offering_type},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Love Offering",
				"church": church,
				"missionary": _missionary(missionary),
				"church_visit": _visit(church_name, missionary, visit_type),
				"offering_type": offering_type,
				"amount": amount,
				"received_date": add_days(today(), offset),
				"payment_method": method,
				"received_by": received_by,
				"thank_you_sent": thanked,
				"pledge": frappe.db.get_value(
					"Mit Stewardship Pledge",
					{"supporter": _supporter(pledge_supporter), "missionary": _missionary(missionary)},
					"name",
				)
				if pledge_supporter
				else None,
			}
		).insert(ignore_permissions=True)


def _ensure_travel() -> None:
	for missionary, expense_type, offset, from_place, to_place, miles, rate, amount, visit_church, reimbursed_by in _TRAVEL:
		if frappe.db.exists(
			"Mit Deputation Log",
			{"missionary": _missionary(missionary), "expense_type": expense_type, "to_place": to_place},
		):
			continue
		visit_church_name = _church_name(visit_church) if visit_church else None
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Log",
				"log_type": "Travel",
				"missionary": _missionary(missionary),
				"expense_type": expense_type,
				"log_date": add_days(today(), offset),
				"from_place": from_place,
				"to_place": to_place,
				"miles": miles,
				"mileage_rate": rate,
				"amount": amount,
				"church_visit": frappe.db.get_value(
					"Mit Deputation Church Visit",
					{"church": visit_church_name, "missionary": _missionary(missionary)},
					"name",
				)
				if visit_church_name
				else None,
				"reimbursed": 1 if reimbursed_by else 0,
				"reimbursed_by": _church_name(reimbursed_by) if reimbursed_by else None,
			}
		).insert(ignore_permissions=True)


def _ensure_conferences() -> None:
	for name, church_name, missionary, status, start, days, apply_by, contact, role, theme in _CONFERENCES:
		church = _church_name(church_name)
		if not church or frappe.db.exists(
			"Mit Deputation Missions Conference",
			{"conference_name": name, "missionary": _missionary(missionary)},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Missions Conference",
				"conference_name": name,
				"church": church,
				"missionary": _missionary(missionary),
				"status": status,
				"start_date": add_days(today(), start),
				"end_date": add_days(today(), start + days - 1),
				"application_deadline": add_days(today(), apply_by) if apply_by is not None else None,
				"contact_name": contact,
				"contact_role": role,
				"theme": theme,
			}
		).insert(ignore_permissions=True)


def _ensure_routes() -> None:
	for name, missionary, status, start, end, stops in _ROUTES:
		if frappe.db.exists(
			"Mit Deputation Route Plan", {"route_name": name, "missionary": _missionary(missionary)}
		):
			continue
		rows = []
		for church_name, offset, purpose, visit_type in stops:
			church = _church_name(church_name)
			if church:
				rows.append(
					{
						"church": church,
						"stop_date": add_days(today(), offset),
						"purpose": purpose,
						"church_visit": _visit(church_name, missionary, visit_type),
					}
				)
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Route Plan",
				"route_name": name,
				"missionary": _missionary(missionary),
				"status": status,
				"start_date": add_days(today(), start),
				"end_date": add_days(today(), end),
				"stops": rows,
			}
		).insert(ignore_permissions=True)


def _ensure_support_goals() -> None:
	for missionary, name, monthly, reach_by in _SUPPORT_GOALS:
		if frappe.db.exists(
			"Mit Deputation Support Goal", {"missionary": _missionary(missionary), "goal_name": name}
		):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Deputation Support Goal",
				"goal_name": name,
				"missionary": _missionary(missionary),
				"status": "Active",
				"monthly_goal": monthly,
				"target_date": add_days(today(), reach_by),
			}
		).insert(ignore_permissions=True)


def _ensure_missionary_records() -> None:
	"""The sample records in _MISSIONARY_RECORDS. A list told apart by a date loads only for a missionary who
	has none of it yet: the sample dates move with today, so a load on a later day would not find its rows."""
	for doctype, key, rows in _MISSIONARY_RECORDS:
		is_dated = _day(key, 0) != 0
		loaded = set(frappe.get_all(doctype, pluck="missionary")) if is_dated else set()
		for row in rows:
			missionary = _missionary(row["missionary"])
			if not missionary or missionary in loaded:
				continue
			if not is_dated and frappe.db.exists(doctype, {"missionary": missionary, key: row[key]}):
				continue
			data = {field: _day(field, value) for field, value in row.items()}
			for field in ("institution", "language_school"):
				if data.get(field):
					data[field] = _institution(data[field])
			for field, find in _MISSIONARY_RECORD_LINKS.items():
				if data.get(field):
					data[field] = find(missionary, data[field])
			# Insert sets the owner to the person loading the data, so a record a missionary wrote gets theirs after.
			owner = data.pop("owner", None)
			doc = frappe.get_doc({"doctype": doctype, **data, "missionary": missionary}).insert(ignore_permissions=True)
			if owner:
				doc.db_set("owner", owner, update_modified=False)


def _ensure_list_records() -> None:
	"""The sample records in _LIST_RECORDS, each with its links looked up by name."""
	resolve = {
		"missionary": _missionary,
		"supporter": _supporter,
		"church": _church_name,
		"project": lambda name: frappe.db.get_value("Mit Outreach Project", {"project_name": name}),
		"prayer_team": lambda name: frappe.db.get_value("Mit Prayer Team", {"team_name": name}),
		"prayer_request": lambda title: frappe.db.get_value("Mit Prayer Request", {"request_title": title}),
		"people_group": lambda name: frappe.db.get_value("Mit Prayer People Group", {"people_name": name}),
		"attendees": lambda rows: [{**row, "supporter": _supporter(row.get("supporter"))} for row in rows],
		"participants": lambda rows: [{**row, "supporter": _supporter(row.get("supporter"))} for row in rows],
		"mailing_list": lambda name: frappe.db.get_value("Mit Correspondence Mailing List", {"list_name": name}),
		"trip": _trip,
		"shipment": lambda name: frappe.db.get_value("Mit Furlough Shipment", {"shipment_name": name}),
		"need_by": lambda days: add_days(today(), days),
		"uses": lambda rows: [{field: _day(field, value) for field, value in row.items()} for row in rows],
		"schedule": lambda name: frappe.db.get_value("Mit Deputation Schedule", {"schedule_name": name}),
		"furlough": lambda name: frappe.db.get_value("Mit Furlough", {"missionary": _missionary(name)}),
		"care_provider": lambda name: frappe.db.get_value(
			"Mit Directory Member Care Provider", {"provider_name": name}
		),
		"giver": lambda name: frappe.db.get_value("Mit Contacts All", {"contact_name": name}),
		"members": lambda names: [
			{"member": member}
			for member in (frappe.db.get_value("Mit Contacts All", {"contact_name": name}) for name in names)
			if member
		],
	}
	for doctype, key, rows in _LIST_RECORDS:
		for row in rows:
			data = {
				field: resolve[field](value) if field in resolve else _day(field, value)
				for field, value in row.items()
			}
			if data.get("date") is not None:
				data["date"] = add_days(today(), row["date"])
			if any(row.get(field) and not data.get(field) for field in resolve):
				continue
			if frappe.db.exists(doctype, {key: data[key]}):
				continue
			frappe.get_doc({"doctype": doctype, **data}).insert(ignore_permissions=True)


def _account(account_name: str) -> str | None:
	"""Resolve a sample account's name to its ACCT-##### record name."""
	return frappe.db.get_value("Mit Stewardship Account", {"account_name": account_name})


def _ensure_stewardship_records() -> None:
	"""The sample records in _STEWARDSHIP_RECORDS, each with its links looked up by name. A claim takes the
	missionary's expenses of the categories it names; a statement covers a whole month. Paul's gifts are
	then deposited in his agency account, which posts them to it."""
	lookups = {
		"missionary": _missionary,
		"supporter": _supporter,
		"church": _church_name,
		"fund": _fund,
		"from_fund": _fund,
		"to_fund": _fund,
		"from_account": _account,
		"to_account": _account,
		"deposited_to": _account,
		"account": _account,
		"paid_from": _account,
		"donation_page": lambda slug: frappe.db.get_value("Mit Stewardship Donation Page", {"slug": slug}),
		"pledge": lambda giver: frappe.db.get_value(
			"Mit Stewardship Pledge", {"supporter": _supporter(giver), "status": "Giving"}
		),
		"recurring_donation": lambda giver: frappe.db.get_value(
			"Mit Stewardship Recurring Donation", {"supporter": _supporter(giver), "status": "Active"}
		),
	}
	for doctype, key, rows in _STEWARDSHIP_RECORDS:
		for row in rows:
			data = {
				field: lookups[field](value) if field in lookups else _day(field, value)
				for field, value in row.items()
			}
			if any(row.get(field) and not data.get(field) for field in lookups):
				continue
			if "months_back" in data:
				start = add_months(getdate(today()).replace(day=1), -data.pop("months_back"))
				data.update(from_date=start, to_date=add_days(add_months(start, 1), -1))
			if "off_by" in data:
				balance = get_balance(get_account(data["account"]), data["statement_date"])[0]
				data["statement_balance"] = balance + data.pop("off_by")
			if "expenses" in data:
				data["expenses"] = [
					{"expense": name}
					for category in data["expenses"]
					for name in frappe.get_all(
						"Mit Stewardship Expense",
						{"missionary": data["missionary"], "category": category},
						pluck="name",
						limit=1,
					)
				]
			if frappe.db.exists(doctype, {"missionary": data["missionary"], key: data[key]}):
				continue
			frappe.get_doc({"doctype": doctype, **data}).insert(ignore_permissions=True)
	paul, agency = _missionary("Paul of Tarsus"), _account("Antioch Sending Society account")
	for name in frappe.get_all(
		"Mit Stewardship Donation", {"missionary": paul, "deposited_to": ["is", "not set"]}, pluck="name"
	):
		gift = frappe.get_doc("Mit Stewardship Donation", name)
		gift.deposited_to = agency
		gift.save(ignore_permissions=True)


def _ensure_web_app_records() -> None:
	"""The sample records in _WEB_APP_RECORDS, each with its links looked up by name. A record that names
	a missionary is looked up under them, and a record that names none, by its key alone."""
	lookups = {
		"missionary": _missionary,
		"church": _church_name,
		"project": lambda name: frappe.db.get_value("Mit Outreach Project", {"project_name": name}),
		"page": lambda route: frappe.db.get_value("Mit Web App Page", {"route": route}),
		"profile_page": lambda name: frappe.db.get_value(
			"Mit Web App Missionary Profile Page", {"missionary": _missionary(name)}
		),
		"donation_page": lambda slug: frappe.db.get_value("Mit Stewardship Donation Page", {"slug": slug}),
		"campaign": _web_campaign,
		"fund": _fund,
		"fundraiser": lambda name: frappe.db.get_value("Mit Web App Fundraiser", {"fundraiser_name": name}),
		"supporter": _supporter,
		"deposited_to": _account,
		"trip": _trip,
		"decision": lambda name: frappe.db.get_value("Mit Outreach Decision", {"person_name": name}),
		"baptism": lambda name: frappe.db.get_value("Mit Outreach Baptism", {"person_name": name}),
	}
	for doctype, key, rows in _WEB_APP_RECORDS:
		for row in rows:
			data = {
				field: lookups[field](value) if field in lookups else _day(field, value)
				for field, value in row.items()
			}
			if any(row.get(field) and not data.get(field) for field in lookups):
				continue
			for field in ("cover_image", "image", "photo"):
				if data.get(field):
					data[field] = _LETTER_IMAGE.format(data[field])
			if "photos" in data:
				data["photos"] = [
					{"image": _LETTER_IMAGE.format(image), "caption": caption} for image, caption in data["photos"]
				]
			filters = {key: data[key]}
			if "missionary" in data:
				filters["missionary"] = data["missionary"]
			if doctype == "Mit Web App Short Link":
				filters = {"name": data["slug"]}
			if frappe.db.exists(doctype, filters):
				continue
			frappe.get_doc({"doctype": doctype, **data}).insert(ignore_permissions=True)


def _ensure_funds() -> None:
	for fund_name, missionary in _FUNDS:
		if not _fund(fund_name):
			frappe.get_doc(
				{
					"doctype": "Mit Stewardship Fund",
					"fund_name": fund_name,
					"missionary": _missionary(missionary),
				}
			).insert(ignore_permissions=True)


def _ensure_stewardship_plans() -> None:
	"""This year's financial periods and the closed one before, the sample budgets, and a month of ledger
	entries."""
	year = getdate(today()).year
	periods = {"Annual": f"FY {year}", "Monthly": getdate(today()).strftime("%B %Y")}
	month_start = getdate(today()).replace(day=1)
	dates = {
		"Annual": (f"{year}-01-01", f"{year}-12-31"),
		"Monthly": (month_start, add_days(add_months(month_start, 1), -1)),
	}
	for period_type, name in periods.items():
		if not frappe.db.exists("Mit Stewardship Financial Period", name):
			start, end = dates[period_type]
			frappe.get_doc(
				{
					"doctype": "Mit Stewardship Financial Period",
					"period_name": name,
					"period_type": period_type,
					"fiscal_year": str(year),
					"start_date": start,
					"end_date": end,
				}
			).insert(ignore_permissions=True)
	if not frappe.db.exists("Mit Stewardship Financial Period", f"FY {year - 1}"):
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship Financial Period",
				"period_name": f"FY {year - 1}",
				"period_type": "Annual",
				"fiscal_year": str(year - 1),
				"start_date": f"{year - 1}-01-01",
				"end_date": f"{year - 1}-12-31",
				"is_closed": 1,
			}
		).insert(ignore_permissions=True)
	for missionary, fund, category, amount, notes in _BUDGETS:
		filters = {"missionary": _missionary(missionary), "category": category, "period": periods["Annual"]}
		if filters["missionary"] and not frappe.db.exists("Mit Stewardship Budget", filters):
			frappe.get_doc(
				{"doctype": "Mit Stewardship Budget", **filters, "fund": _fund(fund), "amount": amount, "notes": notes}
			).insert(ignore_permissions=True)
	for days_ago, missionary, entry_type, fund, amount, description in _LEDGER:
		entry_date = add_days(today(), -days_ago)
		values = {"missionary": _missionary(missionary), "entry_type": entry_type, "description": description}
		if not values["missionary"] or frappe.db.exists("Mit Stewardship General Ledger", values):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Stewardship General Ledger",
				**values,
				"entry_date": entry_date,
				"fund": _fund(fund),
				"period": periods["Monthly"] if getdate(entry_date) >= month_start else periods["Annual"],
				"amount": amount,
			}
		).insert(ignore_permissions=True)


def _ensure_directory_lists() -> None:
	"""The sample training institutions and member care providers."""
	for name, institution_type, country, city, languages in _TRAINING_INSTITUTIONS:
		if not _institution(name):
			frappe.get_doc(
				{
					"doctype": "Mit Directory Training Institution",
					"institution_name": name,
					"institution_type": institution_type,
					"country": country,
					"city": city,
					"languages_taught": languages,
				}
			).insert(ignore_permissions=True)
	for name, provider_type, specialty, country, city, serves_remotely, discount in _MEMBER_CARE:
		if frappe.db.exists("Mit Directory Member Care Provider", {"provider_name": name}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Directory Member Care Provider",
				"provider_name": name,
				"provider_type": provider_type,
				"specialty": specialty,
				"country": country,
				"city": city,
				"serves_remotely": serves_remotely,
				"has_discount": int(bool(discount)),
				"discount_details": discount,
				"recommended_by": "Paul of Tarsus",
			}
		).insert(ignore_permissions=True)


def _institution(institution_name: str) -> str | None:
	"""Resolve a sample institution's name to its INST-##### record name."""
	return frappe.db.get_value("Mit Directory Training Institution", {"institution_name": institution_name}, "name")


def _day(field: str, value):
	"""A date field's day offset as a date; any other value as it is."""
	if field.endswith(("_date", "_on")) and isinstance(value, int):
		return add_days(today(), value)
	return value


def _ensure_teams(org: str) -> None:
	"""The sample missionary teams, each under the sample organization."""
	for team_name, status, leader, country, city, formed_on, purpose, members in _TEAMS:
		if frappe.db.exists("Mit Directory Missionary Team", {"team_name": team_name}):
			continue
		team = frappe.get_doc(
			{
				"doctype": "Mit Directory Missionary Team",
				"team_name": team_name,
				"status": status,
				"leader": _missionary(leader),
				"field_country": country,
				"city": city,
				"formed_on": _day("formed_on", formed_on),
				"organization": org,
				"sending_church": _church_name("First Baptist Church of Antioch"),
				"purpose": purpose,
			}
		)
		for missionary, role, joined_on, left_on in members:
			team.append(
				"members",
				{
					"missionary": _missionary(missionary),
					"role": role,
					"joined_on": _day("joined_on", joined_on),
					"left_on": _day("left_on", left_on),
				},
			)
		team.insert(ignore_permissions=True)


def _ensure_tentmakers(org: str) -> None:
	"""The sample tentmakers, their jobs and skills, and the Tentmaker login."""
	for row in _TENTMAKERS:
		if _tentmaker(row["tentmaker_name"]):
			continue
		data = {field: _day(field, value) for field, value in row.items()}
		data["missionary"] = _missionary(data.get("missionary"))
		frappe.get_doc(
			{
				"doctype": "Mit Directory Tentmakers",
				"organization": org,
				"sending_church": _church_name("First Baptist Church of Antioch"),
				**data,
			}
		).insert(ignore_permissions=True)
	for tentmaker, title, job_type, status, employer, country, city, start, end, hours, visa in _TENTMAKER_JOBS:
		name = _tentmaker(tentmaker)
		if not name or frappe.db.exists("Mit Tentmaker Job", {"tentmaker": name, "job_title": title}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Tentmaker Job",
				"tentmaker": name,
				"job_title": title,
				"job_type": job_type,
				"status": status,
				"employer": employer,
				"country": country,
				"city": city,
				"start_date": _day("start_date", start),
				"end_date": _day("end_date", end),
				"hours_per_week": hours,
				"provides_visa": visa,
			}
		).insert(ignore_permissions=True)
	for tentmaker, skill, category, proficiency, offered in _TENTMAKER_SKILLS:
		name = _tentmaker(tentmaker)
		if not name or frappe.db.exists("Mit Tentmaker Skills Services", {"tentmaker": name, "skill_name": skill}):
			continue
		frappe.get_doc(
			{
				"doctype": "Mit Tentmaker Skills Services",
				"tentmaker": name,
				"skill_name": skill,
				"category": category,
				"proficiency": proficiency,
				"offered_as_service": offered,
			}
		).insert(ignore_permissions=True)
	_ensure_tentmaker_records()
	_ensure_login(_TENTMAKER_LOGIN, "Tentmaker", "Mit Directory Tentmakers", _tentmaker(_TENTMAKER_LOGIN["tentmaker"]))


def _ensure_tentmaker_records() -> None:
	"""The sample records in _TENTMAKER_RECORDS, with each link looked up among that tentmaker's records."""
	lookups = {
		"job": ("Mit Tentmaker Job", "job_title"),
		"skill": ("Mit Tentmaker Skills Services", "skill_name"),
		"company": ("Mit Tentmaker Company", "company_name"),
		"contract": ("Mit Tentmaker Contract", "client_name"),
		"resume": ("Mit Tentmaker Resume", "resume_name"),
	}
	for doctype, key, rows in _TENTMAKER_RECORDS:
		for row in rows:
			tentmaker = _tentmaker(row["tentmaker"])
			if not tentmaker or frappe.db.exists(doctype, {"tentmaker": tentmaker, key: row[key]}):
				continue
			data = {field: _day(field, value) for field, value in row.items()}
			for field, (link_doctype, title) in lookups.items():
				if row.get(field):
					data[field] = frappe.db.get_value(link_doctype, {"tentmaker": tentmaker, title: row[field]})
			if row.get("care_provider"):
				data["care_provider"] = frappe.db.get_value(
					"Mit Directory Member Care Provider", {"provider_name": row["care_provider"]}
				)
			frappe.get_doc({"doctype": doctype, **data, "tentmaker": tentmaker}).insert(ignore_permissions=True)


def _ensure_login(login: dict, role: str, doctype: str, record: str | None) -> None:
	"""Create the user in *login* with *role*, and link it to *record*. A login that exists keeps its
	password."""
	if not record:
		return
	_ensure_user(login, role)
	if not frappe.db.get_value(doctype, record, "user"):
		frappe.db.set_value(doctype, record, "user", login["email"])


def _ensure_user(login: dict, role: str) -> None:
	"""Create the user in *login* with *role*, with the email as the password. A user that exists keeps
	their password."""
	if frappe.db.exists("User", login["email"]):
		return
	frappe.get_doc(
		{
			"doctype": "User",
			"email": login["email"],
			"first_name": login["first_name"],
			"last_name": login["last_name"],
			"send_welcome_email": 0,
			"roles": [{"role": role}],
		}
	).insert(ignore_permissions=True)
	update_password(login["email"], login["email"])


def _tentmaker(tentmaker_name: str | None) -> str | None:
	"""Resolve a sample tentmaker's name to their TMK-##### record name."""
	return tentmaker_name and frappe.db.get_value(
		"Mit Directory Tentmakers", {"tentmaker_name": tentmaker_name}, "name"
	)


def _ensure_missionary_logins() -> None:
	"""Link each sample missionary login, and add the Member Care login. A login that exists keeps its
	password."""
	for login in _MISSIONARY_LOGINS:
		_ensure_missionary_login(login)
	_ensure_user(_MEMBER_CARE_LOGIN, "Member Care")


def _ensure_staff_logins() -> None:
	"""A login for each other role: staff of the sample organization, a trip leader, and the two accounts that
	keep one profile."""
	for login in _STAFF_LOGINS:
		_ensure_user(login, login["role"])
		if login.get("leads") and _trip(login["leads"]):
			_ensure_row("Mit Trips", _trip(login["leads"]), "leaders", login["email"])
	org = _ORG["organization_name"]
	for login in (*_STAFF_LOGINS, _MEMBER_CARE_LOGIN):
		_ensure_row("Mit Directory Organizations", org, "staff", login["email"])
	if not frappe.db.get_value("Mit Directory Organizations", org, "admin_user"):
		frappe.db.set_value("Mit Directory Organizations", org, "admin_user", _STAFF_LOGINS[0]["email"])
	for login in _PROFILE_LOGINS:
		_ensure_user(login, login["role"])
		value = org
		if login.get("church"):
			value = frappe.db.get_value("Mit Directory Church", {"church_name": login["church"]})
		permission = {"user": login["email"], "allow": login["allow"], "for_value": value}
		if value and not frappe.db.exists("User Permission", permission):
			frappe.get_doc({"doctype": "User Permission", "apply_to_all_doctypes": 1, **permission}).insert(ignore_permissions=True)


def _ensure_row(doctype: str, name: str, table: str, user: str) -> None:
	"""Name *user* in the *table* of a record, once."""
	doc = frappe.get_doc(doctype, name)
	if not any(row.user == user for row in doc.get(table)):
		doc.append(table, {"user": user})
		doc.save(ignore_permissions=True)


def _ensure_other_organization() -> None:
	"""The second organization, with its own admin, one missionary, a supporter and a trip."""
	org, login = _OTHER_ORG["organization_name"], _OTHER_ORG_MISSIONARY
	_ensure_user(_OTHER_ORG_LOGIN, "Organization Admin")
	if not frappe.db.exists("Mit Directory Organizations", org):
		frappe.get_doc({"doctype": "Mit Directory Organizations", **_OTHER_ORG, "admin_user": _OTHER_ORG_LOGIN["email"]}).insert(ignore_permissions=True)
	if not _missionary(login["missionary"]):
		frappe.get_doc({"doctype": "Mit Directory Missionaries", "missionary_name": login["missionary"], "organization": org, "field_country": "Egypt", "status": "On Field"}).insert(ignore_permissions=True)
	missionary = _missionary(login["missionary"])
	_ensure_login(login, "Missionary", "Mit Directory Missionaries", missionary)
	if not frappe.db.exists("Mit Contacts Supporter", {"missionary": missionary}):
		frappe.get_doc({"doctype": "Mit Contacts Supporter", "full_name": "Zenas the Lawyer", "missionary": missionary}).insert(ignore_permissions=True)
	if not frappe.db.exists("Mit Trips", {"trip_name": "Alexandria Teaching Trip"}):
		frappe.get_doc({"doctype": "Mit Trips", "trip_name": "Alexandria Teaching Trip", "missionary": missionary, "destination": "Alexandria", "status": "Planning"}).insert(ignore_permissions=True)


def _ensure_help_requests() -> None:
	"""The questions in _HELP_REQUESTS, once the logins that ask them exist."""
	for row in _HELP_REQUESTS:
		if not frappe.db.exists("User", row["asked_by"]):
			continue
		if frappe.db.exists("Mit Configs Help Request", {"question": row["question"]}):
			continue
		data = {field: _day(field, value) for field, value in row.items()}
		if row.get("faq"):
			data["faq"] = frappe.db.get_value("Mit Configs Faq", {"question": row["faq"]})
		frappe.get_doc({"doctype": "Mit Configs Help Request", **data}).insert(ignore_permissions=True)


def _ensure_missionary_login(login: dict) -> None:
	"""Create the Missionary user in *login* and link it to its missionary record."""
	missionary = _missionary(login["missionary"])
	if not missionary:
		return
	_ensure_login(login, "Missionary", "Mit Directory Missionaries", missionary)
	if login.get("directory_access") and not frappe.db.exists("Mit Directory Access Request", {"missionary": missionary}):
		frappe.get_doc(
			{
				"doctype": "Mit Directory Access Request",
				"missionary": missionary,
				"status": login["directory_access"],
				"request_type": "View and Comment on Profiles",
				"reason": "Raising support to go to Macedonia, and planning which churches to visit.",
			}
		).insert(ignore_permissions=True)
