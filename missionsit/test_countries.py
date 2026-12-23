# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for finding the country that a person or a list means, and that no spelling of a restricted country
leaves a church in the public directory."""

import frappe
from frappe.geo.country_info import get_all
from frappe.tests import IntegrationTestCase

from missionsit.countries import OTHER_NAMES, _known_names, find_country, get_countries
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import RESTRICTED_COUNTRIES

SPELLINGS = {
	"Afghanistan": ("Islamic Republic of Afghanistan", "Afganistán", "AF"),
	"Algeria": ("People's Democratic Republic of Algeria", "Argelia"),
	"Azerbaijan": ("Republic of Azerbaijan", "Azerbaiyán"),
	"Bahrain": ("Kingdom of Bahrain", "Baréin"),
	"Bangladesh": ("People's Republic of Bangladesh", "BGD"),
	"Bhutan": ("Kingdom of Bhutan", "Bután"),
	"Brunei Darussalam": ("Brunei", "Negara Brunei Darussalam", "BRN"),
	"China": ("PRC", "P.R.C.", "PR China", "People's Republic of China", "Mainland China", "CHN"),
	"Comoros": ("Union of the Comoros", "The Comoros", "Comoras"),
	"Cuba": ("Republic of Cuba", "CUB"),
	"Egypt": ("Arab Republic of Egypt", "Egypt, Arab Rep.", "Egipto"),
	"Eritrea": ("State of Eritrea",),
	"Iran": ("Islamic Republic of Iran", "Iran (Islamic Republic of)", "I.R. Iran", "Persia", "Irán"),
	"Iraq": ("Republic of Iraq", "Irak"),
	"Jordan": ("Hashemite Kingdom of Jordan", "Jordania"),
	"Kazakhstan": ("Kazakstan", "Republic of Kazakhstan", "Kazajistán"),
	"Korea, Democratic Peoples Republic of": (
		"North Korea",
		"N. Korea",
		"Korea, North",
		"Korea (North)",
		"DPRK",
		"D.P.R.K.",
		"DPR Korea",
		"Democratic People\u2019s Republic of Korea",
		"Korea, Dem. People's Rep.",
		"Corea del Norte",
		"KP",
		"PRK",
	),
	"Kuwait": ("State of Kuwait", "Koweit"),
	"Kyrgyzstan": ("Kyrgyz Republic", "Kirghizia", "Kirguistán"),
	"Lao Peoples Democratic Republic": (
		"Laos",
		"Lao PDR",
		"Lao P.D.R.",
		"Lao People's Democratic Republic",
		"LA",
		"LAO",
	),
	"Libya": ("Libyan Arab Jamahiriya", "State of Libya", "Libia"),
	"Malaysia": ("Malasia", "MYS"),
	"Maldives": ("The Maldives", "Republic of Maldives", "Maldivas"),
	"Mauritania": ("Islamic Republic of Mauritania",),
	"Morocco": ("Kingdom of Morocco", "Marruecos"),
	"Myanmar": ("Burma", "Myanmar (Burma)", "Union of Burma", "Republic of the Union of Myanmar", "Birmania"),
	"Nicaragua": ("Republic of Nicaragua", "NIC"),
	"Oman": ("Sultanate of Oman", "Omán"),
	"Pakistan": ("Islamic Republic of Pakistan", "Pakistán"),
	"Qatar": ("State of Qatar", "Catar"),
	"Russian Federation": ("Russia", "USSR", "Soviet Union", "Rusia", "RUS"),
	"Saudi Arabia": ("KSA", "K.S.A.", "Kingdom of Saudi Arabia", "Arabia Saudí", "Arabia Saudita"),
	"Somalia": ("Federal Republic of Somalia", "Somaliland"),
	"Sudan": ("The Sudan", "Republic of the Sudan", "Sudán"),
	"Syria": ("Syrian Arab Republic", "Syrian Arab Rep.", "Siria"),
	"Tajikistan": ("Tadjikistan", "Tayikistán"),
	"Tunisia": ("Republic of Tunisia", "Túnez"),
	"Turkmenistan": ("Turkmenia", "Turkmenistán"),
	"Türkiye": ("Turkey", "Turkiye", "Republic of Turkey", "Turquía", "TUR"),
	"United Arab Emirates": ("UAE", "U.A.E.", "the Emirates", "Emiratos Árabes Unidos"),
	"Uzbekistan": ("Republic of Uzbekistan", "Uzbekistán"),
	"Vietnam": ("Viet Nam", "Socialist Republic of Vietnam", "Viet Nam, Socialist Republic of", "VNM"),
	"Yemen": ("Republic of Yemen", "Yemen, Rep."),
	"Congo": ("Republic of the Congo", "Congo-Brazzaville"),
	"Congo, The Democratic Republic of the": (
		"DRC",
		"DR Congo",
		"Democratic Republic of Congo",
		"Democratic Congo",
		"Zaire",
	),
	"Czech Republic": ("Czechia", "República Checa"),
	"Georgia": ("Republic of Georgia", "GE"),
	"Germany": ("Alemania", "Federal Republic of Germany", "DE"),
	"Ireland": ("Republic of Ireland", "Irlanda"),
	"Ivory Coast": ("Côte d'Ivoire", "Cote d\u2019Ivoire", "Costa de Marfil"),
	"Korea, Republic of": ("South Korea", "S. Korea", "Republic of Korea", "Korea, Rep.", "Corea del Sur"),
	"Micronesia, Federated States of": ("Micronesia", "FSM"),
	"Netherlands": ("The Netherlands", "Holland"),
	"South Sudan": ("Republic of South Sudan",),
	"Taiwan": ("Taiwan, Province of China", "Republic of China"),
	"United Kingdom": ("UK", "U.K.", "GB", "Great Britain", "England", "Scotland", "Wales", "Inglaterra"),
	"United States": (
		"US",
		"USA",
		"U.S.",
		"U. S. A.",
		"United States of America",
		"State of Georgia",
		"EE.UU.",
		"Estados Unidos",
	),
	"Venezuela, Bolivarian Republic of": ("Venezuela",),
}


class TestCountries(IntegrationTestCase):
	def test_each_spelling_finds_its_country(self):
		countries = get_countries()
		for country, spellings in SPELLINGS.items():
			for text in (country, country.upper(), f"  {country} ", *spellings):
				self.assertEqual(find_country(text, countries), country, text)
		self.assertLessEqual(RESTRICTED_COUNTRIES, SPELLINGS.keys(), "each restricted country is tested")
		self.assertLessEqual(OTHER_NAMES.keys() | RESTRICTED_COUNTRIES, get_all().keys())

	def test_a_name_of_two_countries_or_of_none_is_not_guessed(self):
		nothing = ("Republic", "Islamic Republic", "Atlantis", "N/A", "NA", "-", "", None)
		for text in ("Korea", "Nort Korea", "+850", "NH", "AN", "Georgia, USA", *nothing):
			self.assertIsNone(find_country(text), text)

	def test_a_country_the_site_named_itself_is_found(self):
		for name, code in (("Kurdistan", "iq"), ("Burma", "mm")):
			frappe.get_doc({"doctype": "Country", "country_name": name, "code": code}).insert(
				ignore_if_duplicate=True
			)
		self.assertEqual(find_country("the KURDISTAN"), "Kurdistan")
		self.assertEqual(find_country("Burma"), "Myanmar", "Frappe's own record comes first")

	def test_a_church_is_private_by_the_code_of_its_country_record_too(self):
		for name, code, visibility in (("Tierra Uno", "kp", "Private"), ("Tierra Dos", "jp", "Public")):
			frappe.get_doc({"doctype": "Country", "country_name": name, "code": code}).insert()
			church = frappe.get_doc(
				{
					"doctype": "Mit Directory Church",
					"church_name": name,
					"country": name,
					"visibility": "Public",
				}
			).insert()
			self.assertEqual(church.visibility, visibility, name)

	def test_no_spelling_of_a_restricted_country_leaves_a_church_public(self):
		countries = get_countries()
		for spelling, country in _known_names().items():
			if country not in RESTRICTED_COUNTRIES:
				continue
			for value in (find_country(spelling, countries), spelling):
				church = frappe.get_doc(
					{"doctype": "Mit Directory Church", "country": value, "visibility": "Public"}
				)
				church.run_method("validate")
				self.assertEqual(church.visibility, "Private", spelling)
