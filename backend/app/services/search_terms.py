"""Vocabulary that lets a search find records worded differently from the query.

Every entry is written the way a reader would type it; `search_query` normalizes case, accents and
punctuation before comparing. Add to these tables when a search misses records for want of a synonym,
then run `python -m evals.search` to check that nothing else got worse.
"""

_ABSENCE_OF_CHOICE = ("absence of choice", "absence of a choice", "failure to choose")

EQUIVALENT_TERMS: tuple[tuple[str, ...], ...] = (
    ("tacit", "implied", "implicit"),
    ("tacitly", "impliedly", "implicitly"),
    ("choose", "chosen", "choice"),
    ("dépeçage", "splitting of the contract", "different laws for different parts"),
    ("public policy", "ordre public", "public order"),
    ("overriding mandatory", "internationally mandatory", "lois de police", "Eingriffsnormen"),
    ("non-State law", "rules of law", "lex mercatoria"),
    ("party autonomy", "freedom of choice"),
    _ABSENCE_OF_CHOICE,
    ("closest connection", "most significant relationship", "closely connected"),
    ("conflict of laws", "private international law"),
    ("governing law", "applicable law", "proper law"),
    ("arbitral tribunal", "arbitrator"),
    ("employment", "labour", "labor"),
    ("HCCH Principles", "Hague Principles"),
    ("PICC", "UNIDROIT Principles"),
    ("PILA", "IPRG", "LDIP", "Private International Law Act"),
    ("CISG", "Convention on Contracts for the International Sale of Goods", "Vienna Sales Convention"),
    ("Rome Convention", "1980 Rome Convention", "Convention on the law applicable to contractual obligations"),
    ("Mexico Convention", "Inter-American Convention on the Law Applicable to International Contracts"),
    ("BGH", "Bundesgerichtshof"),
    ("BGer", "BGE", "Bundesgericht", "Swiss Federal Supreme Court", "Federal Supreme Court of Switzerland"),
)
"""Groups whose members mean the same to a choice of law researcher."""

ONE_WAY_TERMS: dict[str, tuple[str, ...]] = {
    "no choice of law": _ABSENCE_OF_CHOICE,
    "did not choose": _ABSENCE_OF_CHOICE,
    "not chosen": _ABSENCE_OF_CHOICE,
    "Rome I": ("Rome I", "593/2008"),
}
"""What to look up for an expression that is no use as a synonym itself. PostgreSQL ignores words such as "not" and
"I", so looking up "not chosen" would find every record with "chosen", and "Rome I" every record with "Rome"."""

JURISDICTION_ALIASES: dict[str, tuple[str, ...]] = {
    "Argentina": ("Argentine", "Argentinian"),
    "Australia": ("Australian",),
    "Austria": ("Austrian",),
    "Belgium": ("Belgian",),
    "Bolivia": ("Bolivian",),
    "Brazil": ("Brazilian",),
    "Bulgaria": ("Bulgarian",),
    "Canada": ("Canadian",),
    "Chile": ("Chilean",),
    "China (Mainland)": ("Chinese", "PRC", "People's Republic of China"),
    "Colombia": ("Colombian",),
    "Croatia": ("Croatian",),
    "Czech Republic": ("Czech", "Czechia"),
    "Denmark": ("Danish",),
    "Egypt": ("Egyptian",),
    "Estonia": ("Estonian",),
    "European Union": ("EU",),
    "Finland": ("Finnish",),
    "France": ("French",),
    "Germany": ("German",),
    "Greece": ("Greek",),
    "Guatemala": ("Guatemalan",),
    "Hungary": ("Hungarian",),
    "India": ("Indian",),
    "Indonesia": ("Indonesian",),
    "Iran": ("Iranian",),
    "Ireland": ("Irish",),
    "Israel": ("Israeli",),
    "Italy": ("Italian",),
    "Japan": ("Japanese",),
    "Kenya": ("Kenyan",),
    "Kuwait": ("Kuwaiti",),
    "Latvia": ("Latvian",),
    "Lebanon": ("Lebanese",),
    "Lithuania": ("Lithuanian",),
    "Malaysia": ("Malaysian",),
    "Mexico": ("Mexican",),
    "Morocco": ("Moroccan",),
    "Netherlands": ("Dutch",),
    "New Zealand": ("NZ",),
    "Nigeria": ("Nigerian",),
    "Norway": ("Norwegian",),
    "Panama": ("Panamanian",),
    "Paraguay": ("Paraguayan",),
    "Peru": ("Peruvian",),
    "Philippines": ("Philippine", "Filipino"),
    "Poland": ("Polish",),
    "Portugal": ("Portuguese",),
    "Romania": ("Romanian",),
    "Russia": ("Russian",),
    "Saudi Arabia": ("Saudi", "KSA"),
    "Singapore": ("Singaporean",),
    "Slovakia": ("Slovak",),
    "Slovenia": ("Slovenian",),
    "South Africa": ("South African",),
    "Spain": ("Spanish",),
    "Sweden": ("Swedish",),
    "Switzerland": ("Swiss",),
    "Taiwan": ("Taiwanese",),
    "Thailand": ("Thai",),
    "Tunisia": ("Tunisian",),
    "Türkiye": ("Turkish", "Turkey"),
    "Ukraine": ("Ukrainian",),
    "United Arab Emirates": ("UAE", "Emirati"),
    "United Kingdom": ("UK", "British", "English", "England", "Great Britain"),
    "United States of America": ("US", "USA", "U.S.", "United States", "American"),
    "Uruguay": ("Uruguayan",),
    "Venezuela": ("Venezuelan",),
    "Vietnam": ("Vietnamese",),
}
"""Other names for a jurisdiction, keyed by the name CoLD publishes."""

VERSUS_WORDS = frozenset({"v", "vs", "versus"})
"""Words between the parties to a case. `data_views.search_normalize` removes the same ones from every record, so a
search that kept them, even in a quoted phrase, would find nothing."""

STOP_WORDS = (
    frozenset(
        """a about all also am an and any are as at be been being but by can could did do does for from had
    happen happens has have how i if in into is it its may me might must my no not of on or our shall should so
    such than that the their them then there these they this those to under upon us was we were what when where
    whether which who whom whose why will with would you your""".split()
    )
    | VERSUS_WORDS
)
"""Words a query can lose without changing what it asks for."""
