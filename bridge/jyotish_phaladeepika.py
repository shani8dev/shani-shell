"""Pure Phaladeepika / Jataka Parijata rules on a whole-sign D1 chart.

No dependency on the rest of the bridge: every function takes a chart dict
with ``planets`` (each with ``name`` and ``sign``), optionally ``houses``
(12 dicts with ``sign``) and ``ascendant_sign``. Nothing is mutated, no file
or network access happens, and no deterministic death or marriage-failure
prediction is ever emitted -- these are pattern detectors only.

Every emitted string and every emitted dict carries a source tag, e.g.
``(source: Phaladeepika VI.19)``. Where a rule has competing readings the
chosen reading is named in the function docstring; the caller can pick the
other one by calling a different detector rather than by toggling a global.
"""

from __future__ import annotations

from itertools import combinations

SIGNS = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)

SIGN_RULERS = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Saturn",
    "Pisces": "Jupiter",
}

PLANET_NAMES = (
    "Sun",
    "Moon",
    "Mars",
    "Mercury",
    "Jupiter",
    "Venus",
    "Saturn",
    "Rahu",
    "Ketu",
)

#: Phaladeepika VI.8 explicitly excludes the Moon from "benefic planets".
NATURAL_BENEFICS = frozenset(("Mercury", "Jupiter", "Venus"))
NATURAL_MALEFICS = frozenset(("Sun", "Mars", "Saturn", "Rahu", "Ketu"))
MAJOR_PLANETS = frozenset(("Mars", "Mercury", "Jupiter", "Venus", "Saturn"))

#: Whole-sign aspects. Nodes use the common 5/7/9 view (Jataka Parijata VII.75).
ASPECT_OFFSETS = {
    "Mars": (4, 7, 8),
    "Mercury": (7,),
    "Jupiter": (5, 7, 9),
    "Venus": (7,),
    "Saturn": (3, 7, 10),
    "Rahu": (5, 7, 9),
    "Ketu": (5, 7, 9),
}

KENDRA = (1, 4, 7, 10)
PANAPHARA = (2, 5, 8, 11)
APOKLIMA = (3, 6, 9, 12)
TRIKONA = (1, 5, 9)
UPACHAYA = (3, 6, 10, 11)
DUSTHANA = (6, 8, 12)
GOOD_HOUSES = (1, 4, 7, 9, 10)

EXALTATION = {
    "Sun": "Aries",
    "Moon": "Taurus",
    "Mars": "Capricorn",
    "Mercury": "Virgo",
    "Jupiter": "Cancer",
    "Venus": "Pisces",
    "Saturn": "Libra",
}
DEBILITATION = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mars": "Cancer",
    "Mercury": "Pisces",
    "Jupiter": "Capricorn",
    "Venus": "Virgo",
    "Saturn": "Aries",
}
OWN_SIGNS = {
    "Sun": ("Leo",),
    "Moon": ("Cancer",),
    "Mars": ("Aries", "Scorpio"),
    "Mercury": ("Gemini", "Virgo"),
    "Jupiter": ("Sagittarius", "Pisces"),
    "Venus": ("Taurus", "Libra"),
    "Saturn": ("Capricorn", "Aquarius"),
}

#: Phaladeepika VI.44, in bhava order 1..12.
GOOD_BHAVA_YOGAS = (
    "Chamara",
    "Dhenu",
    "Saurya",
    "Jaladhi",
    "Chhatra",
    "Astra",
    "Kama",
    "Asura",
    "Bhagya",
    "Khyati",
    "Suparijata",
    "Musala",
)
#: No classical list of twelve *bad* bhava names is cited in the sources
#: checked. These are derived inverse labels, not traditional names.
BAD_BHAVA_YOGAS = tuple(f"Asubha {n}th bhava yoga" for n in range(1, 13))

SOURCE_VESI = "Phaladeepika VI.8-10"
SOURCE_KARTARI = "Phaladeepika VI.8, VI.11"
SOURCE_VASUMAT = "Phaladeepika VI.19-20"
SOURCE_AMALA = "Phaladeepika VI.19; Jataka Parijata VII.119"
SOURCE_PUSHKALA = "Phaladeepika VI.19-20"
SOURCE_SUBHAMALA = "Phaladeepika VI.21-23"
SOURCE_TRIMURTHI = "Phaladeepika VI.28"
SOURCE_PARIVARTANA = "Phaladeepika VI.32-34"
SOURCE_ADHIYOGA = "Phaladeepika VI.42-43; Jataka Parijata VII.113-115"
SOURCE_BHAVA = "Phaladeepika VI.44"
SOURCE_MAHABHAGYA = "Phaladeepika VI.14-15"
SOURCE_SAKATA = "Phaladeepika VI.14, VI.17"
SOURCE_ADHAMA = "Phaladeepika VI.14, VI.18"
SOURCE_GRAHAN = "Jataka Parijata VII.75-76"
SOURCE_PITRU = "BPHS II.83.20-30; Jataka Parijata IX.51-53"
SOURCE_GANDANTA = "Jataka Parijata IX.45; Phaladeepika XII.9"
SOURCE_KEMADRUMA = "Phaladeepika VI.5-6; Jataka Parijata VII.71-83"

DOSHA_SOURCES = {
    "grahan": SOURCE_GRAHAN,
    "pitru": SOURCE_PITRU,
    "gandanta": SOURCE_GANDANTA,
    "kemadruma": SOURCE_KEMADRUMA,
}

#: Jataka Parijata IX.45 gives 1.5 ghatis (36 minutes = 0.75 degrees) at a
#: water-to-fire junction; the common later reading is 2 ghatis = 1 degree.
GANDANTA_WINDOW_DEGREES = 0.75
WIDE_GRAHAN_ORB_DEGREES = 10.0

WATER_SIGNS = ("Pisces", "Cancer", "Scorpio")
FIRE_SIGNS = ("Aries", "Leo", "Sagittarius")


def _tag(text: str, source: str) -> str:
    """Attach a provenance tag once, even to caller-supplied reason text."""
    return text if "(source:" in text else f"{text} (source: {source})"


def _index(sign: str) -> int:
    return SIGNS.index(sign) % 12


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _lagna_sign(chart: dict) -> str | None:
    houses = chart.get("houses") or []
    if houses and houses[0].get("sign"):
        return houses[0]["sign"]
    return chart.get("ascendant_sign")


def _house_sign(chart: dict, house_number: int) -> str | None:
    houses = chart.get("houses") or []
    if len(houses) >= house_number and houses[house_number - 1].get("sign"):
        return houses[house_number - 1]["sign"]
    lagna = _lagna_sign(chart)
    return SIGNS[(_index(lagna) + house_number - 1) % 12] if lagna else None


def _by_name(chart: dict) -> dict:
    return {p["name"]: p for p in chart.get("planets", [])}


def _house_of(sign: str, from_sign: str) -> int:
    """Whole-sign house number of ``sign`` counted from ``from_sign``."""
    return ((_index(sign) - _index(from_sign)) % 12) + 1


def _offset(sign: str, from_sign: str) -> int:
    return ((_index(sign) - _index(from_sign)) % 12) + 1


def _occupants(
    chart: dict, house_number: int, from_sign: str, exclude: tuple[str, ...] = ()
) -> list:
    return [
        p
        for p in chart.get("planets", [])
        if p["name"] not in exclude and _house_of(p["sign"], from_sign) == house_number
    ]


def _occupies_sign(
    chart: dict, sign: str, names: tuple[str, ...] | frozenset[str]
) -> list:
    return [
        p for p in chart.get("planets", []) if p["sign"] == sign and p["name"] in names
    ]


def _aspects(planet: dict, sign: str) -> bool:
    return _offset(sign, planet["sign"]) in ASPECT_OFFSETS.get(planet["name"], (7,))


def _aspectors(chart: dict, sign: str, names: tuple[str, ...] | frozenset[str]) -> list:
    return [
        p for p in chart.get("planets", []) if p["name"] in names and _aspects(p, sign)
    ]


def _dignity(planet: dict) -> str:
    if planet.get("dignity"):
        return planet["dignity"]
    name, sign = planet["name"], planet["sign"]
    if EXALTATION.get(name) == sign:
        return "Exalted"
    if DEBILITATION.get(name) == sign:
        return "Debilitated"
    if sign in OWN_SIGNS.get(name, ()):
        return "Own Sign"
    return "Neutral"


def _lord_is_strong(chart: dict, lord_name: str, lagna: str) -> bool:
    lord = _by_name(chart).get(lord_name)
    if not lord:
        return False
    return (
        _dignity(lord) in ("Exalted", "Own Sign")
        or _house_of(lord["sign"], lagna) in KENDRA + TRIKONA
    )


def _dispositor_is_strong(chart: dict, planet: dict, lagna: str) -> bool:
    dispositor = SIGN_RULERS.get(planet["sign"])
    return bool(dispositor and _lord_is_strong(chart, dispositor, lagna))


def _longitude(planet: dict) -> float:
    value = planet.get("sidereal_longitude")
    if value is None:
        value = _index(planet["sign"]) * 30.0 + float(planet.get("degree", 0))
    return float(value) % 360.0


def _junction_distance(planet: dict) -> float | None:
    """Degrees from the nearest water-to-fire sign junction (JP IX.45)."""
    sign, lon = planet["sign"], _longitude(planet)
    deg = lon % 30.0
    if sign in WATER_SIGNS:
        return 30.0 - deg
    if sign in FIRE_SIGNS:
        return deg
    return None


def _in_gandanta(planet: dict, window: float = GANDANTA_WINDOW_DEGREES) -> bool:
    distance = _junction_distance(planet)
    return distance is not None and distance <= window


# ---------------------------------------------------------------------------
# Yoga detectors
# ---------------------------------------------------------------------------


def detect_vesi_vasi(chart: dict) -> list:
    """Vesi (2nd) / Vasi (12th) from the Sun, with Subha and Papa variants.

    Phaladeepika VI.8 counts from the Sun and excludes the Moon from the
    benefic group. Some modern tables count from the Lagna or Moon; those are
    a different rule and are not emitted here.
    """
    sun = _by_name(chart).get("Sun")
    if not sun:
        return []
    out = []
    groups = {}
    for house, label, number in ((2, "Vesi", "2nd"), (12, "Vasi", "12th")):
        occ = _occupants(chart, house, sun["sign"], exclude=("Moon", "Sun"))
        groups[label] = occ
        if not occ:
            continue
        names = ", ".join(p["name"] for p in occ)
        if all(p["name"] in NATURAL_BENEFICS for p in occ):
            out.append(
                _tag(f"Subha{label} Yoga ({names} in {number} from Sun)", SOURCE_VESI)
            )
        elif all(p["name"] in NATURAL_MALEFICS for p in occ):
            out.append(
                _tag(f"Papa{label} Yoga ({names} in {number} from Sun)", SOURCE_VESI)
            )
    good = all(
        groups[k] and all(p["name"] in NATURAL_BENEFICS for p in groups[k])
        for k in ("Vesi", "Vasi")
    )
    bad = all(
        groups[k] and all(p["name"] in NATURAL_MALEFICS for p in groups[k])
        for k in ("Vesi", "Vasi")
    )
    if good:
        out.append(
            _tag(
                "Subhobhayachari Yoga (benefics in 2nd and 12th from Sun)", SOURCE_VESI
            )
        )
    if bad:
        out.append(
            _tag("Papobhayachari Yoga (malefics in 2nd and 12th from Sun)", SOURCE_VESI)
        )
    return out


def detect_kartari(chart: dict) -> list:
    """Subhakartari / Papakartari from the 2nd and 12th of the Lagna.

    Jataka Parijata VII.125-127 leaves the Sun and Moon out of the count.
    """
    lagna = _lagna_sign(chart)
    if not lagna:
        return []
    side2 = _occupants(chart, 2, lagna, exclude=("Sun", "Moon"))
    side12 = _occupants(chart, 12, lagna, exclude=("Sun", "Moon"))
    if not (side2 and side12):
        return []
    names = ", ".join(p["name"] for p in side2 + side12)
    all_sides = side2 + side12
    if all(p["name"] in NATURAL_BENEFICS for p in all_sides):
        return [_tag(f"Subhakartari Yoga ({names} around Lagna)", SOURCE_KARTARI)]
    if all(p["name"] in NATURAL_MALEFICS for p in all_sides):
        return [_tag(f"Papakartari Yoga ({names} around Lagna)", SOURCE_KARTARI)]
    return []


def detect_susubha(chart: dict) -> list:
    """Benefic in the 2nd from Lagna, unaspected by malefics (VI.8)."""
    lagna = _lagna_sign(chart)
    if not lagna:
        return []
    occ = [
        p
        for p in _occupants(chart, 2, lagna, exclude=("Moon",))
        if p["name"] in NATURAL_BENEFICS
    ]
    if not occ:
        return []
    target = _house_sign(chart, 2)
    if not target or _aspectors(chart, target, NATURAL_MALEFICS):
        return []
    names = ", ".join(p["name"] for p in occ)
    return [
        _tag(
            f"Susubha Yoga ({names} in 2nd from Lagna, no malefic aspect)",
            SOURCE_KARTARI,
        )
    ]


def detect_vasumat(chart: dict) -> list:
    """All benefics in upachaya houses from Lagna or Moon (VI.19)."""
    lagna = _lagna_sign(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna:
        return []
    benefics = [p for p in chart.get("planets", []) if p["name"] in NATURAL_BENEFICS]
    if len(benefics) != len(NATURAL_BENEFICS):
        return []
    out = []
    for label, ref in (("Lagna", lagna), ("Moon", moon["sign"] if moon else None)):
        if not ref:
            continue
        if all(_house_of(p["sign"], ref) in UPACHAYA for p in benefics):
            out.append(
                _tag(
                    f"Vasumat Yoga (benefics in upachaya from {label})", SOURCE_VASUMAT
                )
            )
    return out


def detect_amala(chart: dict) -> list:
    """Benefic in the 10th from Lagna or Moon (VI.19; JP VII.119)."""
    lagna = _lagna_sign(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna:
        return []
    out = []
    for label, ref in (("Lagna", lagna), ("Moon", moon["sign"] if moon else None)):
        if not ref:
            continue
        occ = _occupants(chart, 10, ref)
        benefics = [p["name"] for p in occ if p["name"] in NATURAL_BENEFICS]
        if benefics:
            out.append(
                _tag(
                    f"Amala Yoga ({', '.join(benefics)} in 10th from {label})",
                    SOURCE_AMALA,
                )
            )
    return out


def detect_pushkala(chart: dict) -> list:
    """Moon's dispositor + Lagna lord conjunct, placed well, benefic aspect.

    Phaladeepika VI.19 asks for a kendra or "very friendly" sign; sign
    friendship is not modelled, so own/exalted dignity is used as the
    sign-level proxy. No magnitude or death claim is implied.
    """
    lagna = _lagna_sign(chart)
    by = _by_name(chart)
    moon = by.get("Moon")
    if not lagna or not moon:
        return []
    lagna_lord = SIGN_RULERS.get(lagna)
    moon_lord = SIGN_RULERS.get(moon["sign"])
    a, b = by.get(lagna_lord), by.get(moon_lord)
    if not (a and b) or a["sign"] != b["sign"]:
        return []
    well_placed = _house_of(a["sign"], lagna) in KENDRA or _dignity(a) in (
        "Exalted",
        "Own Sign",
    )
    benefic_aspect = any(
        p["name"] in NATURAL_BENEFICS and _aspects(p, lagna)
        for p in chart.get("planets", [])
    )
    if not (well_placed and benefic_aspect):
        return []
    return [
        _tag(
            f"Pushkala Yoga ({lagna_lord} + {moon_lord} conjunct, benefic aspects Lagna)",
            SOURCE_PUSHKALA,
        )
    ]


def detect_subhamala(chart: dict) -> list:
    """Subhamala (benefics in 5/6/7) or Asubhamala (8/6/12), VI.21.

    The verse says "in regular order" without naming the reference point;
    this uses the Lagna. A Moon-centred reading is a separate variant.
    """
    lagna = _lagna_sign(chart)
    if not lagna:
        return []
    houses = {
        _house_of(p["sign"], lagna)
        for p in chart.get("planets", [])
        if p["name"] in NATURAL_BENEFICS
    }
    out = []
    if houses == {5, 6, 7}:
        out.append(
            _tag(
                "Subhamala Yoga (benefics in 5th, 6th, 7th from Lagna)",
                SOURCE_SUBHAMALA,
            )
        )
    if houses == {8, 6, 12}:
        out.append(
            _tag(
                "Asubhamala Yoga (benefics in 8th, 6th, 12th from Lagna)",
                SOURCE_SUBHAMALA,
            )
        )
    return out


def detect_gauri(chart: dict) -> list:
    """Dignified Moon in kendra/trikona aspected by Jupiter (VI.21, VI.25)."""
    lagna = _lagna_sign(chart)
    by = _by_name(chart)
    moon, jupiter = by.get("Moon"), by.get("Jupiter")
    if not (lagna and moon and jupiter):
        return []
    if (
        _dignity(moon) not in ("Exalted", "Own Sign")
        or _house_of(moon["sign"], lagna) not in KENDRA + TRIKONA
        or not _aspects(jupiter, moon["sign"])
    ):
        return []
    return [
        _tag(
            "Gauri Yoga (dignified Moon in kendra/trikona aspected by Jupiter)",
            SOURCE_SUBHAMALA,
        )
    ]


def detect_trimurthi(chart: dict) -> list:
    """Srikantha, Srinatha and Virinchi (Phaladeepika VI.28)."""
    lagna = _lagna_sign(chart)
    by = _by_name(chart)
    houses = chart.get("houses") or []
    if not lagna or not houses:
        return []

    def lord_of(house_number: int) -> str | None:
        sign = _house_sign(chart, house_number)
        return SIGN_RULERS.get(sign) if sign else None

    groups = (
        ("Srikantha", (lord_of(1), "Sun", "Moon")),
        ("Srinatha", ("Venus", lord_of(9), "Mercury")),
        ("Virinchi", ("Jupiter", lord_of(5), "Saturn")),
    )
    out = []
    for name, members in groups:
        if any(not member for member in members):
            continue
        planets = [by.get(member) for member in members]
        if not all(planets):
            continue
        if all(
            _house_of(p["sign"], lagna) in KENDRA + TRIKONA
            and _dignity(p) != "Debilitated"
            for p in planets
        ):
            out.append(
                _tag(
                    f"{name} Yoga ({', '.join(members)} in kendra/trikona, none debilitated)",
                    SOURCE_TRIMURTHI,
                )
            )
    return out


def _parivartana_class(house_a: int, house_b: int) -> str | None:
    """30 Dainya + 8 Khala + 28 Maha = 66 lord exchanges (VI.32).

    Dainya: either lord owns the 6th, 8th or 12th (11+10+9 = 30 pairs).
    Khala: the 3rd lord with one of the eight other non-dusthana lords.
    Maha: the remaining 28 pairs.
    """
    if house_a == house_b:
        return None
    if house_a in DUSTHANA or house_b in DUSTHANA:
        return "Dainya"
    if house_a == 3 or house_b == 3:
        return "Khala"
    return "Maha"


def detect_parivartana_classes(chart: dict) -> list:
    """Emit only exchanges that actually occur, classified Dainya/Khala/Maha."""
    by = _by_name(chart)
    out = []
    for h1, h2 in combinations(range(1, 13), 2):
        cls = _parivartana_class(h1, h2)
        if not cls:
            continue
        l1, l2 = (
            SIGN_RULERS.get(_house_sign(chart, h1)),
            SIGN_RULERS.get(_house_sign(chart, h2)),
        )
        p1, p2 = by.get(l1), by.get(l2)
        if not (p1 and p2):
            continue
        if SIGN_RULERS.get(p1["sign"]) == l2 and SIGN_RULERS.get(p2["sign"]) == l1:
            out.append(
                _tag(
                    f"{cls} Parivartana Yoga (lords of {_ordinal(h1)} and "
                    f"{_ordinal(h2)}: {l1} + {l2})",
                    SOURCE_PARIVARTANA,
                )
            )
    return out


def detect_adhiyoga(chart: dict) -> list:
    """Benefics in the 6th/7th/8th from Moon or Lagna (VI.42; JP VII.113)."""
    lagna = _lagna_sign(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna:
        return []
    out = []
    for label, ref in (("Moon", moon["sign"] if moon else None), ("Lagna", lagna)):
        if not ref:
            continue
        filled = [n for n in (6, 7, 8) if _occupants(chart, n, ref)]
        if not filled:
            continue
        benefic_houses = [
            n
            for n in filled
            if any(p["name"] in NATURAL_BENEFICS for p in _occupants(chart, n, ref))
        ]
        if benefic_houses:
            out.append(
                _tag(
                    f"{label} Adhiyoga (benefics in houses "
                    f"{', '.join(_ordinal(n) for n in benefic_houses)} from {label})",
                    SOURCE_ADHIYOGA,
                )
            )
    return out


def detect_bhava_yogas(
    chart: dict, names: tuple[str, ...] | None = None, kind: str = "good"
) -> list:
    """Parameterised 12-bhava rule from Phaladeepika VI.44.

    ``kind='good'``: bhava occupied/aspected by a benefic and its lord strong.
    ``kind='bad'``: inverse -- malefic influence with a weak lord. The bad
    names are derived labels, not a classical list (see BAD_BHAVA_YOGAS).
    """
    if kind not in ("good", "bad"):
        raise ValueError("kind must be 'good' or 'bad'")
    lagna = _lagna_sign(chart)
    if not lagna:
        return []
    labels = names or (GOOD_BHAVA_YOGAS if kind == "good" else BAD_BHAVA_YOGAS)
    if len(labels) != 12:
        raise ValueError("names must contain exactly 12 labels")
    group = NATURAL_BENEFICS if kind == "good" else NATURAL_MALEFICS
    out = []
    for n in range(1, 13):
        sign = _house_sign(chart, n)
        lord = SIGN_RULERS.get(sign) if sign else None
        lord_planet = _by_name(chart).get(lord)
        if not lord_planet:
            continue
        touched = bool(
            _occupies_sign(chart, sign, group) or _aspectors(chart, sign, group)
        )
        if kind == "good":
            lord_ok = (
                _dignity(lord_planet) in ("Exalted", "Own Sign")
                and _house_of(lord_planet["sign"], lagna) in GOOD_HOUSES
            )
            detail = f"bhava {_ordinal(n)} graced by benefic, lord {lord} strong"
        else:
            lord_ok = (
                _dignity(lord_planet) == "Debilitated"
                or _house_of(lord_planet["sign"], lagna) in DUSTHANA
            )
            detail = f"bhava {_ordinal(n)} afflicted by malefic, lord {lord} weak"
        if touched and lord_ok:
            out.append(_tag(f"{labels[n - 1]} ({detail})", SOURCE_BHAVA))
    return out


def detect_mahabhagya(
    chart: dict, birth_period: str, gender: str | None = None
) -> list:
    """Male/day with odd signs, or female/night with even signs (VI.14)."""
    period = str(birth_period).strip().lower()
    if period not in ("day", "night"):
        raise ValueError("birth_period must be 'day' or 'night'")
    sex = gender or chart.get("gender") or "male"
    sex = str(sex).strip().lower()
    if sex not in ("male", "female"):
        raise ValueError("gender must be 'male' or 'female'")
    by = _by_name(chart)
    sun, moon = by.get("Sun"), by.get("Moon")
    lagna = _lagna_sign(chart)
    if not (sun and moon and lagna):
        return []
    odd = (
        _index(sun["sign"]) % 2 == 0
        and _index(moon["sign"]) % 2 == 0
        and _index(lagna) % 2 == 0
    )
    even = (
        _index(sun["sign"]) % 2 == 1
        and _index(moon["sign"]) % 2 == 1
        and _index(lagna) % 2 == 1
    )
    if (sex == "male" and period == "day" and odd) or (
        sex == "female" and period == "night" and even
    ):
        return [
            _tag(
                f"Mahabhagya Yoga ({sex} born at {period}, "
                f"{'odd' if odd else 'even'} signs for Sun, Moon and Lagna)",
                SOURCE_MAHABHAGYA,
            )
        ]
    return []


def detect_sakata(chart: dict) -> list:
    """Moon 12th/8th/6th from Jupiter; cancelled if Moon is kendra from Lagna."""
    by = _by_name(chart)
    jupiter, moon = by.get("Jupiter"), by.get("Moon")
    lagna = _lagna_sign(chart)
    if not (jupiter and moon and lagna):
        return []
    separation = _offset(moon["sign"], jupiter["sign"])
    if separation not in (6, 8, 12):
        return []
    if _house_of(moon["sign"], lagna) in KENDRA:
        return []
    return [
        _tag(
            f"Sakata Yoga (Moon in {_ordinal(separation)} from Jupiter)", SOURCE_SAKATA
        )
    ]


def detect_adhama_sama_varishtha(chart: dict) -> list:
    """Moon in kendra / panaphara / apoklima from the Sun (VI.14, VI.18)."""
    by = _by_name(chart)
    sun, moon = by.get("Sun"), by.get("Moon")
    if not (sun and moon):
        return []
    house = _offset(moon["sign"], sun["sign"])
    for houses, name in (
        (KENDRA, "Adhama"),
        (PANAPHARA, "Sama"),
        (APOKLIMA, "Varishtha"),
    ):
        if house in houses:
            return [
                _tag(f"{name} Yoga (Moon in {_ordinal(house)} from Sun)", SOURCE_ADHAMA)
            ]
    return []


def detect_all_yogas(
    chart: dict, birth_period: str | None = None, gender: str | None = None
) -> dict:
    """All detectors in one pass; Mahabhagya only when a period is supplied."""
    return {
        "vesi_vasi": detect_vesi_vasi(chart),
        "kartari": detect_kartari(chart),
        "susubha": detect_susubha(chart),
        "vasumat": detect_vasumat(chart),
        "amala": detect_amala(chart),
        "pushkala": detect_pushkala(chart),
        "subhamala": detect_subhamala(chart),
        "gauri": detect_gauri(chart),
        "trimurthi": detect_trimurthi(chart),
        "parivartana_classes": detect_parivartana_classes(chart),
        "adhiyoga": detect_adhiyoga(chart),
        "good_bhava_yogas": detect_bhava_yogas(chart, kind="good"),
        "bad_bhava_yogas": detect_bhava_yogas(chart, kind="bad"),
        "mahabhagya": (
            detect_mahabhagya(chart, birth_period, gender) if birth_period else []
        ),
        "sakata": detect_sakata(chart),
        "adhama_sama_varishtha": detect_adhama_sama_varishtha(chart),
    }


# ---------------------------------------------------------------------------
# Dosha cancellation resolver
# ---------------------------------------------------------------------------


def _sun_node_reasons(chart: dict, source: str) -> list:
    by = _by_name(chart)
    sun = by.get("Sun")
    if not sun:
        return []
    reasons = []
    for node_name in ("Rahu", "Ketu"):
        node = by.get(node_name)
        if not node:
            continue
        if node["sign"] == sun["sign"]:
            reasons.append(_tag(f"Sun with {node_name}", source))
        elif _aspects(node, sun["sign"]):
            reasons.append(_tag(f"{node_name} aspects Sun", source))
    return reasons


def _dosha_presence(chart: dict, key: str, sun_node_owner: str, window: float) -> list:
    by = _by_name(chart)
    sun, moon = by.get("Sun"), by.get("Moon")
    if key == "grahan":
        reasons = []
        for luminary in ("Sun", "Moon"):
            lum = by.get(luminary)
            if not lum:
                continue
            for node_name in ("Rahu", "Ketu"):
                node = by.get(node_name)
                if not node:
                    continue
                if node["sign"] == lum["sign"]:
                    reasons.append(_tag(f"{luminary} with {node_name}", SOURCE_GRAHAN))
                elif _aspects(node, lum["sign"]):
                    reasons.append(
                        _tag(f"{node_name} aspects {luminary}", SOURCE_GRAHAN)
                    )
        return reasons
    if key == "pitru":
        reasons = []
        if sun and moon:
            if _house_of(sun["sign"], moon["sign"]) == 8:
                reasons.append(_tag("Sun in 8th from Moon", SOURCE_PITRU))
            if _house_of(moon["sign"], sun["sign"]) == 6:
                reasons.append(_tag("Moon in 6th from Sun", SOURCE_PITRU))
        saturn = by.get("Saturn")
        if (
            sun
            and saturn
            and (sun["sign"] == saturn["sign"] or _aspects(saturn, sun["sign"]))
        ):
            reasons.append(_tag("Sun afflicted by Saturn", SOURCE_PITRU))
        ninth_lord = SIGN_RULERS.get(_house_sign(chart, 9))
        ninth = by.get(ninth_lord)
        lagna = _lagna_sign(chart)
        if ninth and lagna and _house_of(ninth["sign"], lagna) in DUSTHANA:
            reasons.append(_tag("9th lord in a dusthana", SOURCE_PITRU))
        if sun_node_owner != "grahan":
            reasons.extend(_sun_node_reasons(chart, SOURCE_PITRU))
        return reasons
    if key == "gandanta":
        if moon and _in_gandanta(moon, window):
            return [_tag("Moon at a water-to-fire junction", SOURCE_GANDANTA)]
        return []
    if key == "kemadruma":
        if not moon:
            return []
        near = (2, 12)
        occupied = [
            p
            for p in chart.get("planets", [])
            if p["name"] != "Sun" and _house_of(p["sign"], moon["sign"]) in near
        ]
        if not occupied:
            return [
                _tag(
                    "No planet other than Sun in 2nd or 12th from Moon",
                    SOURCE_KEMADRUMA,
                )
            ]
        return []
    return []


def _cancellation(rule: str, source: str) -> dict:
    return {"rule": _tag(rule, source), "source": source}


def _grahan_cancellations(chart: dict) -> list:
    by = _by_name(chart)
    jupiter = by.get("Jupiter")
    lagna = _lagna_sign(chart)
    out = []
    for luminary_name, node_names in (
        ("Sun", ("Rahu", "Ketu")),
        ("Moon", ("Rahu", "Ketu")),
    ):
        lum = by.get(luminary_name)
        if not lum:
            continue
        nodes = [by[n] for n in node_names if by.get(n)]
        involved = [
            n for n in nodes if n["sign"] == lum["sign"] or _aspects(n, lum["sign"])
        ]
        if not involved:
            continue
        if jupiter and _aspects(jupiter, lum["sign"]):
            out.append(
                _cancellation(
                    f"Jupiter's 5th/9th aspect on {luminary_name}", SOURCE_GRAHAN
                )
            )
        if _dignity(lum) in ("Exalted", "Own Sign"):
            out.append(
                _cancellation(
                    f"{luminary_name} in own or exaltation sign", SOURCE_GRAHAN
                )
            )
        if lagna and _house_of(lum["sign"], lagna) in TRIKONA:
            out.append(
                _cancellation(f"{luminary_name} placed in a trikona", SOURCE_GRAHAN)
            )
        if lagna and _dispositor_is_strong(chart, lum, lagna):
            out.append(
                _cancellation(f"strong dispositor of {luminary_name}", SOURCE_GRAHAN)
            )
        for node in involved:
            if node["sign"] != lum["sign"]:
                continue  # wide orb is a conjunction modifier, not an aspect one
            separation = abs(_longitude(lum) - _longitude(node)) % 360
            separation = min(separation, 360 - separation)
            if separation > WIDE_GRAHAN_ORB_DEGREES:
                out.append(
                    _cancellation(
                        f"wide orb ({abs(_longitude(lum) - _longitude(node)):.1f} deg) "
                        f"between {luminary_name} and {node['name']}",
                        SOURCE_GRAHAN,
                    )
                )
    return out


def _pitru_cancellations(chart: dict) -> list:
    by = _by_name(chart)
    sun, jupiter = by.get("Sun"), by.get("Jupiter")
    lagna = _lagna_sign(chart)
    ninth_sign = _house_sign(chart, 9)
    ninth_lord = SIGN_RULERS.get(ninth_sign)
    ninth = by.get(ninth_lord)
    out = []
    targets = [p["sign"] for p in (sun, ninth) if p]
    if ninth_sign:
        targets.append(ninth_sign)
    if jupiter and any(_aspects(jupiter, sign) for sign in targets):
        out.append(
            _cancellation("Jupiter aspects Sun, 9th house or 9th lord", SOURCE_PITRU)
        )
    if sun and _dignity(sun) in ("Exalted", "Own Sign"):
        out.append(_cancellation("Sun in own sign or exaltation", SOURCE_PITRU))
    if ninth_lord and lagna and _lord_is_strong(chart, ninth_lord, lagna):
        out.append(_cancellation("strong 9th lord", SOURCE_PITRU))
    if ninth_sign and _occupies_sign(chart, ninth_sign, NATURAL_BENEFICS):
        out.append(_cancellation("benefics in the 9th house", SOURCE_PITRU))
    return out


def _gandanta_cancellations(chart: dict, window: float) -> list:
    by = _by_name(chart)
    jupiter, moon = by.get("Jupiter"), by.get("Moon")
    lagna = _lagna_sign(chart)
    lagna_lord = SIGN_RULERS.get(lagna) if lagna else None
    out = []
    if (
        jupiter
        and moon
        and not _in_gandanta(jupiter, window)
        and _aspects(jupiter, moon["sign"])
    ):
        out.append(
            _cancellation(
                "Jupiter aspects Moon without itself being in Gandanta", SOURCE_GANDANTA
            )
        )
    if jupiter and lagna and _house_of(jupiter["sign"], lagna) in KENDRA:
        out.append(_cancellation("Jupiter in a kendra from Lagna", SOURCE_GANDANTA))
    if lagna_lord and lagna and _lord_is_strong(chart, lagna_lord, lagna):
        out.append(_cancellation("strong Lagna lord", SOURCE_GANDANTA))
    if moon and _dignity(moon) in ("Exalted", "Own Sign"):
        out.append(_cancellation("dignified Moon", SOURCE_GANDANTA))
    return out


def _kemadruma_cancellations(chart: dict) -> list:
    by = _by_name(chart)
    moon = by.get("Moon")
    lagna = _lagna_sign(chart)
    out = []
    movers = [p for p in chart.get("planets", []) if p["name"] not in ("Sun", "Moon")]
    if lagna and any(_house_of(p["sign"], lagna) in KENDRA for p in movers):
        out.append(_cancellation("a planet in a kendra from Lagna", SOURCE_KEMADRUMA))
    if moon and any(_house_of(p["sign"], moon["sign"]) in KENDRA for p in movers):
        out.append(_cancellation("a planet in a kendra from Moon", SOURCE_KEMADRUMA))
    if lagna and moon and _house_of(moon["sign"], lagna) in KENDRA:
        out.append(_cancellation("Moon in a kendra from Lagna", SOURCE_KEMADRUMA))
    if moon and _aspectors(chart, moon["sign"], MAJOR_PLANETS):
        out.append(
            _cancellation(
                "a major planet aspects Moon (Satyacharya dissents)",
                "Jataka Parijata VII.83",
            )
        )
    if moon and moon["sign"] in ("Cancer", "Taurus"):
        out.append(
            _cancellation("Moon in its own or exaltation sign", SOURCE_KEMADRUMA)
        )
    sun = by.get("Sun")
    if moon and sun and _offset(moon["sign"], sun["sign"]) <= 180:
        out.append(_cancellation("waxing Moon", "Jataka Parijata VII.80-81"))
    if moon and lagna and _dispositor_is_strong(chart, moon, lagna):
        out.append(_cancellation("strong dispositor of Moon", SOURCE_KEMADRUMA))
    return out


def resolve_dosha_cancellations(
    chart: dict,
    dosha: str,
    present: bool | None = None,
    reasons: list | None = None,
    *,
    sun_node_owner: str = "grahan",
    gandanta_window_degrees: float = GANDANTA_WINDOW_DEGREES,
) -> dict:
    """Resolve one dosha into cancellations / cancelled / effective.

    ``present`` and ``reasons`` may come from an existing engine. When they
    are omitted, presence is derived here from the chart. Sun-node geometry
    belongs to Grahan by default: a Pitru reading never counts the same
    Sun-with-node pair a second time, it only records the overlap. Pass
    ``sun_node_owner='pitru'`` to attribute that geometry the other way.
    """
    key = str(dosha).strip().lower().replace("_dosha", "").replace(" ", "_")
    aliases = {
        "grahan": "grahan",
        "pitru": "pitru",
        "pitra": "pitru",
        "gandanta": "gandanta",
        "kemadruma": "kemadruma",
    }
    if key not in aliases:
        raise ValueError(f"unsupported dosha: {dosha}")
    key = aliases[key]
    source = DOSHA_SOURCES[key]

    derived = _dosha_presence(chart, key, sun_node_owner, gandanta_window_degrees)
    if reasons is None:
        working = derived
    else:
        working = [_tag(str(reason), source) for reason in reasons]

    overlap = None
    has_sun_node = bool(_sun_node_reasons(chart, SOURCE_GRAHAN))
    if key == "pitru" and sun_node_owner == "grahan":
        kept = [
            reason
            for reason in working
            if not any(
                marker in reason for marker in ("Sun with Rahu", "Sun with Ketu")
            )
        ]
        working = kept
        if has_sun_node:
            overlap = _tag(
                "Sun-node geometry counted once under Grahan",
                f"{SOURCE_GRAHAN}; {SOURCE_PITRU}",
            )
    elif key == "grahan" and sun_node_owner == "pitru":
        if has_sun_node:
            overlap = _tag("Sun-node geometry attributed to Pitru", SOURCE_PITRU)
        working = [
            reason
            for reason in working
            if not any(
                marker in reason for marker in ("Sun with Rahu", "Sun with Ketu")
            )
        ]

    is_present = bool(derived) if present is None else bool(present)
    if key == "grahan":
        cancellations = _grahan_cancellations(chart)
    elif key == "pitru":
        cancellations = _pitru_cancellations(chart)
    elif key == "gandanta":
        cancellations = _gandanta_cancellations(chart, gandanta_window_degrees)
    else:
        cancellations = _kemadruma_cancellations(chart)

    return {
        "dosha": key,
        "source": source,
        "present": is_present,
        "reasons": working,
        "cancellations": cancellations,
        "cancelled": bool(cancellations),
        "effective": is_present and not bool(cancellations),
        "overlap": overlap,
    }


def resolve_all_doshas(
    chart: dict,
    doshas: tuple[str, ...] | None = None,
    *,
    sun_node_owner: str = "grahan",
) -> dict:
    """Resolve all four doshas with one shared Sun-node attribution."""
    names = doshas or ("grahan", "pitru", "gandanta", "kemadruma")
    return {
        name: resolve_dosha_cancellations(chart, name, sun_node_owner=sun_node_owner)
        for name in names
    }
