"""Divisional and panchanga defect patterns, with provenance on every line.

Pure, stdlib-only functions over a chart dict::

    {"planets": [{"name": ..., "sign": ..., "sidereal_longitude": ...}, ...],
     "ascendant": <sidereal degrees>, "ascendant_sign": ..., "houses": [...],
     "vargas": {"Moon": {"D9 (Navamsha)": {"sign": ...}, ...}, ...}}

and an optional panchanga dict::

    {"tithi_number": 15, "tithi_ghati_remaining": 1.0,
     "tithi_ghati_elapsed": 0.0, "nakshatra_index": 17,
     "nakshatra_ghati_remaining": 4.0, "nakshatra_ghati_elapsed": 0.0,
     "karana": "Vishti", "paksha": "Krishna", "adhika_masa": False}

Sources consulted (all in /tmp/opencode/jyotish and /tmp/opencode):
    C.S. Patel, "Navamsa in Astrology", ch.3 p.23-25 (Vargottama degree bands,
        Uchcha/Neecha Vargottama, Subha/Pape Vargottama Lagna), ch.4 p.30-36
        (Pushkara Navamsa tables, Pushkaramsa degrees, Deva Keralam verses).
    Brihat Parashara Hora Shastra, Santhanam translation, ch.85 v.1-4,
        ch.86 v.1-9 (Amavasya / inauspicious births), ch.92 v.1-5
        (Tithi, Nakshatra and Lagna Gandanta, Abhukta Mula).
    Jataka Parijata Vol I (Sastri), IX.45 (Gandanta, Abhukta Mula),
        IX.64-67 (Ganda period labels).
    Saravali (Kalyana Varma) ch.1 v.20-21 (Gandanta rasis).
    Uttara Kalamrita (Sastri), "Miscellaneous Problems in Prediction"
        (gandanta nakshatras, Abhukta Mula ghatikas).
    B.V. Raman, "Hindu Predictive Astrology / Manual" (Adhika Masa definition).
    Phaladeepika (Sastri) XII (Amavasya/Pournima propitiation).

Ghati -> degree conversion uses mean motion and is labelled lower confidence:
    Moon 13.176 deg/day, Sun 0.9856 deg/day, ascendant 360 deg / 60 ghati.
The Phaladeepika XII female-birth nakshatra table (Jyeshtha, Aslesha,
Visakha, Chitra, Ardra, Satabhisha, Mula, Krittika, Pushya) is deliberately
NOT emitted: its verses state deterministic widow/death outcomes and this
module reports patterns only.
"""

from __future__ import annotations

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

NAKSHATRAS = (
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
)

# C.S. Patel, Navamsa in Astrology ch.3 p.23-24: the rasis that give
# Subha Vargottama Lagna; the complement gives Papa Vargottama Lagna.
SUBHA_VARGOTTAMA_SIGNS = frozenset(
    {"Taurus", "Gemini", "Cancer", "Libra", "Sagittarius", "Pisces"}
)
MALEFIC_VARGOTTAMA_SIGNS = frozenset(
    {"Aries", "Leo", "Scorpio", "Capricorn", "Aquarius"}
)

SIGN_MODE = (
    "chara",
    "fixed",
    "dual",
    "chara",
    "fixed",
    "dual",
    "chara",
    "fixed",
    "dual",
    "chara",
    "fixed",
    "dual",
)

# Patel ch.3 p.23: chara 0-3:20, fixed 13:20-16:40, dual 26:40-30:00.
VARGOTTAMA_BANDS = {
    "chara": (0.0, 10.0 / 3.0),
    "fixed": (40.0 / 3.0, 50.0 / 3.0),
    "dual": (80.0 / 3.0, 30.0),
}

# Patel ch.4 p.31-32, Vidyamadhviyam I p.30-31: 2 Pushkara Navamsas per rasi.
# Grouping is by ELEMENT trine, not by sign mode: Cancer is chara, yet its
# Pushkara Navamsas are the 1st and 3rd, as Patel's degree bands show.
PUSHKARA_NAVAMSA_NUMBERS = {
    "fire": frozenset({7, 9}),  # Mesha, Simha, Dhanus
    "earth": frozenset({3, 5}),  # Vrishabha, Kanya, Makara
    "air": frozenset({6, 8}),  # Mithuna, Thula, Kumbha
    "water": frozenset({1, 3}),  # Kataka, Vrischika, Meena
}
ELEMENT = (
    "fire",
    "earth",
    "air",
    "water",
    "fire",
    "earth",
    "air",
    "water",
    "fire",
    "earth",
    "air",
    "water",
)

# Patel ch.4 p.30 (Muhurta Darpana): 21, 14, 24, 7 degrees repeating by sign.
PUSHKARA_DEGREES = (21.0, 14.0, 24.0, 7.0) * 3

EXALTATION = {
    "Sun": "Aries",
    "Moon": "Taurus",
    "Mercury": "Virgo",
    "Venus": "Pisces",
    "Mars": "Capricorn",
    "Jupiter": "Cancer",
    "Saturn": "Libra",
}
DEBILITATION = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mercury": "Pisces",
    "Venus": "Virgo",
    "Mars": "Cancer",
    "Jupiter": "Capricorn",
    "Saturn": "Aries",
}
OWN_SIGNS = {
    "Sun": ("Leo",),
    "Moon": ("Cancer",),
    "Mercury": ("Gemini", "Virgo"),
    "Venus": ("Taurus", "Libra"),
    "Mars": ("Aries", "Scorpio"),
    "Jupiter": ("Sagittarius", "Pisces"),
    "Saturn": ("Capricorn", "Aquarius"),
}
ENEMY_SIGNS = {
    "Sun": frozenset({"Taurus", "Libra", "Capricorn", "Aquarius"}),
    "Moon": frozenset(),
    "Mercury": frozenset({"Cancer"}),
    "Venus": frozenset({"Cancer", "Leo"}),
    "Mars": frozenset({"Gemini", "Virgo"}),
    "Jupiter": frozenset({"Gemini", "Virgo", "Taurus", "Libra"}),
    "Saturn": frozenset({"Aries", "Scorpio", "Cancer", "Leo"}),
}
COMBUSTION_ORB = {
    "Moon": 12.0,
    "Mercury": 14.0,
    "Venus": 10.0,
    "Mars": 14.0,
    "Jupiter": 11.0,
    "Saturn": 15.0,
}
MALEFICS = frozenset({"Sun", "Mars", "Saturn", "Rahu", "Ketu"})
CLASSICAL = frozenset({"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"})
ASPECTS = {
    "Mars": (4, 7, 8),
    "Jupiter": (5, 7, 9),
    "Saturn": (3, 7, 10),
}

# BPHS ch.92 v.2-5, ghati units (1 ghati = 24 minutes).
GHATI_MINUTES = 24.0
TITHI_GHATI = 2.0
NAKSHATRA_GHATI = 2.0
LAGNA_GHATI = 0.5
ABHUKTA_JYESHTHA_GHATI = 6.0
ABHUKTA_MULA_GHATI = 8.0
POURNA_TITHIS = frozenset({5, 10, 15})  # BPHS: 5, 10, 15
NANDA_TITHIS = frozenset({1, 6, 11})  # BPHS: 1, 6, 11

# Zero-based nakshatra indices at rashi junctions (BPHS ch.92 v.3).
CLOSING_NAKSHATRAS = {27: "Revati", 8: "Ashlesha", 17: "Jyeshtha"}
OPENING_NAKSHATRAS = {0: "Ashwini", 9: "Magha", 18: "Mula"}
# Water -> fire rashi junctions.
CLOSING_RASHIS = {11: "Pisces", 3: "Cancer", 7: "Scorpio"}
OPENING_RASHIS = {0: "Aries", 4: "Leo", 8: "Sagittarius"}

MOON_DEG_PER_GHATI = 13.176 / 60.0
MOON_SUN_DEG_PER_GHATI = (13.176 - 0.9856) / 60.0
LAGNA_DEG_PER_GHATI = 360.0 / 60.0
NAKSHATRA_DEG = 360.0 / 27.0
NAVAMSA_DEG = 30.0 / 9.0

CAVEAT = "pattern only; not a prediction"
UNVERIFIED = "no classical verse verified in consulted sources"

RULE_PROVENANCE = {
    "vargottama": ("C.S. Patel, Navamsa in Astrology ch.3 p.23-25", "high"),
    "vargottama_combust": ("generic Vargottama weakness; " + UNVERIFIED, "low"),
    "pushkara": ("C.S. Patel ch.4 p.30-36; Vidyamadhviyam I p.30-31", "medium"),
    "pushkara_dusthana": ("Deva Keralam 2 p.85 v.77 via Patel ch.4 p.34", "medium"),
    "d9_affliction": (
        "Deva Keralam 2 p.63 v.3299 via Patel ch.3; " + UNVERIFIED,
        "low",
    ),
    "d10_affliction": ("BPHS ch.1 v.1074 (D10 for career); " + UNVERIFIED, "low"),
    "lagna_gandanta": ("BPHS ch.92 v.4 (half ghati at rashi junction)", "medium"),
    "moon_gandanta": ("modern extension of BPHS ch.92 v.4 to the Moon", "low"),
    "tithi_gandanta": ("BPHS ch.92 v.2 (last 2 ghati Poorna / first 2 Nanda)", "high"),
    "nakshatra_gandanta": ("BPHS ch.92 v.3 (2 ghati on each side)", "high"),
    "abhukta_mula": ("BPHS ch.92 v.5 (last 6 / first 8 ghati)", "high"),
    "amavasya": ("BPHS ch.85 v.1-4, ch.86 v.1-9", "medium"),
    "purnima": ("Phaladeepika XII (Amavasya/Pournima propitiation)", "low"),
    "adhika_masa": ("B.V. Raman Manual (definition only); " + UNVERIFIED, "low"),
    "ganda_mula": ("Jataka Parijata IX.45", "medium"),
    "relative_nakshatra": ("BPHS ch.85 v.1-4; mapping " + UNVERIFIED, "low"),
}

EXCLUDED_TABLES = {
    "Phaladeepika XII female-birth nakshatras": (
        "verses assert deterministic widow/death outcomes; pattern-only policy "
        "forbids emitting them"
    ),
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _tag(label: str, rule: str, detail: str = "") -> str:
    source, confidence = RULE_PROVENANCE[rule]
    parts = [label, detail, f"source: {source}", f"confidence: {confidence}", CAVEAT]
    return " (" + "; ".join(p for p in parts if p) + ")"


def _index(sign: str) -> int:
    return SIGNS.index(sign)


def _longitude(obj: dict) -> float:
    value = obj.get("sidereal_longitude")
    if value is None:
        value = (
            _index(obj["sign"]) * 30.0
            + float(obj.get("degree") or 0)
            + float(obj.get("minute") or 0) / 60.0
        )
    return float(value) % 360.0


def _deg_in_sign(lon: float) -> float:
    return float(lon) % 30.0


def _navamsha_index(lon: float) -> int:
    """0-based navamsa part inside a sign; matches astronomy._navamsha seeds."""
    return min(8, int(_deg_in_sign(lon) / NAVAMSA_DEG))


def _navamsha_sign(lon: float) -> str:
    seeds = (0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3)
    sign = int(lon / 30) % 12
    return SIGNS[(seeds[sign] + _navamsha_index(lon)) % 12]


def _dashamsha_sign(lon: float) -> str:
    sign = int(lon / 30) % 12
    part = min(9, int(_deg_in_sign(lon) / 3.0))
    offset = 8 if (sign + 1) % 2 == 0 else 0  # even rasi starts from the 9th
    return SIGNS[(sign + offset + part) % 12]


def _varga_sign(chart: dict, name: str, key: str, fallback) -> str:
    vargas = chart.get("vargas") or {}
    entry = vargas.get(name) or {}
    for candidate in (key, key.split(" ")[0]):
        data = entry.get(candidate)
        if isinstance(data, dict) and data.get("sign") in SIGNS:
            return data["sign"]
    return fallback


def _lagna(chart: dict) -> str:
    houses = chart.get("houses") or []
    return chart.get("ascendant_sign") or (houses[0]["sign"] if houses else "Aries")


def _house(sign: str, lagna: str) -> int:
    return ((_index(sign) - _index(lagna)) % 12) + 1


def _sep(a: float, b: float) -> float:
    diff = abs(a - b) % 360.0
    return min(diff, 360.0 - diff)


def _aspects(sign: str, target: str, planet: str) -> bool:
    diff = ((_index(target) - _index(sign)) % 12) + 1
    return diff in ASPECTS.get(planet, (7,))


def _moon_index(chart: dict, panchanga: dict | None) -> int:
    panchanga = panchanga or {}
    raw = panchanga.get("nakshatra_index", panchanga.get("nakshatra"))
    if isinstance(raw, int):
        return raw % 27
    if isinstance(raw, str):
        for i, name in enumerate(NAKSHATRAS):
            if raw.lower().startswith(name.lower()):
                return i
    moon = next((p for p in chart.get("planets") or [] if p["name"] == "Moon"), None)
    return int(_longitude(moon) / NAKSHATRA_DEG) % 27 if moon else 0


def _tithi_number(chart: dict, panchanga: dict | None) -> int | None:
    panchanga = panchanga or {}
    raw = panchanga.get("tithi_number")
    if raw is not None:
        return int(raw) % 30 or 30
    name = str(panchanga.get("tithi") or "")
    lower = name.lower()
    if "amavas" in lower:
        return 30
    if "purnima" in lower or "pournami" in lower or "full" in lower:
        return 15
    sun = next((p for p in chart.get("planets") or [] if p["name"] == "Sun"), None)
    moon = next((p for p in chart.get("planets") or [] if p["name"] == "Moon"), None)
    if not sun or not moon:
        return None
    elongation = (_longitude(moon) - _longitude(sun)) % 360.0
    return int(elongation / 12.0) + 1


def _tithi_phase(chart: dict, panchanga: dict | None) -> float | None:
    """Degrees elapsed inside the current tithi, or None when unavailable."""
    panchanga = panchanga or {}
    elapsed = panchanga.get("tithi_ghati_elapsed")
    if elapsed is not None:
        return float(elapsed) * MOON_SUN_DEG_PER_GHATI
    sun = next((p for p in chart.get("planets") or [] if p["name"] == "Sun"), None)
    moon = next((p for p in chart.get("planets") or [] if p["name"] == "Moon"), None)
    if not sun or not moon:
        return None
    return ((_longitude(moon) - _longitude(sun)) % 360.0) % 12.0


def _nakshatra_phase(chart: dict, panchanga: dict | None) -> float | None:
    panchanga = panchanga or {}
    elapsed = panchanga.get("nakshatra_ghati_elapsed")
    if elapsed is not None:
        return float(elapsed) * MOON_DEG_PER_GHATI
    moon = next((p for p in chart.get("planets") or [] if p["name"] == "Moon"), None)
    return (_longitude(moon) % NAKSHATRA_DEG) if moon else None


# ---------------------------------------------------------------------------
# Vargottama (C.S. Patel ch.3)
# ---------------------------------------------------------------------------


def vargottama_failures(chart: dict) -> list[str]:
    """Neecha/enemy/combust Vargottama and a non-Vargottama rising navamsa.

    Ordinary, own-sign and exalted Vargottama are auspicious, so they are not
    defect lines. The degree bands are Patel's exact 3:20 arcs.
    """
    out: list[str] = []
    by = {p["name"]: p for p in chart.get("planets") or []}
    sun = by.get("Sun")
    lagna = _lagna(chart)

    for planet in chart.get("planets") or []:
        name = planet["name"]
        sign = planet["sign"]
        lon = _longitude(planet)
        d9 = _varga_sign(chart, name, "D9 (Navamsha)", _navamsha_sign(lon))
        if d9 != sign:
            continue
        mode = SIGN_MODE[_index(sign)]
        lo, hi = VARGOTTAMA_BANDS[mode]
        if not (lo <= _deg_in_sign(lon) < hi):
            out.append(
                _tag(
                    f"Vargottama band mismatch for {name} in {sign}",
                    "vargottama",
                    f"navamsa {d9} at {_deg_in_sign(lon):.2f} deg; "
                    f"expected {lo:.2f}-{hi:.2f}",
                )
            )
            continue
        if DEBILITATION.get(name) == sign:
            out.append(
                _tag(
                    f"Neecha Vargottama: {name} in {sign}",
                    "vargottama",
                    "debilitated in rasi and navamsa",
                )
            )
        elif sign in ENEMY_SIGNS.get(name, ()):
            out.append(
                _tag(
                    f"Weak Vargottama: {name} in enemy sign {sign}",
                    "vargottama",
                    "same sign in D1 and D9 but inimical",
                )
            )
        elif (
            name in COMBUSTION_ORB
            and sun is not None
            and _sep(lon, _longitude(sun)) <= COMBUSTION_ORB[name]
        ):
            out.append(
                _tag(
                    f"Combust Vargottama: {name} in {sign}",
                    "vargottama_combust",
                    f"Sun separation {_sep(lon, _longitude(sun)):.1f} deg",
                )
            )

    asc_lon = float(chart.get("ascendant") or 0.0)
    asc_d9 = _varga_sign(
        chart,
        "Ascendant",
        "D9 (Navamsha)",
        _navamsha_sign(asc_lon) if asc_lon else lagna,
    )
    if asc_d9 != lagna:
        out.append(
            _tag(
                f"Non-Vargottama rising Navamsa ({lagna} rasi, {asc_d9} navamsa)",
                "vargottama",
                "Subha/Papa Vargottama Lagna distinction applies only when "
                "the rising navamsa is Vargottama",
            )
        )
    elif lagna in MALEFIC_VARGOTTAMA_SIGNS:
        out.append(
            _tag(
                f"Papa Vargottama Lagna ({lagna})",
                "vargottama",
                "rising navamsa Vargottama in a malefic sign",
            )
        )
    return out


# ---------------------------------------------------------------------------
# Pushkara Navamsa (C.S. Patel ch.4)
# ---------------------------------------------------------------------------


def _pushkara_numbers(sign: str) -> frozenset[int]:
    return PUSHKARA_NAVAMSA_NUMBERS[ELEMENT[_index(sign)]]


def pushkara_navamsa_defects(chart: dict) -> list[str]:
    """Pushkara Navamsa in a dusthana, plus exact Pushkaramsa degree points."""
    out: list[str] = []
    lagna = _lagna(chart)
    for planet in chart.get("planets") or []:
        name = planet["name"]
        if name not in CLASSICAL:
            continue
        lon = _longitude(planet)
        sign = planet["sign"]
        deg = _deg_in_sign(lon)
        d9 = _varga_sign(chart, name, "D9 (Navamsha)", _navamsha_sign(lon))
        number = _navamsha_index(lon) + 1
        if d9 in SIGNS and number in _pushkara_numbers(sign):
            h = _house(d9, lagna)
            if h in (6, 8, 12):
                detail = (
                    f"{name} Pushkara navamsa {d9} falls in house {h} of the "
                    "rasi chart (Shashtamsa/Ashtamsa/Vyayamsa); mixed result"
                )
                out.append(
                    _tag(
                        "Pushkara-in-dusthana pattern",
                        "pushkara_dusthana" if name == "Jupiter" else "pushkara",
                        detail,
                    )
                )
        point = PUSHKARA_DEGREES[_index(sign)]
        if abs(deg - point) <= 0.1:
            out.append(
                _tag(
                    f"Pushkaramsa degree: {name} at {point:g} deg {sign}",
                    "pushkara",
                    "single auspicious degree (Muhurta use)",
                )
            )
    return out


# ---------------------------------------------------------------------------
# D9 / D10 afflictions
# ---------------------------------------------------------------------------


def divisional_afflictions(chart: dict) -> list[str]:
    """Generic divisional-affliction flags, all low confidence where unsourced."""
    out: list[str] = []
    planets = chart.get("planets") or []
    by = {p["name"]: p for p in planets}
    lagna = _lagna(chart)
    asc_lon = float(chart.get("ascendant") or 0.0)

    d9_lagna = _varga_sign(
        chart,
        "Ascendant",
        "D9 (Navamsha)",
        _navamsha_sign(asc_lon) if asc_lon else lagna,
    )
    d9_of = {}
    for planet in planets:
        lon = _longitude(planet)
        d9_of[planet["name"]] = _varga_sign(
            chart, planet["name"], "D9 (Navamsha)", _navamsha_sign(lon)
        )

    malefic_d9 = [
        name for name, sign in d9_of.items() if name in MALEFICS and sign == d9_lagna
    ]
    if malefic_d9:
        out.append(
            _tag(
                f"D9 Lagna afflicted by {', '.join(malefic_d9)}",
                "d9_affliction",
                "structural check only",
            )
        )

    for name, sign in d9_of.items():
        if name not in CLASSICAL:
            continue
        if sign == DEBILITATION.get(name) or sign in ENEMY_SIGNS.get(name, ()):
            out.append(
                _tag(
                    f"D9 affliction: {name} in {sign}",
                    "d9_affliction",
                    "debilitation or enemy sign in navamsa",
                )
            )

    jupiter = by.get("Jupiter")
    if (
        jupiter
        and _house(jupiter["sign"], lagna) == 1
        and d9_of.get("Jupiter") in MALEFIC_VARGOTTAMA_SIGNS
    ):
        aspects = [
            name
            for name in MALEFICS
            if name in d9_of and _aspects(d9_of[name], d9_of["Jupiter"], name)
        ]
        if aspects:
            out.append(
                _tag(
                    "D9 Jupiter-in-lagna with malefic navamsa and malefic aspect",
                    "d9_affliction",
                    f"aspecting in D9: {', '.join(aspects)}; strength reading "
                    "not asserted",
                )
            )

    d10_lagna = _varga_sign(
        chart,
        "Ascendant",
        "D10 (Dasamsa)",
        _dashamsha_sign(asc_lon) if asc_lon else lagna,
    )
    d10_of = {}
    for planet in planets:
        lon = _longitude(planet)
        d10_of[planet["name"]] = _varga_sign(
            chart, planet["name"], "D10 (Dasamsa)", _dashamsha_sign(lon)
        )
    malefic_d10 = [
        name
        for name, sign in d10_of.items()
        if name in MALEFICS and _house(sign, d10_lagna) in (1, 6, 8, 12)
    ]
    if malefic_d10:
        out.append(
            _tag(
                f"D10 afflicted: malefic(s) at {', '.join(malefic_d10)} in "
                f"lagna/6/8/12 from D10 Lagna",
                "d10_affliction",
                "generic structural check",
            )
        )
    tenth_lord = next(
        (
            lord
            for s, lord in {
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
            }.items()
            if _house(s, lagna) == 10
        ),
        None,
    )
    if tenth_lord and tenth_lord in d10_of:
        sign = d10_of[tenth_lord]
        if sign == DEBILITATION.get(tenth_lord) or sign in ENEMY_SIGNS.get(
            tenth_lord, ()
        ):
            out.append(
                _tag(
                    f"D10 affliction: 10th lord {tenth_lord} in {sign}",
                    "d10_affliction",
                    "career varga weakness",
                )
            )
    return out


# ---------------------------------------------------------------------------
# Gandanta variants (BPHS ch.92)
# ---------------------------------------------------------------------------


def gandanta_defects(chart: dict, panchanga: dict | None = None) -> list[str]:
    """Lagna, Moon-rashi, Tithi, Nakshatra Gandanta and Abhukta Mula."""
    out: list[str] = []
    panchanga = panchanga or {}

    asc_lon = float(chart.get("ascendant") or 0.0)
    if asc_lon:
        idx, deg = int(asc_lon / 30) % 12, _deg_in_sign(asc_lon)
        if idx in CLOSING_RASHIS and deg >= 30.0 - LAGNA_GHATI * LAGNA_DEG_PER_GHATI:
            out.append(
                _tag(
                    f"Lagna Gandanta: ascendant at end of {CLOSING_RASHIS[idx]}",
                    "lagna_gandanta",
                    f"last {LAGNA_GHATI} ghati = "
                    f"{LAGNA_GHATI * LAGNA_DEG_PER_GHATI:g} deg",
                )
            )
        if idx in OPENING_RASHIS and deg <= LAGNA_GHATI * LAGNA_DEG_PER_GHATI:
            out.append(
                _tag(
                    f"Lagna Gandanta: ascendant at start of {OPENING_RASHIS[idx]}",
                    "lagna_gandanta",
                    f"first {LAGNA_GHATI} ghati = "
                    f"{LAGNA_GHATI * LAGNA_DEG_PER_GHATI:g} deg",
                )
            )

    moon = next((p for p in chart.get("planets") or [] if p["name"] == "Moon"), None)
    moon_lon = _longitude(moon) if moon else None
    if moon_lon is not None:
        idx, deg = int(moon_lon / 30) % 12, _deg_in_sign(moon_lon)
        if idx in CLOSING_RASHIS and deg >= 30.0 - LAGNA_GHATI * LAGNA_DEG_PER_GHATI:
            out.append(
                _tag(
                    f"Moon rashi-junction Gandanta: end of {CLOSING_RASHIS[idx]}",
                    "moon_gandanta",
                    "3 deg band borrowed from Lagna Gandanta",
                )
            )
        if idx in OPENING_RASHIS and deg <= LAGNA_GHATI * LAGNA_DEG_PER_GHATI:
            out.append(
                _tag(
                    f"Moon rashi-junction Gandanta: start of {OPENING_RASHIS[idx]}",
                    "moon_gandanta",
                    "3 deg band borrowed from Lagna Gandanta",
                )
            )

    number = _tithi_number(chart, panchanga)
    phase = _tithi_phase(chart, panchanga)
    if number in POURNA_TITHIS and phase is not None:
        remaining = panchanga.get("tithi_ghati_remaining")
        if remaining is not None:
            hit = float(remaining) <= TITHI_GHATI
            detail = f"{float(remaining):.2f} ghati remaining"
        else:
            limit = TITHI_GHATI * MOON_SUN_DEG_PER_GHATI
            hit = (12.0 - phase) <= limit
            detail = f"mean-degree fallback ({limit:.3f} deg per 2 ghati)"
        if hit:
            out.append(
                _tag(
                    f"Tithi Gandanta: end of Poorna tithi {number}",
                    "tithi_gandanta",
                    detail,
                )
            )
    if number in NANDA_TITHIS and phase is not None:
        elapsed = panchanga.get("tithi_ghati_elapsed")
        if elapsed is not None:
            hit = float(elapsed) <= TITHI_GHATI
            detail = f"{float(elapsed):.2f} ghati elapsed"
        else:
            limit = TITHI_GHATI * MOON_SUN_DEG_PER_GHATI
            hit = phase <= limit
            detail = f"mean-degree fallback ({limit:.3f} deg per 2 ghati)"
        if hit:
            out.append(
                _tag(
                    f"Tithi Gandanta: start of Nanda tithi {number}",
                    "tithi_gandanta",
                    detail,
                )
            )

    nak_index = _moon_index(chart, panchanga)
    nak_phase = _nakshatra_phase(chart, panchanga)
    limit_nak = NAKSHATRA_GHATI * MOON_DEG_PER_GHATI
    if nak_phase is not None:
        if nak_index in CLOSING_NAKSHATRAS:
            remaining = panchanga.get("nakshatra_ghati_remaining")
            if remaining is not None:
                hit = float(remaining) <= NAKSHATRA_GHATI
                detail = f"{float(remaining):.2f} ghati remaining"
            else:
                hit = (NAKSHATRA_DEG - nak_phase) <= limit_nak
                detail = f"mean-degree fallback ({limit_nak:.3f} deg)"
            if hit:
                out.append(
                    _tag(
                        f"Nakshatra Gandanta: end of {CLOSING_NAKSHATRAS[nak_index]}",
                        "nakshatra_gandanta",
                        detail,
                    )
                )
        if nak_index in OPENING_NAKSHATRAS:
            elapsed = panchanga.get("nakshatra_ghati_elapsed")
            if elapsed is not None:
                hit = float(elapsed) <= NAKSHATRA_GHATI
                detail = f"{float(elapsed):.2f} ghati elapsed"
            else:
                hit = nak_phase <= limit_nak
                detail = f"mean-degree fallback ({limit_nak:.3f} deg)"
            if hit:
                out.append(
                    _tag(
                        f"Nakshatra Gandanta: start of {OPENING_NAKSHATRAS[nak_index]}",
                        "nakshatra_gandanta",
                        detail,
                    )
                )

    # BPHS ch.92 v.5: last 6 ghati of Jyeshtha + first 8 of Mula.
    if nak_phase is not None and nak_index == 17:
        remaining = panchanga.get("nakshatra_ghati_remaining")
        if remaining is not None:
            hit = float(remaining) <= ABHUKTA_JYESHTHA_GHATI
            detail = f"{float(remaining):.2f} ghati remaining"
        else:
            hit = (
                NAKSHATRA_DEG - nak_phase
            ) <= ABHUKTA_JYESHTHA_GHATI * MOON_DEG_PER_GHATI
            detail = "mean-degree fallback"
        if hit:
            out.append(
                _tag("Abhukta Mula: last 6 ghati of Jyeshtha", "abhukta_mula", detail)
            )
    if nak_phase is not None and nak_index == 18:
        elapsed = panchanga.get("nakshatra_ghati_elapsed")
        if elapsed is not None:
            hit = float(elapsed) <= ABHUKTA_MULA_GHATI
            detail = f"{float(elapsed):.2f} ghati elapsed"
        else:
            hit = nak_phase <= ABHUKTA_MULA_GHATI * MOON_DEG_PER_GHATI
            detail = "mean-degree fallback"
        if hit:
            out.append(
                _tag("Abhukta Mula: first 8 ghati of Mula", "abhukta_mula", detail)
            )
    return out


# ---------------------------------------------------------------------------
# Amavasya / Purnima / Adhika masa and classical nakshatra tables
# ---------------------------------------------------------------------------


def amavasya_purnima_birth(chart: dict, panchanga: dict | None = None) -> list[str]:
    """Tithi-based inauspicious-birth patterns from BPHS ch.85 and Phaladeepika."""
    panchanga = panchanga or {}
    out: list[str] = []
    number = _tithi_number(chart, panchanga)
    paksha = str(panchanga.get("paksha") or "").lower()
    if number == 30 or "amavas" in str(panchanga.get("tithi") or "").lower():
        out.append(
            _tag(
                "Amavasya birth pattern",
                "amavasya",
                "BPHS lists Amavasya among inauspicious births; shanti listed",
            )
        )
    elif number == 15 and paksha != "krishna":
        out.append(
            _tag(
                "Purnima birth pattern",
                "purnima",
                "Phaladeepika XII prescribes Manes propitiation on Amavasya/Pournami",
            )
        )
    if number == 14 and paksha == "krishna":
        out.append(
            _tag("Krishna Chaturdashi birth pattern", "amavasya", "BPHS ch.85 v.1-4")
        )
    karana = str(panchanga.get("karana") or "")
    if "vishti" in karana.lower() or "bhadra" in karana.lower():
        out.append(
            _tag("Bhadra (Vishti) karana birth pattern", "amavasya", "BPHS ch.85 v.1-4")
        )
    if panchanga.get("sankranti_today") or panchanga.get("sun_entry_today"):
        out.append(
            _tag("Sun-entry (Sankranti) birth pattern", "amavasya", "BPHS ch.85 v.1-4")
        )
    return out


def adhika_masa_birth(panchanga: dict | None = None) -> list[str]:
    """Adhika masa is a calendar condition; a 'defect' is not sourced."""
    panchanga = panchanga or {}
    masa = str(panchanga.get("masa") or "")
    if not panchanga.get("adhika_masa") and not masa.lower().startswith("adhika"):
        return []
    return [
        _tag(
            "Adhika masa birth flag",
            "adhika_masa",
            "Raman: lunation with a Sun entry is intercalary; no defect verse found",
        )
    ]


def nakshatra_defect_tables(chart: dict, panchanga: dict | None = None) -> list[str]:
    """Ganda Mula and explicitly unverified relative-nakshatra flags."""
    panchanga = panchanga or {}
    out: list[str] = []
    index = _moon_index(chart, panchanga)
    if NAKSHATRAS[index] in (
        "Ashwini",
        "Ashlesha",
        "Magha",
        "Jyeshtha",
        "Mula",
        "Revati",
    ):
        out.append(
            _tag(
                f"Ganda Mula nakshatra: Moon in {NAKSHATRAS[index]}",
                "ganda_mula",
                "classical nakshatra-defect table",
            )
        )
    label = panchanga.get("relative_nakshatra_defect")
    if label:
        out.append(
            _tag(
                f"Relative nakshatra defect: {label}",
                "relative_nakshatra",
                "BPHS ch.85 names brother/father/mother nakshatras; "
                "the counting rule is not verified here",
            )
        )
    return out


def detect_all_varga_defects(chart: dict, panchanga: dict | None = None) -> list[str]:
    """Every detector in a stable order; no chart file is modified."""
    out: list[str] = []
    for detector in (
        vargottama_failures,
        pushkara_navamsa_defects,
        divisional_afflictions,
        nakshatra_defect_tables,
    ):
        out.extend(detector(chart))
    out.extend(gandanta_defects(chart, panchanga))
    out.extend(amavasya_purnima_birth(chart, panchanga))
    out.extend(adhika_masa_birth(panchanga))
    return out
