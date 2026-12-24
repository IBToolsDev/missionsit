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

### Supporters & giving
- One missionary manages supporters from first contact through active partnership, moving them through a partnership funnel (Contact, Appointment, Presentation, Partner, Lapsed) that a System Manager can customize for the site
- Pledges track each supporter's commitment and frequency, with what has come in so far and the last gift, and the Stewardship home compares what was pledged for this month, quarter and year with the gifts received
- Donations allocate to named funds (General Support, project funds), roll up to the missionary, and credit any linked pledge automatically
- Recurring donations advance on their due date through a daily scheduler. One that is given by card follows Stripe: each payment is recorded as a gift, and one whose card fails shows on the Stewardship home as past its payment date
- Each gift waits to be thanked in Gift Thank Yous, and a supporter's first gift also makes a task, so no gift goes unacknowledged
- Referred By on each supporter names who introduced them, so a missionary can thank that person, and the referrer's Connections list everyone they introduced
- Birthday, anniversary and lapsed-donor (no gift in 90 days) ministry tasks created each morning so follow-up stays on the calendar. Each kind has its own switch, and the 90 days are set, under Correspondence in Configs

### Missionary
- A home that shows a missionary their own record and next member care check-in, support, goals, family and papers, and shows admins every missionary they may see: who waits to be verified, what expires or falls due soon, field reports to send, bills to pay, each family with their next booster and any missing health profile, goals and salvations each month. Field reports can be marked sent, bills marked paid, and missionaries verified, from the home. How far ahead it warns is set under Missionary in Configs
- Documents: passports, visas, permits, licences and certificates, with expiry dates and a scan. Tick Replaced or No Longer Needed on an old one to end its warning
- Field reports: ministry figures and news for each month, quarter or year, for the sending church or agency
- Ministry goals for the year, such as 40 baptisms or 2 church plants, that add up the field reports and show their progress on the home. The same time counts once: a quarterly report is left out when its quarter has a monthly one, and an annual report when its year has a monthly or quarterly one. The report date says which quarter and year
- Residences, with lease and landlord; vehicles, with registration, insurance and inspection dates; and ministry equipment, with its value and who cares for it on furlough. The home warns before a lease ends or vehicle papers expire. A residence is no longer the current home once its Moved Out On date comes
- Vaccinations for the missionary and each member of their household, with the certificate. The home warns before a booster is due, and a later shot of the same vaccine clears the warning. A shot entered as Other clears nothing, because it can be any vaccine
- Health profiles for the missionary and each member of their household: blood type, allergies, medications, conditions, their doctor and what a doctor in an emergency should know. One profile for each person, reviewed each year; the home warns when a review is a year old
- Household bills, such as rent, utilities and internet, with their next due date. Marking a bill paid moves it on to the next due date; a bill that pays itself is left out of the warnings
- Member care check-ins: how a missionary is doing in spirit, family, health and ministry load, with concerns, follow up and the next check-in date. The home and the Overview show check-ins that are overdue, and put first any where someone is in crisis
- Deployments to the field, the missionary's household, their languages, their training, and an emergency plan with contacts, evacuation plan and insurance
- The menu groups the lists by how each person uses them: In Use (a record added or changed in the last 90 days, or something waiting on them), Rarely Used (only older records) and Never Used (none yet, closed at first). Each link keeps its place inside its group, and the groups change at most once a day. Until someone has records in three lists, the menu stays as it ships. The 90 days is set under Missionary in Configs
- A missionary sees only their own entries; the emergency plan is hidden from organization admins. Member care check-ins and health profiles are private. A missionary sees the health profiles about themselves and their household, only the check-ins they wrote, and the date of their next check-in; the Member Care role sees them all, and organization admins see none

### Directory
- Churches, with submissions, verifications and access requests
- A church in a country where a public listing is dangerous is always Private, however the country is spelled. A list row with a country that is not known is held for a person to check, and a church sent from the web app needs a country before it can be approved
- Admins and approved missionaries read every church. Another missionary reads their own sending church and church plants, and a church or agency account reads the churches that its User Permissions name. Every other member sees only Active Public churches in lists and reports, without their email, phone, notes, updates or places to stay. They cannot open a church, because its history shows those details
- To set up a church or agency account, give its user the Missions Church User or Agency User role, and add a *User Permission* for it that names their church, or their organization to give it all the churches of that organization. The account signs in to the same screens as a missionary, starts at Marketplace and sees only what its role allows. Without one the account sees no church, and saving the user says so. An agency adds churches for its own organization
- A verification is open to those who read its church in full, and to the missionary who recorded it
- A church finder for EvangelizeIT (the `ibt_church_finder` hook): the Active Public churches nearest a map point, nearest first and at most 20 at a time, with their place, website and phone
- Accommodations: every place a church offers visiting missionaries, such as a prophet's chamber or an RV space, in one report
- Submissions, verifications and access requests are reached from the Directory home and the Church form, not the menu
- A church that a visitor or a missionary sends in is a submission that waits for review. It becomes a church when an admin approves it, and the submission names who reviewed it
- Missionaries: one record for each missionary, with status, field, sending church, organization and support model, that every other record names as its missionary
- A missionary sees and changes only their own record; an organization admin sees their organization's missionaries, and a System Manager sees them all. Missionaries choose their own sending church among the churches that are Active and Public; an administrator sets a private one. Only a System Manager sets the organization on a missionary's record
- A person with the Missionary or Tentmaker role creates their own record first: the home of their module leads them there, and a trip, a supporter or any other record of their own waits until then. Their own name then stands on every new form
- One rule holds in every module: an Organization Admin works with the records of the missionaries whose organization names them as its *Admin User*, and with records that name no missionary, such as a post from the web app that waits for review. An Organization Admin whom no organization names sees no missionary's records, so set the Admin User on each organization
- When an admin gives a trip, a furlough, a project, a campaign, a need or a prayer request to another missionary, its own records, such as incidents, travel and milestones, go along. Church visits keep their missionary
- A record stays with its missionary: only somebody who may change it can give it to another one, and the rows of its tables stay on it
- A record links only to records that its user may open, and to churches that are Active and Public. The people on a trip are supporters of the trip's own missionary; anyone else is entered by name and email
- Missionary Teams: missionaries who serve together on one field, with a leader, the members' roles and the dates they joined and left. An organization admin manages their organization's teams, and a missionary reads the teams they lead or belong to
- Organizations: the mission boards, agencies and sending societies that missionaries, teams, churches and trips work under. A missionary sees and changes only the organization their record names, and an organization admin changes only those that name them as Admin User. A System Manager adds organizations and sets their Admin User
- Training Institutions: Bible colleges, seminaries, language schools and missionary training centers. Missionary training and languages link to them
- Member Care: counselors, doctors, dentists, lawyers, accountants and travel agents who serve missionaries, with their specialty, place and any missionary discount
- Tentmakers: one record for each tentmaker, with trade, employer, field, visa and organization, which their jobs and skills name. A Tentmaker logs in with the Tentmaker role and sees only their own record. A tentmaker who is also a missionary links to their Missionary record
- The Directory home shows the submissions waiting, the latest verifications, where the churches are, and how many entries each list of People, Ministries and On the Road holds, each bar opening its list. Its five figures are active churches, those checked this year, those on the map, the active places on the road, and submissions waiting for review
- The menu groups the lists in three: People (Missionaries, Missionary Teams, Tentmakers, Organizations, Embassies), Ministries (Churches, Christian Camps, Training Institutions, Member Care, Hospitals) and On the Road (Camping RV, Spring Water, Food Pantries, Laundromats, Rest Areas)
- Embassies, Christian Camps and Hospitals: embassies and consulates with the country they represent and their services, camps and retreat centers that may host missionaries, and hospitals and clinics at home or on the field. Each keeps its own address and pin
- Camping RV, Spring Water, Food Pantries, Laundromats and Rest Areas: places on the road that are not at a church, each with its own address, latitude and longitude, loaded from their own CSV files (springs.csv, camping-rv.csv and food-pantries.csv, see missionsit/setup/resource_lists.py). Food Pantries also covers food banks, mobile pantries, soup kitchens and community fridges, with their hours, last verified date and what they ask of a visitor. On the church map, the Resources drop-down pins one of the five as squares, a colour for each
- The church map, on the desk and in the Member Portal, has four drop-downs in this order: Show, My Visits, Accommodation and Resources. Each is a layer of its own, and None leaves it off. Show pins churches as circles, My Visits your visits as diamonds coloured by visit, Accommodation the churches that offer one as triangles, and Resources as squares. Pick one for a single layer, or several to lay them over each other, each in clusters of its own. The map frames the churches when it opens; after that, changing a drop-down keeps the map where it is and only redraws the layers
- Every missionary reads Training Institutions, Member Care and the place lists and may add to them, and changes only the entries they added; admins change any

### Contacts
- A record for each kind of person a missionary knows: supporters, family, friends, associates, fellow missionaries, partners, business contacts, tentmakers and the people they reach, each kept to that missionary
- All Contacts lists every contact of every kind in one place, and New contact there creates the right kind of record
- A home team: the people at home who act for the missionary on the field, such as a stateside representative, mail forwarder or power of attorney
- References for agency applications, church candidacy and visas, with when each was requested, is due and came in. The home warns a week before one is due
- Gifts in kind, such as care packages or the use of a house, with who gave them and whether they were thanked. The home lists every gift not thanked yet
- Households that gather contacts from any list who live together, with a greeting and a mailing address. A postal mailing sends one piece to that address for all of them
- Household staff on the field, such as a house helper, nanny, driver or guard, with their work days and pay; and guests staying in the home, with their dates, room and dietary needs. The home warns two weeks before a guest arrives
- The menu shows Home and All Contacts apart, then three groups: Support, Ministry and Personal
- The home shows gifts to thank, with a Mark thanked button, references still to come in, the home team and guests on their way, beside the partnership funnel, birthdays and the newest supporters

### Online giving
- Gift pages at `/donate/<slug>` that take a gift by card in the page's currency, through Stripe's own payment page, so no card number ever reaches your site. Each page names its fund, its smallest gift and its own thank you
- A page can also offer a gift every month, three months or year. Stripe charges the card each time. The missionary stops or pauses such a gift by its status, and a signed-in giver stops their own in the Member Portal
- A gift that is paid is recorded by itself, once: with its supporter (found by email, or made), its fund and its campaign, and waiting to be thanked. **Online Gifts** lists what was started, paid and not paid
- Themed campaigns (peer-to-peer, special project, matching) with their own goal and running total
- Publishable missionary profile pages with a headline, photo, field summary and bio. Until a page is published, only admins and its own missionary see it
- A member portal with signups, donations and trip applications that each sending organization can turn on

### Trips
- Short-term trip planning: destination, dates, per-person cost and status
- Public applications flow into the desk; accepting an application promotes the applicant to a Trip Participant automatically
- Each participant's support-raising progress rolls up from their linked donations, so trip leaders see who is fully funded at a glance
- Trip expenses tracked per trip. An expense takes the missionary of its trip unless you choose another
- A trip leader chooses the missionary and the organization of a trip by name, and does not open their records or a supporter's
- An organization admin reads the trips of their organization's missionaries, with the applications, team, travel details and records of each, and changes none of them
- The menu has three groups of five lists: Trips, Getting Ready, and On the Field
- Local contacts for each trip: the host, translators, drivers, a doctor and others the team needs on the ground, with their phone, languages, when they can help and what they are paid. Those marked for it print on the trip's Emergency Card, and the Trips home shows trips under way or leaving within 30 days with no local contact

### Deputation & churches
- Shared Church directory with submissions and verifications, so church profiles are kept up to date by the people who know them
- Access requests when a missionary wants to use the directory
- Church visits: scheduled and completed, with the missionary, date, and outcome
- Deputation schedule: plan a region or itinerary with a target number of churches between two dates
- Reusable presentations (slides, videos, printed material) attached to visits, with the talk or handout written in the letter editor and printed or saved as a PDF
- Church map for missionaries raising support, in the desk and the Member Portal: every church in the directory with a map location, coloured by your own visits and filterable by verification and accommodations; click a pin to open the church's profile
- Meeting requests track each church from first contact to a booked visit: who you spoke to, when to follow up, and a button that turns a yes into a Church Visit
- Private logs, one list with a tab for each type: a Contact log of every conversation with a church, kept apart from the directory's shared notes, and a Travel log of miles and costs for taxes and board reports, where mileage works out its own amount
- Route plans put a trip's churches in order with the distance between them, draw the route on a map, and show the churches near it that offer a prophet's chamber, RV space or a room
- Missions conferences, with the date to apply by and your speaking times
- Love offerings and honoraria recorded per visit and linked to the monthly pledge a church made afterwards
- Prayer cards, displays and other materials, with how many are left worked out from what each visit handed out
- A support goal whose progress comes from your pledges, promised and giving, and your active recurring gifts, in the currency of the goal, shown on the Deputation home
- The menu has three groups of five lists: Churches, On the Road, and Support
- Questionnaires: the doctrinal or missions questions a church asks before it votes on support, with your answers, the files each side sent, and when it came, is due and went back. Fill from Past Answers copies your latest answer to the same question from another questionnaire, and the Deputation home lists those still to answer, soonest due first, with how many questions are answered

### Correspondence
- Prayer letters written in the desk for a missionary's supporters, in one shared Editor: Layout, Edit (type on the page itself) and Preview, with 20 block types (photos, prayer and praise lists, quotes, buttons, progress bars, video, HTML and more)
- Saved blocks and block groups in the Blocks section of the Editor tab (Configs, Settings), offered when you add a block; each missionary can have their own style (name, logo, colors, signature, give link)
- One letter goes out as email, PDF, print, SMS or a web page. Publish on Web gives the letter a lasting link of its own (/letter/<id>), with a QR code and a share link for printed cards and social media. An email greets each reader by name; the web page, the print, the PDF and the text message say "friend" in its place
- Readers see the pictures of what is published or sent (letters, web pages, stories, galleries, profiles, trips, gift pages and prayer updates) without a login: a picture that was private gets a public copy at that moment. Every other file stays private
- Newsletters: numbered issues of a missionary's news, sent by an Email Campaign and published on the web at their own link (/newsletter/<id>)
- Bulletin inserts: a half page for a supporting church's Sunday bulletin, printed two to a letter sheet to cut in half
- Prayer cards in three sizes (postcard, wallet and bookmark), with a photo, name and tagline on the front and prayer points on the back, printed several to a letter sheet with crop marks for double-sided printing
- On paper, buttons, videos and the give link print as QR codes, so readers can still follow them. On cards and inserts the give code keeps the bottom right corner, and a text that is too long is cut before it
- Email campaigns with a scheduled send date, to the supporters of their missionary (or of one mailing list) who gave email consent; each goes out within an hour of its time, and marks the prayer letter or newsletter it sends as Sent. A campaign that cannot be sent says why in a comment, and the Correspondence home lists it
- An unsubscribe link in campaigns, emails to a prayer team, prayer reminders and trip updates to prayer partners. It needs no login, and the same page turns the emails on again. In a campaign or a prayer team email it takes back Email Consent, which stops both; the others stop only their own kind
- Correspondence log: a single record of every letter, email and message sent, filterable per supporter
- Gift thank-yous: each new gift (and the first gift of a recurring one) waits to be thanked within a week. Email thanks sends the message; marking a gift thanked logs it and closes the supporter's Thank You task, and the home shows how many gifts were thanked within a week. A thank-you that still waits follows its gift when the supporter or the amount is corrected
- Mailing lists: named groups of a missionary's supporters, filled by how each likes to hear from you. An email campaign can send to one list instead of to every supporter
- Postal mailings: a batch of paper letters or cards to a list, or to the supporters who prefer paper, with postage, a sheet of address labels to print, and a log entry for each supporter when it is sent. Mark sent also marks the prayer letter in it as Sent. A household with a mailing address gets one piece and one label
- Ministry tasks (thank-you notes, calls, visits, follow-ups) as a to-do list with due dates and owners, each for a supporter or a contact of any other kind
- Interactions on each supporter (calls, emails, meetings, gifts), so anyone looking at the record sees the whole relationship, and a list of active supporters no one has heard from in 90 days
- The menu has three groups of five lists: Keep in Touch, Letters and Print, and Sending
- Greeting cards to one supporter for a birthday, an anniversary, Christmas or another occasion. A birthday or anniversary comes from the supporter, a card by post is due five days before, and a card marked sent is logged
- Text messages to a mailing list, by text or WhatsApp, with the characters, the texts each person gets, and how many on the list have a mobile number and may be contacted. Missionsit does not send them yet: send from your phone and mark the message sent
- Testimonies: testimonies, answered prayers, stories and quotes from the field, each with who may read it and where it was used. A public testimony needs the agreement of the people in it
- Sending plan: what goes out and how often, such as a prayer letter each month. It finds the last one sent from the missionary's own pieces and shows the next one due; a daily job keeps the dates current
- The home shows the texts, cards and planned pieces going out next, the newest testimonies, and the cards, texts and plans that are late

### Prayer
- Prayer requests from a missionary, with a category and a status so answered prayer can be marked
- Prayer teams built from supporters; a request can be shared with the team or kept private
- Prayer updates post progress and answers to the people praying: Email to team sends one to its prayer team and marks it Sent
- Prayer log records who prayed for which request and when; the wall shows how many prayed this week
- Praise reports tell how God answered, with an optional link to the request they answer, and can be shown on the wall
- Prayer commitments: a supporter or user prays for a missionary every day, on one day each week, or on one day each month. The Prayer Wall home shows who prays today, and each person gets an email reminder on their day. What is shared with one prayer team stays with that team
- Prayer calendars give a month of daily focus (a request, a person, a city or a ministry), print as a month grid, and can be emailed to the prayer team
- Urgent prayer alerts go at once to a prayer team by email, or email and SMS, and record who answered "I am praying". A team's supporters are emailed only with Email Consent; who could not be reached is shown, and an alert that nobody got goes back to Draft. Email needs an outgoing Email Account; SMS needs a gateway in SMS Settings
- The menu groups the lists in three: Prayers (Prayer Requests, Urgent Alerts, Prayer Updates, Praise Reports, Prayer Points), Intercessors (Prayer Teams, Prayer Commitments, Prayer Calendars, Prayer Log, Prayer Meetings) and The Nations (People Groups, Countries, Persecuted Church, Prayer Days, Fasting Days)
- Prayer points are short lines a supporter can pray as they stand, each with a category and an optional Scripture and request
- Prayer meetings meet once, weekly or monthly, in a place or on a video call, with who came. Fasting days set a fast for one need, with who joins. The supporters named must be the missionary's own
- People Groups, Countries and Prayer Days are shared like the Directory's lists: every missionary reads them and adds to them, and each changes only what they added. A country's profile says how open it is to missionaries and lists the missionaries whose field it is, each reader seeing those they may open. A prayer day can come back each year
- Persecuted Church records are kept private: only their missionary and that missionary's admins read them, and they name a believer by a first name or an alias and a region, never by a full name or a town
- The Prayer Wall home also shows the prayer meetings, fasts and prayer days in the next 30 days, and how many entries each list of The Nations holds

### Missionary life
- Furlough tracking: start and end dates, home base, additional monthly support target, and goals for the time home
- Furlough lists for the time home, each tied to one furlough: checklists for each stage, travel home and back, housing, loaned vehicles, insurance, medical visits, schooling for the children, supporter visits, debriefs, reviews with the sending church or board, rest, shipments back to the field, and a next term plan written in the letter editor
- A Missionary sees only their own furloughs and the records of them; an organization admin sees those of their organization's missionaries
- The menu has three groups of five lists: Plan, Living at Home, and Care and Connection
- Field supplies: each thing to buy, or each gift received, while home to take back to the field, with its cost or giver, when it is needed, the shipment it goes in, and whether the giver was thanked
- The Furlough home shows which parts of the next furlough are in place (somewhere to stay, travel, a car, insurance, checkups, rest, a debrief and the next term plan), what is still to buy for the field and what it comes to, and counts supplies needed within two weeks and gifts not thanked
- Tentmaker jobs: part-time or full-time work a tentmaker takes abroad, with employer, country, hours, and whether the job provides a visa
- Skills and services that tentmakers offer
- Tentmaker lists for the work behind the visa: job applications, work permits (with a renewal date), credentials, contracts, companies, income, tax filings in each country, security plans, and resumes and reports written in the letter editor
- A Tentmaker sees only their own jobs and skills; an organization admin sees those of their organization's tentmakers
- The menu has three groups of five lists: The Work, Getting Hired, and Staying on the Field
- Time log: one week of a tentmaker's hours at the job, in ministry, in language study and in other work, saved under its Monday, with the total and the share given to ministry. It shows the job is real work, as the permit and the security plan rely on
- The Tentmaker home shows where the hours of the last four weeks went, the security plans with any review due and the latest reports, and counts the tentmakers with an active job and no time logged last week

### Outreach
- Projects and activities so a missionary can report what the funds are accomplishing on the field, with partners named after the church, missionary, organization or supporter they link to, and milestones for each project
- Target areas (villages, neighborhoods and people groups) from Unreached to Church Planted, and campaigns that count the decisions made at them
- Decisions with their follow up, baptisms, Bible distributions, and groups with a table of members
- Discipleship lesson by lesson from a lesson library, national leaders in training, and training sessions that count the leaders who came
- A Missionary sees only their own outreach records, and links only their own projects, groups and campaigns; an organization admin sees those of their organization's missionaries
- The Outreach home shows your own totals for the last 12 months from another app on the site, such as EvangelizeIT, which gives them through the `ibt_outreach_totals` hook

### Marketplace
- Listings posted by churches, organizations and missionaries: ministry opportunities, resources and short-term housing, with map location and host church
- Providers kept once (church, agency, business or person) and linked from their listings, goods, events, volunteers and vouchers
- Requests: a missionary asks to use a listing, claim a good or join an event; whoever posted it approves or declines them and replies, the missionary cancels or says it was used, an event counts its places left, and a single donated item is marked Claimed. An approval over the places of an event is warned about. A listing sent from the web app without an account has nobody to answer it here, so the request shows how to reach the person, and the missionary records the answer
- A church or an agency posts and answers through its own login, with the Missions Church User or Agency User role, which opens on the Marketplace home
- Reviews read by every member, which give each listing its average rating; flags for listings that are closed, wrong or unsafe
- Needs a missionary posts for churches and supporters to answer; the missionary accepts a response, which marks the need met until the offer is withdrawn or removed
- Donated goods, free events, volunteers and vouchers for missionaries, classifieds between missionaries, wish lists for supporters, and saved searches (alerts) that open the matching listings

### Stewardship
- Funds, pledges, donations and recurring donations tied together: a pledge shows what its gifts add up to, in its own currency, and its first gift moves it from Promised to Giving. A recurring gift can name the pledge it pays, and then counts once in the monthly support; when it is paused, ended or active again, the pledge follows
- Expense tracking by category and financial period
- Budgets, each line measured against what was spent in its own period, fund and currency, and a general ledger view for the missionary's own bookkeeping
- A default fund, the missionary's own or a shared one, that new gifts, pledges and recurring gifts start with
- Gifts, expenses, fund transfers and paid reimbursements post their own general ledger lines; a posted line is changed only through the record it comes from
- Accounts (bank, cash, agency, card or mobile money) with a balance kept from the ledger, and fund transfers between funds or accounts
- Amounts in different currencies are never added together: an account takes only amounts in its own currency, and balances, statements, claims and the totals on a page leave the others out and say how many
- Reimbursements: a claim to the agency or a church with a table of expenses; marking it Paid marks the expenses Reimbursed
- Giving statements list a supporter's gifts for a period, and mark their receipts sent when the statement is sent
- Agency statements: the agency's monthly statement, with what is left for ministry and the difference from the gifts recorded here
- A Missionary sees only their own accounts, budgets, ledger, expenses and statements; an organization admin sees those of their organization's missionaries. An organization admin also reads those missionaries' funds, gifts, pledges, recurring gifts, donation pages and campaigns, and changes none of them

### Automatic actions
- Each donation waits to be thanked in Gift Thank Yous and credits any linked pledge; a supporter's first gift also makes a task
- An accepted trip application promotes the applicant to a trip participant
- An online gift is recorded when its giver comes back from the payment page. An hourly job asks Stripe about those who did not come back, and what nobody paid is deleted after 30 days
- A daily job records the payments of the gifts that repeat, and cancels those that have ended at Stripe
- The daily scheduler advances recurring donations that are due, and creates follow-up tasks for birthdays, anniversaries and lapsed donors
- The Configs menu has a settings page for each module, with that module's automatic jobs and the number of days its home looks ahead or back (receipts due, trips leaving soon, permits to renew and more). Each starts at the number the app has always used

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

The same switches, the web app's title, welcome and footer, the thank you after a form, and the email that contact messages to the mission go to are in **Configs > Web App Settings**. Member signups is the site's own signup setting (Website Settings), so on a new site it is off until you switch it on. The Web App module also keeps what the web app shows and what comes in through it:

- **Pages, Menu Links and Announcements**: the mission's own pages (such as About Us, at `/missions/about`), links in the header and footer besides the web app's own, and a banner across the top between two dates. Visitors see a page, and a link to it, only while it is published.
- **Stories, Galleries and Endorsements**: stories from the field (published only when the people in them agreed), photo albums, and a pastor's or supporter's word about a missionary once approved. They show on the missionary's profile, while it is published. Each story and gallery also has its own address (`/missions/stories/<id>`, `/missions/galleries/<id>`), and a gallery of a trip shows with the trip too.
- **Campaigns, Campaign Updates and Campaign Matches**: a campaign has a page of its own at `/missions/campaigns/<id>`, with its description, goal, photos, news, and who matches its gifts up to a limit. A match follows the gifts and is Met when it reaches its limit; a match that is Paid leaves the page. An Active campaign is on the Give page until its end date. After that, or when it is Completed or Cancelled, its page says that it has ended. A Draft is not on the web app.
- **Contact Messages, Subscriptions and Blocked Senders**: what the contact form sends in, visitors who asked for a missionary's updates (a confirmed subscriber gives Email Consent and joins the missionary's Web App Subscribers mailing list, so campaigns reach them), and the addresses or domains the forms refuse.
- **Short Links**: short addresses such as `/go/paul` for prayer cards and slides, which go to a profile, campaign, gift page, page or outside address and count their clicks. A link follows its page to a new web address.

A missionary sees only their own stories, galleries, endorsements, campaign updates and matches, subscriptions, short links and the messages sent to them. Pages, menu links, announcements and blocked senders are the mission's, for admins.

The web app's pages:

- **Missionaries**: every missionary whose Missionary Profile Page is published, with a search and a country filter. Each profile shows the missionary's stories, photos, prayer requests, endorsements, gift pages and trips, and a signup for their updates. The visitor gets an email with a link to `/missions/updates`, where they confirm the signup, and can stop the updates later. Signups need an outgoing Email Account.
- **Prayer Wall**: prayer requests set to *Shown* in the desk's **On the Prayer Wall** field, with an "I prayed" count and the prayers of the last week on each. The Answered view also shows the praise reports set to show on the wall. Visitors can send a request; it waits as *Waiting for review* until someone shows it.
- **Church Directory**: the map of churches, a search that flies to a church by name, a "Near me" button, and the form for adding churches.
- **Marketplace**: free resources for missionaries (a place to stay, a car, care, books, supplies). Anyone can post one; it waits in *Pending Review* until it is made Active. Visitors see what is offered and where; only signed-in missionaries, churches, agencies and admins see how to reach the person offering it, and only admins see who sent it and the review notes.
- **Trips**: the trips that are being planned or open, with a link to the application form of each one that takes applications. Visitors need no account.
- **Contact us**: a message to the mission or to one missionary. It is kept under Contact Messages, and whoever answers it gets it by email.
- **Give**: gift pages and campaigns, each linked to the missionary's profile. A campaign opens its own page, whose Give button opens the missionary's gift page while online giving is on.
- **Member Portal**: a signed-in member's gifts, monthly giving (with a button to stop a gift by card), trip applications and upcoming trips. Under **Your work** (`/missions/portal/work`), a read-only list for each desk module their account can open. A list can name a record that the member may not open, such as a church; that row is plain text.

On a phone (narrower than 768px, or a touch screen whose shorter side is, so a turned phone too) the web app is laid out like an app: a header bar, the page, and a tab bar at the bottom. The website's tabs are Home, Missionaries, Prayer and Give; the Member Portal's are My giving, Trips and Your work. A More sheet holds the other pages and the account. From a tablet up it is a website with a top bar and a footer. Both layouts are in `missionsit/frontend/src/layouts/`, built on frappe-ui's `MobileShell`, `MobileNav` and `BottomSheet`. On a phone, a page that is pulled down from its top reads its data again; a page takes part with `pageResource()` or `readOnPull()` from `data.js`. When the read fails, the page keeps what it shows and a short message says so.

Small line drawings help a page to say one thing: nothing is here yet, this did not load, it was sent. They are the SVG files in `missionsit/public/drawings/`, which the web app shows with `Drawing.vue` and a page in `missionsit/www/` includes. A page shows at most one, besides the check of a form that was sent. A drawing is gray lines and one part in the page's color, gold where someone gives and green for an answered prayer. A motion plays once, repeats only while something loads, and is off for visitors who ask for less motion.

To try the web app with sample missionaries, prayer requests, listings and gift pages, and the Deputation module with meeting requests, a route plan, conferences, offerings, travel, materials and a support goal, load the sample data on a test site. It only adds what is missing, so it is safe to run again after an update:

```bash
bench --site your-site.localhost execute missionsit.setup.sample_data.load_sample_data
```

The sample data also adds two Missionary logins, with the email as the password: `paul@example.com` for Paul of Tarsus, who is on the field, and `silas@example.com` for Silas Antiochan, who is on deputation. A Tentmaker login, `aquila@example.com`, is linked to Aquila of Pontus, and a Member Care login, `onesiphorus@example.com`, reads every member care check-in. Silas has an approved Directory Access Request, so he can open the church map. Sign in with them to see the desk as a missionary sees it. Load the sample data only on a test site.

## 📷 Screenshots

The pictures on ibtools.org come from `docs/assets/screenshots/` on the `develop` branch, so keep their names. After a change to a screen that they show, take them again with `docs/screenshots.py` on a test site with the sample data. The top of that file says how.

## 🏠 Module homes

Every module in the desk opens on its own home page (`/desk/contacts`, `/desk/trips`, `/desk/web-app` and so on). Each one shows the work waiting on you, the module's own lists, progress and trends, and every list in the module with its count. A figure or a block about a list that you cannot open is left out. One Vue 3 island draws all fourteen: `missionsit/public/js/module_home.island.js` and `missionsit/public/css/module_home.css`. Each module's page has a `get_home` method that builds what it shows from the helpers in `missionsit/module_home.py`. The Overview, which spans every module, keeps its own island. Each page also has a `get_attention` method that returns its Waiting on you rows. The Overview gathers them from every home, so its Waiting on you list and the Needs Attention section of its menu leave nothing out. That menu section is filled in the browser by `missionsit/public/js/overview_menu.js`, shows only what has something waiting, and drops an item once its work is done.

## ⚙️ Stripe setup

1. Install Frappe's [payments](https://github.com/frappe/payments) app on the site.
2. Open **Stripe Settings** and add a record with your publishable key and your secret key.
3. With more than one such record, choose the one that gifts go to in **Configs > Web App Settings**.
4. In the same place, switch on **Online Giving**.

Then make a **Donation Page** with a missionary and a slug, tick **Allow Recurring Gifts** if you want monthly gifts, and share `/donate/<slug>`. A link from a campaign, `/donate/<slug>?campaign=<id>`, credits the gift to that campaign too. There is no webhook to set up: the site asks Stripe itself.

For receipts of the gifts that repeat, switch on Stripe's email for successful payments. Gifts that repeat keep coming in while Online Giving is off, until each one is cancelled. Cancel or pause them here and not in Stripe, so that both say the same.

Try it with Stripe's test keys first, and delete the test gifts afterwards: they count like any other gift until you do. Refund a gift in Stripe, and then correct or delete it here by hand. Other payment services than Stripe are not supported.

## 🆘 Support

If you need help setting up the app or configuring it, [open an issue on GitHub](https://github.com/IBToolsDev/missionsit/issues).

## 🤖 AI Policy

Pull requests that contain only AI-generated code with no personal input from the contributor will be delayed or rejected. Describe the problem you are solving in your own words in the pull request body.

## 🤝 Contributing

Contributions are very welcome! If you plan any large contributions, please open an issue first so we can coordinate.

### Before you open a pull request

Run `pre-commit install` once after cloning, then before every commit:

```bash
pre-commit run --files <changed files>
```

Run the test suite on a test site (not a site with data you need):

```bash
bench --site test.localhost run-tests --app missionsit
```

### DocType naming

Every app DocType is prefixed with its module (`Mit <Module> <Name>`), matching the convention used by `mit_web_app`. This keeps MissionsIT from shadowing a DocType owned by another app, and makes it clear from any DocType name which module owns it. When you add a new DocType, follow the same pattern.

### Managing app data

**Fixtures** (`hooks.py` → `fixtures`) are app-owned data re-applied on every `bench migrate`. The current fixtures are the custom **Role** records.

**After-install data** (`missionsit/setup/__init__.py` → `after_install`) is user-owned starter data applied once on new installs only. Users can modify or delete it freely; it will not be recreated on migration.

**Patches** (`patches.txt`) are versioned, one-time data migrations. Add a new line directly above the last one, `work_out_totals_again`, which stays last because it works out the totals after every other correction. When a new patch changes amounts, also change the comment behind that last line, so that sites that already ran it run it again.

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
