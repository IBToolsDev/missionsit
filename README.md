<div align="center">

# MissionsIT

**A fully open-source missions management system, built on the [Frappe Framework](https://frappe.io/framework).**

[![GitHub License](https://img.shields.io/github/license/IBToolsDev/missionsit)](https://github.com/IBToolsDev/missionsit?tab=readme-ov-file#-license-mit-0)
![GitHub contributors](https://img.shields.io/github/contributors/IBToolsDev/missionsit)
![GitHub last commit](https://img.shields.io/github/last-commit/IBToolsDev/missionsit)

[Features](#-features) · [Install](#-installing-missionsit) · [Contributing](#-contributing) · [Get help](https://github.com/IBToolsDev/missionsit/issues)

</div>

> [!NOTE]
> **This project is looking for additional developers!** If you are interested in contributing, please [open an issue on GitHub](https://github.com/IBToolsDev/missionsit/issues/new).

## ✨ Features

### Roles and who sees what
Only a System Manager sees every organization. Everyone else sees their own records, the trips they lead, or the records of the organizations they serve.

| Role | Works with | Whose records |
| --- | --- | --- |
| System Manager | Everything | Everyone's |
| Organization Admin | Missionaries, tentmakers, deputation, trips, teams, prayer requests, directory, Marketplace and module settings. Reads contacts, correspondence, furlough, outreach and expenses. Does not see supporters, donations, pledges, letters, emergency plans, health records or a team's passports | Their organizations |
| Finance Manager | All of Stewardship and its settings. Reads supporters, trips and campaigns | Their organizations |
| Directory Manager | Churches, submissions, verifications, access requests, teams and every directory list | Every church and list; the teams and requests of their organizations |
| Marketplace Manager | All of the Marketplace and its settings | Every post; the requests, loans and vouchers of their organizations |
| Web Manager | Web App, Prayer Wall, FAQ and Help Requests, with their settings | Site pages, menus and visitors' messages; the stories and prayer requests of their organizations |
| Member Care | Health profiles and check-ins. Reads missionaries and care providers | Their organizations |
| Trip Leader | Trips and everything in them, and trip expenses | Trips that name them under Leaders |
| Missionary | Every module | Their own |
| Tentmaker | Tentmaker, Marketplace and prayer requests. Reads the directory lists | Their own |
| Church User, Agency User | Marketplace, and their own church profiles | Their own |

- To give someone an organization, open the Organization and add them under **Staff**, or make them its **Admin User**. Staff of no organization see nobody's records
- To give someone a trip, add them under **Leaders** on the trip. A Trip Leader leads the trips they add
- A role counts only for what it gives: a Missionary who is also an Organization Admin reads their own supporters and no others. The one exception is a field level: whoever may see passports on their own trips, as a Missionary or a Trip Leader, sees them on every trip they can open
- A role that a site adds itself works like staff: its people see the records of the organizations that name them
- Everyone who works in the app can ask a Help Request
- The sample data has a login for each role, with the email as the password: org-admin, finance, directory, marketplace, web, onesiphorus (Member Care), trip-leader, paul and silas (Missionary), aquila (Tentmaker), church and agency, all at example.com. other-admin and apollos belong to a second organization. Load it only on a test site

### Supporters & giving
- One missionary manages supporters from first contact through active partnership, moving them through a partnership funnel (Contact, Appointment, Presentation, Partner, Lapsed) that each sending organization can customize
- Pledges track each supporter's commitment and frequency, and the pledge progress chart compares pledged amounts against gifts received
- Donations allocate to named funds (General Support, project funds), roll up to the missionary, and credit any linked pledge automatically
- Recurring donations advance on their due date through a daily scheduler and record the gateway subscription when they renew
- Automatic thank-you task on every donation, linked back to the supporter, so no gift goes unacknowledged
- Referred By on each supporter names who introduced them, so a missionary can thank that person, and the referrer's Connections list everyone they introduced
- Birthday, partnership anniversary and lapsed-donor (no gift in 90 days) ministry tasks created each morning so follow-up stays on the calendar

### Missionary
- A home that shows a missionary their own record and next member care check-in, support, goals, family and papers, and shows admins every missionary they may see: who waits to be verified, what expires or falls due soon, field reports to send, bills to pay, each family with their next booster and any missing health profile, goals and salvations each month. Field reports can be marked sent, bills marked paid, and missionaries verified, from the home. How far ahead it warns is set under Missionary in Configs
- Documents: passports, visas, permits, licences and certificates, with expiry dates and a scan
- Field reports: ministry figures and news for each month, quarter or year, for the sending church or agency
- Ministry goals for the year, such as 40 baptisms or 2 church plants, that add up the field reports and show their progress on the home. The same time counts once: a quarterly report is left out when its quarter has a monthly one, and an annual report when its year has a monthly or quarterly one. The report date says which quarter and year
- Residences, with lease and landlord; vehicles, with registration, insurance and inspection dates; and ministry equipment, with its value and who cares for it on furlough. The home warns before a lease ends or vehicle papers expire
- Vaccinations for the missionary and each member of their household, with the certificate. The home warns before a booster is due, and a later shot of the same vaccine clears the warning
- Health profiles for the missionary and each member of their household: blood type, allergies, medications, conditions, their doctor and what a doctor in an emergency should know. One profile for each person, reviewed each year; the home warns when a review is a year old
- Household bills, such as rent, utilities and internet, with their next due date. Marking a bill paid moves it on to the next due date; a bill that pays itself is left out of the warnings
- Member care check-ins: how a missionary is doing in spirit, family, health and ministry load, with concerns, follow up and the next check-in date. The home and the Overview show check-ins that are overdue, and put first any where someone is in crisis
- Deployments to the field, the missionary's household, their languages, their training, and an emergency plan with contacts, evacuation plan and insurance
- The menu has three groups of five lists: Family and Health, Home and Belongings, and Ministry and Growth
- A missionary sees only their own entries; the emergency plan is hidden from organization admins. Member care check-ins and health profiles are private: a missionary sees only the ones they wrote, the Member Care role sees those of its own organizations, and organization admins see none

### Directory
- Churches, with submissions, verifications and access requests
- A church in a country where a public listing is dangerous is always Private, however the country is spelled. A list row with a country that is not known is held for a person to check, and a church sent from the web app needs a country before it can be approved
- The public map shows only a church's name and pin. Organization Admins, Directory Managers and approved missionaries read every church in full. Everyone else reads only the churches they belong to: a missionary's sending church and church plants, a tentmaker's sending church, and the churches or organization that User Permissions name for an account
- A person can name as their own only a church they can already read, so an admin sets the sending church of a new tentmaker or missionary
- A verification is open to those who read its church, and to the person who recorded it. The church shows its newest one by date
- Accommodations: every place a church offers visiting missionaries, such as a prophet's chamber or an RV space, in one report
- Submissions, verifications and access requests are reached from the Directory home and the Church form, not the menu
- Missionaries: one record for each missionary, with status, field, sending church, organization and support model, that every other record names as its missionary
- A missionary sees and changes only their own record; an organization admin sees their organization's missionaries, and a System Manager sees them all
- A record stays with its missionary: only somebody who may change it can give it to another one, and the rows of its tables stay on it
- Missionary Teams: missionaries who serve together on one field, with a leader, the members' roles and the dates they joined and left. An organization admin manages their organization's teams, and a missionary reads the teams they lead or belong to
- Organizations: the mission boards, agencies and sending societies that missionaries, teams, churches and trips work under. A missionary sees and changes only the organization their record names
- Training Institutions: Bible colleges, seminaries, language schools and missionary training centers. Missionary training and languages link to them
- Member Care: counselors, doctors, dentists, lawyers, accountants and travel agents who serve missionaries, with their specialty, place and any missionary discount
- Tentmakers: one record for each tentmaker, with trade, employer, field, visa and organization, which their jobs and skills name. A Tentmaker logs in with the Tentmaker role and sees only their own record. A tentmaker who is also a missionary links to their Missionary record
- The Directory home shows the submissions waiting, the latest verifications, where the churches are, and how many entries each list of People, Ministries and On the Road holds, each bar opening its list. Its five figures are active churches, those checked this year, those on the map, the active places on the road, and submissions waiting for review
- The menu groups the lists in three: People (Missionaries, Missionary Teams, Tentmakers, Organizations, Embassies), Ministries (Churches, Christian Camps, Training Institutions, Member Care, Hospitals) and On the Road (Camping RV, Spring Water, Food Pantries, Laundromats, Rest Areas)
- Embassies, Christian Camps and Hospitals: embassies and consulates with the country they represent and their services, camps and retreat centers that may host missionaries, and hospitals and clinics at home or on the field. Each keeps its own address and pin
- Camping RV, Spring Water, Food Pantries, Laundromats and Rest Areas: places on the road that are not at a church, each with its own address, latitude and longitude, loaded from their own CSV files (springs.csv, camping-rv.csv, food-pantries.csv, laundromats.csv and rest-areas.csv, see missionsit/setup/resource_lists.py). Food Pantries also covers food banks, mobile pantries, soup kitchens and community fridges, with their hours, last verified date and what they ask of a visitor. On the church map, the Resources drop-down pins one of the five as squares, a colour for each
- The church map, on the desk and in the Member Portal, has four drop-downs in this order: Show, My Visits, Accommodation and Resources. Each is a layer of its own, and None leaves it off. Show pins churches as circles, My Visits your visits as diamonds coloured by visit, Accommodation the churches that offer one as triangles, and Resources as squares. Pick one for a single layer, or several to lay them over each other, each in clusters of its own. The map frames the churches when it opens; after that, changing a drop-down keeps the map where it is and only redraws the layers
- Every missionary reads Training Institutions, Member Care and the place lists and may add to them, and changes only the entries they added; admins change any

### Contacts
- A record for each kind of person a missionary knows: supporters, family, friends, associates, fellow missionaries, partners, business contacts, tentmakers and the people they reach, each kept to that missionary
- All Contacts lists every contact of every kind in one place, and New contact there creates the right kind of record
- A home team: the people at home who act for the missionary on the field, such as a stateside representative, mail forwarder or power of attorney
- References for agency applications, church candidacy and visas, with when each was requested, is due and came in. The home warns a week before one is due
- Gifts in kind, such as care packages or the use of a house, with who gave them and whether they were thanked. The home lists every gift not thanked yet
- Households that gather contacts from any list who live together, with the greeting and mailing address one letter to them uses
- Household staff on the field, such as a house helper, nanny, driver or guard, with their work days and pay; and guests staying in the home, with their dates, room and dietary needs. The home warns two weeks before a guest arrives
- The menu is named Ministry Contacts, since Frappe has a Contacts menu of its own under Framework; it shows Home and All Contacts apart, then three groups: Support, Ministry and Personal
- The home shows gifts to thank, with a Mark thanked button, references still to come in, the home team and guests on their way, beside the partnership funnel, birthdays and the newest supporters

### Online giving
- A gift page for a missionary or project, at its own link, with its goal and how to give. With the Payments app and a Stripe or PayPal account it also takes one-time gifts online
- Each online gift is recorded as a donation only when the gateway charged exactly what the giver chose, and the giver gets a receipt by email. A charge that differs waits under Online gifts to check for an admin to record or close
- Themed campaigns (peer-to-peer, special project, matching) with their own goal and running total
- Two missionaries can use the same name for a fund, gift page, trip, prayer team, email campaign, prayer letter or web app campaign. Each new record has a number as its ID, such as FUND-00001, and shows its name. One missionary uses a name once for each kind. Records from before keep the ID they had
- A duplicate starts afresh: a copy of a sent letter, a scheduled campaign, an answered prayer or a trip is a new draft, with none of the old dates, counts or team
- Publishable missionary profile pages with a headline, photo, field summary and bio. A missionary changes their own page, also one that an admin made
- A member portal with signups, donations and trip applications that each sending organization can turn on. Each module opens there on the same Home as in the desk, with the Overview first, and records are added and changed there in the tabs of their desk forms. Member Signups is the same switch as Disable signups in Website Settings. Church and agency accounts open on Your work there, which lists the records they may read

### Trips
- Short-term trip planning: destination, dates, per-person cost and status
- A trip is Private until somebody makes it Public. Only a Public trip shows on the web app and takes applications there. It needs a country, and a trip to a country where a public listing is dangerous can never be Public
- Public applications flow into the desk; accepting an application adds the applicant to the team, with their phone, date of birth and emergency contact. Members of a family who share one email are each added
- Each participant's support-raising progress rolls up from their linked donations, so trip leaders see who is fully funded at a glance
- Trip expenses tracked per trip
- A team member's goal follows the trip's cost per person each time the trip is saved, unless somebody typed another goal
- Trip reminders go out once each, also to somebody who joins after the reminder day
- Group flights take local times, so a flight may land at an earlier hour than it left. A cancelled or deleted booking takes its flight off the passengers
- The menu has three groups of five lists: Trips, Getting Ready, and On the Field
- Local contacts for each trip: the host, translators, drivers, a doctor and others the team needs on the ground, with their phone, languages, when they can help and what they are paid. Those marked for it print on the trip's Emergency Card, and the Trips home shows trips under way or leaving within 30 days with no local contact

### Deputation & churches
- Shared Church directory with submissions and verifications, so church profiles are kept up to date by the people who know them
- Access requests when a missionary wants to use the directory
- Church visits: scheduled and completed, with the missionary, date, and outcome
- Deputation schedule: plan a region or itinerary with a target number of churches between two dates
- Reusable presentations (slides, videos, printed material) attached to visits, with the talk or handout written in the letter editor and printed or saved as a PDF
- Church map for missionaries raising support, in the desk and the Member Portal: every church in the directory with a map location, coloured by your own visits and filterable by verification and accommodations; click a pin to open the church's profile
- Meeting requests track each church from first contact to a booked visit: who you spoke to, when to follow up, and a button that turns a yes into a Church Visit. When that visit is cancelled, the request waits for the church again
- Private logs, one list with a tab for each type: a Contact log of every conversation with a church, kept apart from the directory's shared notes, and a Travel log of miles and costs for taxes and board reports, where mileage works out its own amount
- Route plans put a trip's churches in order with the distance between them, draw the route on a map, and show the churches near it that offer a prophet's chamber, RV space or a room. A stop shows only the name and pin of a public church that you may not read, and only the ID of a private one
- Missions conferences, with the date to apply by and your speaking times
- Love offerings and honoraria recorded per visit and linked to the monthly pledge a church made afterwards
- Prayer cards, displays and other materials, with how many are left worked out from what each visit handed out
- A support goal whose progress comes from your pledges in its currency, shown on the Deputation home. It is Reached while they cover it, and Active again when they no longer do
- The menu has three groups of five lists: Churches, On the Road, and Support
- Questionnaires: the doctrinal or missions questions a church asks before it votes on support, with your answers, the files each side sent, and when it came, is due and went back. Fill from Past Answers copies your latest answer to the same question from another questionnaire, and the Deputation home lists those still to answer, soonest due first, with how many questions are answered

### Correspondence
- Prayer letters written in the desk or the Member Portal for a missionary's supporters, in one shared Editor: Layout, Edit (type on the page itself) and Preview, with 20 block types (photos, prayer and praise lists, quotes, buttons, progress bars, video, HTML and more)
- Saved blocks and block groups in the Blocks section of the Editor tab (Configs, Settings), offered when you add a block; each missionary can have their own style (name, logo, colors, signature, give link)
- One letter goes out as email, PDF, print, SMS or a web page. Publish on Web gives the letter a lasting link of its own (/letter/<id>), with a QR code and a share link for printed cards and social media
- Photos that readers see (letter, newsletter and trip update covers, pictures in letters, logos and profile photos) upload as public files, since readers do not sign in. A letter or profile with a private photo says so, and **Make Photos Public** puts a public copy in its place. Receipts, scans and other documents stay private, and so do photos in records that only go on paper, such as tentmaker reports, resumes and prayer cards
- Newsletters: numbered issues of a missionary's news, sent by an Email Campaign and published on the web at their own link (/newsletter/<id>)
- Bulletin inserts: a half page for a supporting church's Sunday bulletin, printed two to a letter sheet to cut in half
- Prayer cards in three sizes (postcard, wallet and bookmark), with a photo, name and tagline on the front and prayer points on the back, printed several to a letter sheet with crop marks for double-sided printing
- On paper, buttons, videos and the give link print as QR codes, so readers can still follow them
- Email campaigns with a scheduled send date, to the supporters of their missionary (or of one mailing list) who gave email consent; the scheduler sends each campaign within an hour of its time. One that cannot be sent emails nobody, says why on the campaign, waits on the Correspondence home and is tried again each hour. Letters greet each reader by name, and as a friend on the web, on paper and by text
- An unsubscribe link in campaigns, prayer alerts and calendars, prayer reminders and trip updates to prayer partners. It needs no login, stops that kind of email, and the same page turns it on again
- Correspondence log: a single record of every letter, email and message sent, filterable per supporter
- Gift thank-yous: each new gift (and the first gift of a recurring one) waits to be thanked within a week. Email thanks sends the message; marking a gift thanked logs it and closes the supporter's Thank You task, and the home shows how many gifts were thanked within a week. A thank-you that still waits follows its gift when the supporter or the amount is corrected
- Mailing lists: named groups of a missionary's supporters, filled by how each likes to hear from you. An email campaign can send to one list instead of to every supporter
- Postal mailings: a batch of paper letters or cards to a list, or to the supporters who prefer paper, with postage, a sheet of address labels to print, and a log entry for each supporter when it is sent
- Ministry tasks (thank-you notes, calls, visits, follow-ups) as a to-do list with due dates and owners, each for a supporter or a contact of any other kind
- Interactions on each supporter (calls, emails, meetings, gifts), so anyone looking at the record sees the whole relationship, and a list of active supporters no one has heard from in 90 days
- The menu has three groups of five lists: Keep in Touch, Letters and Print, and Sending
- Greeting cards to one supporter for a birthday, an anniversary, Christmas or another occasion. A birthday or anniversary comes from the supporter, a card by post is due five days before, and a card marked sent is logged
- Text messages to a mailing list, by text or WhatsApp, with the characters, the texts each person gets, and how many on the list have a mobile number and may be contacted. Missionsit does not send them yet: send from your phone and mark the message sent
- Testimonies: testimonies, answered prayers, stories and quotes from the field, each with who may read it and where it was used. A public testimony needs the agreement of the people in it
- Sending plan: what goes out and how often, such as a prayer letter each month. It finds the last one sent from the missionary's own pieces and shows the next one due; a daily job keeps the dates current
- The home shows the texts, cards and planned pieces going out next, the newest testimonies, and the cards, texts and plans that are late

### Prayer
- Prayer requests from a missionary, with a category and a status so answered prayer can be marked. Marking one Answered dates it today unless you give another day
- Prayer teams built from supporters; a request can be shared with the team or kept private
- Prayer updates post progress and answers to the people praying. Email to team sends one to its prayer team, by Email Consent as with alerts, and marks it Sent
- Prayer log records who prayed for which request and when; the wall shows how many prayed this week
- Praise reports tell how God answered, with an optional link to the request they answer, and can be shown on the wall
- Prayer commitments: a supporter or user prays for a missionary every day, on one day each week, or on one day each month. The Prayer Wall home shows who prays today, and each person gets an email reminder on their day. A calendar or a request of one prayer team goes only to that team
- Prayer calendars give a month of daily focus (a request, a person, a city or a ministry), print as a month grid, and can be emailed to the prayer team
- Urgent prayer alerts go at once to a prayer team by email, or email and SMS, and record who answered "I am praying". Email needs an outgoing Email Account; SMS needs a gateway in SMS Settings. A supporter is emailed an alert or a calendar only with Email Consent, and unsubscribing from campaigns stops these too. An alert that reaches nobody stays a draft
- The menu groups the lists in three: Prayers (Prayer Requests, Urgent Alerts, Prayer Updates, Praise Reports, Prayer Points), Intercessors (Prayer Teams, Prayer Commitments, Prayer Calendars, Prayer Log, Prayer Meetings) and The Nations (People Groups, Countries, Persecuted Church, Prayer Days, Fasting Days)
- Prayer points are short lines a supporter can pray as they stand, each with a category and an optional Scripture and request
- Prayer meetings meet once, weekly or monthly, in a place or on a video call, with who came. Fasting days set a fast for one need, with who joins. The supporters named must be the missionary's own
- People Groups, Countries and Prayer Days are shared like the Directory's lists: every missionary reads them and adds to them, and each changes only what they added. A country's profile says how open it is to missionaries and lists the missionaries whose field it is. A prayer day can come back each year
- Persecuted Church records are kept private: only their missionary and the staff of their organization read them, and they name a believer by a first name or an alias and a region, never by a full name or a town
- The Prayer Wall home also shows the prayer meetings, fasts and prayer days in the next 30 days, and how many entries each list of The Nations holds

### Missionary life
- Furlough tracking: start and end dates, home base, additional monthly support target, and goals for the time home
- Furlough lists for the time home, each tied to one furlough: checklists for each stage, travel home and back, housing, loaned vehicles, insurance, medical visits, schooling for the children, supporter visits, debriefs, reviews with the sending church or board, rest, shipments back to the field, and a next term plan written in the letter editor
- A Missionary sees only their own furloughs and the records of them; staff see those of the organizations they serve
- The menu has three groups of five lists: Plan, Living at Home, and Care and Connection
- Field supplies: each thing to buy, or each gift received, while home to take back to the field, with its cost or giver, when it is needed, the shipment it goes in, and whether the giver was thanked
- The Furlough home shows which parts of the next furlough are in place (somewhere to stay, travel, a car, insurance, checkups, rest, a debrief and the next term plan), what is still to buy for the field and what it comes to, and counts supplies needed within two weeks and gifts not thanked
- Tentmaker jobs: part-time or full-time work a tentmaker takes abroad, with employer, country, hours, and whether the job provides a visa
- Skills and services that tentmakers offer
- Tentmaker lists for the work behind the visa: job applications, work permits (with a renewal date), credentials, contracts, companies, income, tax filings in each country, security plans, and resumes and reports written in the letter editor
- A Tentmaker sees only their own jobs and skills; staff see those of the organizations they serve
- The menu has three groups of five lists: The Work, Getting Hired, and Staying on the Field
- Time log: one week of a tentmaker's hours at the job, in ministry, in language study and in other work, saved under its Monday, with the total and the share given to ministry. It shows the job is real work, as the permit and the security plan rely on
- The Tentmaker home shows where the hours of the last four weeks went, the security plans with any review due and the latest reports, and counts the tentmakers with an active job and no time logged last week

### Outreach
- Projects and activities so a missionary can report what the funds are accomplishing on the field, with partners named after the church, missionary, organization or supporter they link to, and milestones for each project
- Target areas (villages, neighborhoods and people groups) from Unreached to Church Planted, and campaigns that count the decisions made at them
- Decisions, baptisms, Bible distributions, and groups with a table of members
- Follow-ups: each visit, call or message to a person who made a decision, what came of it and when the next one is due. The decision shows its last and next follow-up, and the Outreach home lists the follow-ups to make, the late ones first, and the people with none planned
- The Outreach home also shows how many people went from a decision to baptism and discipleship in the last 12 months, the campaigns and training ahead, and the national leaders by stage
- Discipleship lesson by lesson from a lesson library, national leaders in training, and training sessions that count the leaders who came
- The menu has three groups of five lists: Plan, Reach, and Disciple and Train
- A Missionary sees only their own outreach records, and links only their own projects, groups and campaigns; staff see those of the organizations they serve

### Marketplace
- Listings posted by churches, organizations and missionaries: ministry opportunities, resources and short-term housing, with map location and host church
- Providers kept once (church, agency, business or person) and linked from their listings, goods, events, volunteers and vouchers
- Requests: a missionary asks to use a listing, claim a good or join an event; the person who posted it, a missionary too, reads the requests, and only they or an admin approve, decline or reply. An event counts its places left, and an approval that goes over them gives a warning. A good goes to as many requests as its quantity says
- Reviews read by every member, which give each listing its average rating; flags for listings that are closed, wrong or unsafe
- Needs a missionary posts for churches and supporters to answer; only that missionary or an admin accepts or declines a response. An accepted one marks the need met, and the need opens again if that response is withdrawn
- Donated goods, free events, volunteers and vouchers for missionaries, classifieds between missionaries, wish lists for supporters, and saved searches (alerts) that open the matching listings

### Stewardship
- Funds, pledges, donations and recurring donations tied together so a pledge's balance updates whenever a gift comes in
- Expense tracking by category and financial period
- Budgets and a general ledger view for the missionary's own bookkeeping
- Gifts, expenses, fund transfers and paid reimbursements post their own general ledger lines; a posted line is changed only through the record it comes from
- Accounts (bank, cash, agency, card or mobile money) with a balance kept from the ledger, and fund transfers between funds or accounts
- A balance, what a campaign, a fundraiser or a trip participant has raised, what a campaign match has matched and what a trip has spent count one currency each: amounts in other currencies are left out, and the form says how many. The homes add up the currency that most of the records are in, and say how many they leave out. A claim and a giving statement are each in one currency
- Reimbursements: a claim to the agency or a church with a table of expenses; marking it Paid marks the expenses Reimbursed
- Giving statements list a supporter's gifts for a period, and mark their receipts sent when the statement is sent
- Reconciliations: an account's balance on a day checked against its bank statement, card or cash. The status comes from the difference and follows the ledger, so adding a missed expense can make it match; a known reason, such as a check not cashed yet, makes it Explained. The Stewardship home counts the accounts that do not match and the ones not checked lately
- The Stewardship home shows gifts by fund, spending by category, the budget of the open period, the money in each account and the latest accounts checked
- The menu has three groups of five lists: Giving, Funds and Accounts, and Spending and Reports
- Agency statements: the agency's monthly statement, with what is left for ministry and the difference from the gifts recorded here
- A Missionary sees only their own accounts, budgets, ledger, expenses and statements; staff see those of the organizations they serve

### Automatic actions
- A donation creates a thank-you task and credits any linked pledge
- An accepted trip application promotes the applicant to a trip participant
- A paid payment request records a donation (and a recurring donation on renewals) by itself
- The hourly scheduler sends the email campaigns whose time has come. The daily scheduler advances recurring donations that are due, and creates follow-up tasks for birthdays, partnership anniversaries and lapsed donors
- Help requests: ask the office a question about using MissionsIT and get the answer on the same record, with a bell notice when it comes. An admin can copy a good answer into a draft FAQ question. A missionary sees only the requests they asked
- The Configs menu has three groups of five: People and Prayer, Field and Travel, and Office and Help. It has a settings page for each module, with that module's daily jobs and the number of days its home looks ahead or back (receipts due, trips leaving soon, permits to renew and more). Each starts at the number the app has always used

### Privacy and AI
- Each missionary sees only their own supporters, contacts, trips, funds, campaigns and other records; missionaries share only church profiles
- AI is off until an admin turns it on, on the AI tab of Settings in Configs; while it is off, Flow (Frappe's AI agents) and AI apps such as Claude or ChatGPT cannot reach the site
- Flow is kept safe for missions data: a chat asks before each change, chats and agents are not opened to everyone or to guests, AI memories stay with their user, and no Flow knowledge source copies missionary data
- Only System Managers, Organization Admins and people with the Missions AI User role can connect an AI app over MCP, and System Managers hear of every new connection
- Each Flow model carries a privacy label that says what its provider may do with the data sent to it

## 📥 Installing MissionsIT

There are two ways to run MissionsIT. Pick the one that fits you:

|                                                               | Best for                                                                  | Cost  | Effort         |
| ------------------------------------------------------------- | ------------------------------------------------------------------------- | ----- | -------------- |
| [Existing Frappe bench (Pilot)](#existing-frappe-bench-pilot) | Admins who already run Frappe, or want other Frappe apps alongside MissionsIT | Free  | A few commands |
| [Plain `bench`](#plain-bench)                                 | Any Frappe bench without Pilot                                            | Free  | A few commands |

### Existing Frappe bench (Pilot)

[Pilot](https://github.com/frappe/pilot) is Frappe's official tool for running benches on your own Linux server. Follow Pilot's README to install it and create a bench, then:

```bash
# Replace "church" with your bench name and missions.example.org with your domain.
pilot -b church get-app https://github.com/IBToolsDev/missionsit --install-dependencies
pilot -b church new-site missions.example.org --apps missionsit
pilot -b church setup production
```

**To update:** `pilot -b church update`.

### Plain `bench`

```bash
cd /path/to/bench
bench get-app https://github.com/IBToolsDev/missionsit
bench --site your-site.localhost install-app missionsit
bench --site your-site.localhost migrate
```

## 🌍 Web app

The public web app (missionaries, trips, giving and the member portal) is a Vue 3 and [frappe-ui](https://github.com/frappe/frappe-ui) single page app in `missionsit/frontend/`, served by the site at `/missions`. It uses yarn.

```bash
cd missionsit/frontend
yarn install
yarn dev     # dev server with hot reload, proxied to your bench
yarn build   # writes missionsit/public/frontend and missionsit/www/missions.html
```

The Church Directory map draws a MapLibre GL vector style under Leaflet. It uses [OpenFreeMap](https://openfreemap.org)'s Positron style, which needs no API key. A browser without graphics acceleration would draw that style on the CPU, which is slow, so there the map uses plain OpenStreetMap tiles instead; add `?map=vector` or `?map=raster` to the address to compare. To use your own tile server, set its style URL in the site config:

```bash
bench --site your-site.localhost set-config missions_map_style "https://tiles.example.org/styles/positron/style.json"
```

`bench build` runs the build for you through the root `package.json`. In the desk, **Web App** opens a home page for running it: switch signups, online giving, trip applications, prayer requests, Marketplace posts, the contact form and update signups on or off, and see what is still missing before it looks finished.

The desk home pages load Vue, Leaflet and their font from `missionsit/public/vendor`, not from other websites. Only the map pictures come from outside, from OpenStreetMap.

The same switches, the web app's title, welcome and footer, and the email that contact messages go to are in **Configs > Web App Settings**. The Web App module also keeps what the web app shows and what comes in through it:

- **Pages, Menu Links and Announcements**: the mission's own pages (such as About Us), the header and footer links, and a banner across the top for a few days.
- **Stories, Galleries and Endorsements**: stories from the field (published only when the people in them agreed), photo albums, and a pastor's or supporter's word about a missionary once approved.
- **Campaign Updates and Campaign Matches**: news on a campaign's page, and who matches its gifts up to a limit. A match follows the gifts and is Met when it reaches its limit.
- **Fundraisers**: a person, family, class or team who raises money for a Peer-to-Peer campaign, with a goal and an approval. A gift that names a fundraiser counts toward it and its campaign, and both totals follow the gift when it is changed, moved or deleted.
- **Contact Messages, Subscriptions and Blocked Senders**: what the contact form sends in, visitors who asked for a missionary's updates (a confirmed subscriber gives Email Consent and joins the missionary's Web App Subscribers mailing list, so campaigns reach them), and the addresses or domains the forms refuse. What a blocked sender posts on the prayer, Marketplace, church and trip forms is dropped and counted.
- **Short Links**: short addresses such as `/go/paul` for prayer cards and slides, which go to a profile, campaign, gift page, page or outside address and count their clicks.

A missionary sees only their own stories, galleries, endorsements, campaign updates, matches and fundraisers, subscriptions, short links and the messages sent to them. Pages, menu links, announcements and blocked senders are the mission's, for admins. The menu has three groups of five lists: Fundraising, From the Field, and Site and Visitors.

The web app's pages:

- **Missionaries**: every missionary whose Missionary Profile Page is published, with a search and a country filter. Each profile shows the missionary's gift pages, trips and prayer requests.
- **Trips**: the upcoming trips that somebody set to *Public*, with a form to apply while a trip is Open, has not started, and Trip Applications is on.
- **Prayer Wall**: prayer requests set to *Shown* in the desk's **On the Prayer Wall** field, with an "I prayed" count and the prayers of the last week on each. The Answered view also shows the praise reports set to show on the wall. Visitors can send a request; it waits as *Waiting for review* until someone shows it.
- **Church Directory**: the map of churches, a search that flies to a church by name, a "Near me" button, and the form for adding churches.
- **Marketplace**: free resources for missionaries (a place to stay, a car, care, books, supplies). Anyone can post one; it waits in *Pending Review* until it is made Active. Visitors see what is offered and where; only signed-in missionaries and admins see how to reach the person offering it. Who sent the post, and the notes for its reviewer, are for admins only.
- **Give**: gift pages and campaigns, each linked to the missionary's profile.
- **Member Portal**: a Home for each desk module the member's account can open, the Overview first, then **My giving**: their gifts, monthly giving and trip applications. Each Home is the desk's own, with the same figures, charts and waiting work, and its links open the portal's lists, filtered as the Home counts them. A record opens in the tabs, sections and columns of its desk form, and whoever may change it there changes it here: the same required fields, filters, filled-in values and buttons, rows of a table, files, comments, Connections, a duplicate, print and delete. Anyone else sees the same tabs to read. Only the changed fields are saved, a save on top of someone else's is refused, and leaving with unsaved changes asks first. A letter, newsletter, prayer card or other page written in the letter editor is written there too, in the desk's own editor: Layout, Edit and Preview, photos, drag and drop, and Publish with its print, PDF, web page, QR code and link. The settings pages open in the desk in a new tab. An account without the desk, such as a church's, gets its Homes without the switches and row actions, and its records without comments.

On a phone (narrower than 768px) the web app is laid out like an app: a header bar, the page, and a tab bar at the bottom. The website's tabs are Home, Missionaries, Trips, Prayer and Give; the Member Portal's are Overview, Your work and My giving. A More sheet holds the other pages and the account. From a tablet up it is a website with a top bar and a footer. Both layouts are in `missionsit/frontend/src/layouts/`, built on frappe-ui's `MobileShell`, `MobileNav` and `BottomSheet`. On a phone, a page that is pulled down from its top reads its data again; a page takes part with `pageResource()` or `readOnPull()` from `data.js`. When the read fails, the page keeps what it shows and a short message says so.

Small line drawings help a page to say one thing: nothing is here yet, this did not load, it was sent. They are the SVG files in `missionsit/public/drawings/`, which the web app shows with `Drawing.vue` and a page in `missionsit/www/` includes. A page shows at most one, besides the check of a form that was sent. A drawing is gray lines and one part in the page's color, gold where someone gives and green for an answered prayer. A motion plays once, repeats only while something loads, and is off for visitors who ask for less motion.

To try the web app with sample missionaries, prayer requests, listings and gift pages, and the Deputation module with meeting requests, a route plan, conferences, offerings, travel, materials and a support goal, load the sample data on a test site. It only adds what is missing, so it is safe to run again after an update:

```bash
bench --site your-site.localhost execute missionsit.setup.sample_data.load_sample_data
```

The sample data also adds two Missionary logins, with the email as the password: `paul@example.com` for Paul of Tarsus, who is on the field, and `silas@example.com` for Silas Antiochan, who is on deputation. A Tentmaker login, `aquila@example.com`, is linked to Aquila of Pontus, and a Member Care login, `onesiphorus@example.com`, reads every member care check-in. Silas has an approved Directory Access Request, so he can open the church map. Sign in with them to see the desk as a missionary sees it. Load the sample data only on a test site.

## 📷 Screenshots

The pictures on ibtools.org come from `docs/assets/screenshots/` on the `develop` branch, so keep their names. After a change to a screen that they show, take them again with `docs/screenshots.py` on a test site with the sample data. The top of that file says how.

## 🏠 Module homes

Every module in the desk opens on its own home page (`/desk/ministry-contacts`, `/desk/trips`, `/desk/web-app` and so on). Each one shows the work waiting on you, the module's own lists, progress and trends, and every list in the module with its count. One Vue 3 island draws all fourteen: `missionsit/public/js/module_home.island.js` and `missionsit/public/css/module_home.css`. Each module's page has a `get_home` method that builds what it shows from the helpers in `missionsit/module_home.py`. The Overview, which spans every module, keeps its own island. The Member Portal draws the same Homes with the same two islands and stylesheets: `get_home` in `missionsit/api/portal.py` returns what a page's own method returns, and `missionsit/frontend/src/homeShell.js` says what opening a list or a record does there, so a change to a Home shows in both once the web app is built again. Its forms follow the DocTypes in the same way: `missionsit/api/portal_forms.py` sends a form's fields and saves it through Frappe's own checks, and `missionsit/frontend/src/form/deskScripts.js` runs the desk's form scripts (`mit_*/doctype/*/*.js`) with the part of `frappe` and `frm` that they use. `form/letterEditor.js` beside it does the same for the letter editor (`public/js/letter_editor.bundle.js`), and `form/textEditor.js` is the desk's formatted text editor (Quill) with the same formats, so a change to the letter editor shows in both once both are built. A script that starts to use another call needs it added there; a test names the missing one. Each page also has a `get_attention` method that returns its Waiting on you rows. The Overview gathers them from every home and shows one line for each module, which opens to its checks; urgent ones and the reader's own tasks stay on top. Its Waiting on you list and the Needs Attention section of its menu leave nothing out. That menu section is filled in the browser by `missionsit/public/js/overview_menu.js`, shows only what has something waiting, and drops an item once its work is done.

## ⚙️ Gift page setup

1. Open **Stewardship Settings** in Configs and write your **Ways to Give**, such as where to mail a check or how to make a bank transfer. Every gift page shows them.
2. Create a **Mit Stewardship Donation Page**, set a slug, and pick the missionary and fund.
3. Share the public link `/donate/<slug>`.

Without online giving, record each gift that comes in as a Donation.

### Gifts by card or PayPal

1. Install the free [Payments](https://github.com/frappe/payments) app on the site. MissionsIT works without it, and then takes no gifts online.
2. Enter your account's keys in **Stripe Settings** or **PayPal Settings**. That makes a **Payment Gateway**. Begin with test keys.
3. In **Stewardship Settings**, tick **Take Gifts Online** and choose the gateway.
4. Give through a gift page yourself. Stripe's test card is 4242 4242 4242 4242, with any later date and any code.
5. Before you go live, replace the test keys with your live keys. Keep no gateway with test keys on a live site, because a payment made through it moves no money.

Gifts are whole amounts, one at a time. The Payments app cannot ask for 3-D Secure on Stripe, so a card that needs it is declined, as many cards in the UK and the EU do. Stripe takes no gifts here in a currency without cents, such as the yen. A site whose charge came through but whose gift did not records it the next day by itself.

## 🆘 Support

If you need help setting up the app or configuring it, [open an issue on GitHub](https://github.com/IBToolsDev/missionsit/issues).

## 🤖 AI Policy

Pull requests that contain only AI-generated code with no personal input from the contributor will be delayed or rejected. Describe the problem you are solving in your own words in the pull request body.

## 🤝 Contributing

Contributions are very welcome! If you plan any large contributions, please open an issue first so we can coordinate.

### Before you open a pull request

Before every commit, format and check the Python files that you changed, and only those. `uvx` comes with [uv](https://docs.astral.sh/uv/):

```bash
uvx ruff@0.8.1 format <changed files>
uvx ruff@0.8.1 check <changed files>
```

Run the test suite on a test site (not a site with data you need):

```bash
bench --site test.localhost run-tests --app missionsit
```

### DocType naming

Every app DocType is prefixed with its module (`Mit <Module> <Name>`), matching the convention used by `mit_web_app`. This keeps MissionsIT from shadowing a DocType owned by another app, and makes it clear from any DocType name which module owns it. When you add a new DocType, follow the same pattern.

### Managing app data

**Fixtures** (`hooks.py` → `fixtures`) are app-owned data re-applied on every `bench migrate`. The current fixtures are the custom **Role** records.

**After-install data** (`missionsit/setup.py` → `after_install`) is user-owned starter data applied once on new installs only. Users can modify or delete it freely; it will not be recreated on migration.

**Patches** (`patches.txt`) are versioned, one-time data migrations. Append to `patches.txt`, never insert above existing entries.

## 🔑 License: MIT-0

```
MIT No Attribution

Permission is hereby granted, free of charge, to any person obtaining a copy of this
software and associated documentation files (the "Software"), to deal in the Software
without restriction, including without limitation the rights to use, copy, modify,
merge, publish, distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

`This resource is freely given (Matt 10:8) for the sake of the gospel`
