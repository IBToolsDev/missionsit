# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Which country a person or a list means: "North Korea", "DPRK", "Viet Nam", "USA" or "Türkiye".

A Country record has one spelling, but people and lists use many. Where a country comes in as text, look it
up with find_country. When it finds none, do not leave the field at None: Frappe then fills in the site's own
country, and a church in a restricted country would show there on the public map (mit_directory_church.py).

Names in English and Spanish, and the ISO letter codes, come from Babel. OTHER_NAMES has the rest: old names,
abbreviations, and parts of a country that people give as one.
"""

import re
import unicodedata
from functools import lru_cache

import frappe

LANGUAGES = ("en", "es")
# By the names in Frappe's Country list. The order of the words, accents and "the" make no difference, and
# FORMS_OF_GOVERNMENT may be left out, so "Islamic Republic of Iran" needs no entry.
OTHER_NAMES = {
	"Afghanistan": ("Afghan",),
	"Algeria": ("Algerian", "Algerie"),
	"Azerbaijan": ("Azerbaidjan", "Azerbaijani"),
	"Bahrain": ("Bahrein",),
	"Bangladesh": ("Bangla Desh", "East Pakistan"),
	"Bonaire, Sint Eustatius and Saba": ("Bonaire",),
	"Bosnia and Herzegovina": ("Bosnia",),
	"Brunei Darussalam": ("Negara Brunei Darussalam", "Negara Brunei"),
	"Cambodia": ("Kampuchea",),
	"Cape Verde": ("Cabo Verde",),
	"China": (
		"PRC",
		"PR China",
		"Mainland China",
		"Communist China",
		"Red China",
		"Tibet",
		"Xinjiang",
		"East Turkestan",
		"Inner Mongolia",
	),
	"Comoros": ("Comoro Islands", "Comoros Islands", "Comores"),
	"Congo": ("Congo Republic", "Congo Brazzaville"),
	"Congo, The Democratic Republic of the": (
		"DR Congo",
		"DRC",
		"RDC",
		"Congo Kinshasa",
		"Democratic Congo",
		"Zaire",
	),
	"Czech Republic": ("Czech", "Czechoslovakia", "Republica Checa"),
	"Egypt": ("United Arab Republic", "Misr"),
	"Falkland Islands (Malvinas)": ("Falklands", "Malvinas"),
	"Holy See (Vatican City State)": ("Vatican", "Holy See", "Vatican City State"),
	"Hong Kong": ("Hongkong", "Hong Kong SAR", "Hong Kong China"),
	"Iran": ("IR Iran", "Persia"),
	"Iraq": ("Iraqi Kurdistan", "Kurdistan Region of Iraq"),
	"Ireland": ("Eire",),
	"Ivory Coast": ("Cote d Ivoire", "Costa de Marfil"),
	"Jordan": ("Hashemite Kingdom of Jordan", "Transjordan"),
	"Kazakhstan": ("Kazakstan", "Kazakh", "Qazaqstan"),
	"Korea, Democratic Peoples Republic of": (
		"DPRK",
		"DPR Korea",
		"NK",
		"Democratic Republic of Korea",
		"Peoples Republic of Korea",
		"Democratic Peoples Republic of North Korea",
		"Republica Popular Democratica de Corea",
	),
	"Korea, Republic of": ("ROK",),
	"Kuwait": ("Koweit",),
	"Kyrgyzstan": ("Kyrgyz", "Kyrgyzia", "Kirghizia", "Kirgizia", "Kirghizstan", "Kirgizstan"),
	"Lao Peoples Democratic Republic": ("Lao", "Lao PDR", "Laos PDR", "Laotian"),
	"Libya": ("Libyan", "Libyan Arab Jamahiriya", "Great Socialist Peoples Libyan Arab Jamahiriya"),
	"Macao": ("Macau", "Macao SAR", "Macau SAR", "Macau China"),
	"Macedonia": ("FYROM", "Former Yugoslav Republic of Macedonia"),
	"Malaysia": ("Malaya", "West Malaysia", "East Malaysia", "Peninsular Malaysia", "Sabah", "Sarawak"),
	"Maldives": ("Maldive", "Maldive Islands", "Maldives Islands"),
	"Mauritania": ("Mauretania", "Mauritanie"),
	"Micronesia, Federated States of": ("FSM", "Micronesia Fed Sts"),
	"Morocco": ("Moroccan", "Maroc"),
	"Myanmar": ("Burma", "Birmania", "Birmanie", "Burmese"),
	"Netherlands": ("Holland", "Holanda"),
	"Oman": ("Muscat and Oman",),
	"Palestinian Territory, Occupied": ("Palestine", "Gaza", "Gaza Strip", "West Bank", "West Bank and Gaza"),
	"Papua New Guinea": ("PNG",),
	"Qatar": ("Katar",),
	"Russian Federation": (
		"Russian",
		"Russian Fed",
		"Federacion Rusa",
		"Federacion de Rusia",
		"Soviet Union",
		"Union of Soviet Socialist Republics",
		"USSR",
	),
	"Saudi Arabia": ("KSA", "Saudi", "Saudi Arabian", "Arabia Saudita"),
	"Slovakia": ("Slovak",),
	"Somalia": ("Somali", "Somaliland", "Puntland"),
	"South Africa": ("RSA",),
	"Sri Lanka": ("Ceylon",),
	"Sudan": ("North Sudan", "Sudanese"),
	"Syria": ("Syrian", "Syrian Arab Republic", "Republica Arabe Siria"),
	"Taiwan": (
		"Republic of China",
		"Republica de China",
		"ROC",
		"Taiwan China",
		"Taiwan Province of China",
		"Chinese Taipei",
	),
	"Tajikistan": ("Tadjikistan", "Tadzhikistan", "Tajikstan", "Tajik"),
	"Timor-Leste": ("East Timor",),
	"Tunisia": ("Tunisian", "Tunisie"),
	"Turkmenistan": ("Turkmenia", "Turkmen"),
	"Türkiye": ("Turkey", "Turkey Turkiye", "Turkiye Cumhuriyeti", "Turkish", "TRNC", "Northern Cyprus"),
	"United Arab Emirates": ("UAE", "EAU", "Emirates", "Arab Emirates", "Dubai", "Abu Dhabi", "Sharjah"),
	"United Kingdom": (
		"UK",
		"Britain",
		"Great Britain",
		"United Kingdom of Great Britain and Northern Ireland",
		"England",
		"Scotland",
		"Wales",
		"Northern Ireland",
		"Inglaterra",
		"Escocia",
	),
	"United States": (
		"United States of America",
		"America",
		"State of Georgia",
		"Estados Unidos de America",
		"EE UU",
		"EEUU",
		"EUA",
	),
	"Uzbekistan": ("Uzbekstan", "Uzbek"),
	"Vietnam": ("Viet Nam", "SR Vietnam", "SR Viet Nam", "SRV", "North Vietnam", "South Vietnam"),
	"Virgin Islands, British": ("BVI",),
	"Virgin Islands, U.S.": ("USVI",),
	"Yemen": ("North Yemen", "South Yemen", "Yemeni"),
}
FORMS_OF_GOVERNMENT = frozenset(
	"""arab commonwealth democratic emirate federal federation islamic kingdom peoples republic socialist state
	sultanate union united
	arabe democratica estado islamica popular reino republica socialista""".split()
)
WORDS_LEFT_OUT = frozenset(("the", "of", "and", "de", "del", "la", "el", "y"))
SHORT_WORDS = {
	"rep": "republic",
	"dem": "democratic",
	"people": "peoples",
	"st": "saint",
	"n": "north",
	"s": "south",
}


def find_country(text: str | None, countries: dict[str, str] | None = None) -> str | None:
	"""The Country record that *text* names, or None when it is empty or not known. For many rows, pass
	get_countries() as *countries*, so that they are read once."""
	return (get_countries() if countries is None else countries).get(get_standard_name(text))


def get_countries() -> dict[str, str]:
	"""The site's Country records by their standard name."""
	records = frappe.get_all("Country", pluck="name")
	# Where a site has two records for one country, the one with the standard name wins.
	records.sort(key=lambda name: name == get_standard_name(name))
	return {get_standard_name(name): name for name in records}


def get_standard_name(text: str | None) -> str:
	"""Frappe's own name for the country that *text* gives in any known spelling or code. The plain words
	of *text* when it is not known, such as a country that the site added."""
	words = _words(text)
	known = _known_names()
	return (
		known.get(_key(words))
		or known.get(_key([word for word in words if word not in FORMS_OF_GOVERNMENT]))
		or _key(words)
	)


@lru_cache(maxsize=1)
def _known_names() -> dict[str, str]:
	"""Each known spelling and code, as its _key, with Frappe's name for the country."""
	from babel import Locale
	from babel.core import get_global
	from frappe.geo.country_info import get_all

	codes = {info["code"].upper(): name for name, info in get_all().items()}
	spellings = [(name, name) for name in codes.values()]
	spellings += [(name, other) for name, others in OTHER_NAMES.items() for other in others]
	# Not Namibia's NA: "NA" and "N/A" mostly say that there is no answer.
	spellings += [(name, code) for code, name in codes.items() if code != "NA"]
	for language in LANGUAGES:
		territories = Locale(language).territories
		spellings += [(name, territories[code]) for code, name in codes.items() if code in territories]
	# The three-letter codes that stand for one country. The numeric codes look like calling codes, and the
	# old two-letter ones like states: CT, MI and NH.
	spellings += [
		(codes[current[0]], code)
		for code, current in get_global("territory_aliases").items()
		if len(code) == 3 and code.isalpha() and len(current) == 1 and current[0] in codes
	]
	known = {}
	for name, spelling in spellings:
		known.setdefault(_key(_words(spelling)), name)
	return known


def _words(text: str | None) -> list[str]:
	"""*text* as plain words: lower case, no accents or punctuation, "U.S.A." and "U S A" as one word."""
	text = re.sub(r"['`\u2018\u2019\u00b4\u02bc]", "", text or "")
	text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
	text = re.sub(r"[\W_]+", " ", text.casefold())
	text = re.sub(r"\b\w(?: \w\b)+", lambda letters: letters.group().replace(" ", ""), text)
	return [SHORT_WORDS.get(word, word) for word in text.split()]


def _key(words: list[str]) -> str:
	# "LA" and "DE" are country codes, not small words.
	return " ".join(sorted([word for word in words if word not in WORDS_LEFT_OUT] or words))
