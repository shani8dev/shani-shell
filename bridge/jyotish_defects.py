"""Defect (dosha / arishta) pattern detection from a whole-sign D1 chart.

Pure, stdlib-only functions returning provenance-tagged strings or dicts.
These are *patterns*, not predictions. Nothing here states that a person will
die, become blind, or be imprisoned; classical arishta verses are reported as
labels with a standing caveat. Lal Kitab rows are kept separate because that
system uses a different house model.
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

LORDS = {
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

DEBILITATION = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mercury": "Pisces",
    "Venus": "Virgo",
    "Mars": "Cancer",
    "Jupiter": "Capricorn",
    "Saturn": "Aries",
}

MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}
BENEFICS = {"Mercury", "Jupiter", "Venus"}

ENEMY_SIGNS = {
    "Sun": {"Taurus", "Libra", "Capricorn", "Aquarius"},
    "Moon": set(),
    "Mercury": {"Cancer"},
    "Venus": {"Cancer", "Leo"},
    "Mars": {"Gemini", "Virgo"},
    "Jupiter": {"Gemini", "Virgo", "Taurus", "Libra"},
    "Saturn": {"Aries", "Scorpio", "Cancer", "Leo"},
}

CAVEAT = "pattern only; not a prediction"


def _idx(sign: str) -> int:
    return SIGNS.index(sign)


def _ctx(chart: dict) -> dict:
    planets = chart.get("planets") or []
    houses = chart.get("houses") or []
    lagna = chart.get("ascendant_sign") or (houses[0]["sign"] if houses else "Aries")
    by_name = {p["name"]: p for p in planets}

    def house_of(p: dict) -> int:
        return ((_idx(p["sign"]) - _idx(lagna)) % 12) + 1

    def sign_of_house(n: int) -> str:
        return SIGNS[(_idx(lagna) + n - 1) % 12]

    def lord_of_house(n: int) -> str:
        return LORDS.get(sign_of_house(n), "")

    def occupant(n: int) -> list[str]:
        return [p["name"] for p in planets if house_of(p) == n]

    def aspecting(p: dict, target_sign: str) -> bool:
        offsets = {
            "Mars": (4, 7, 8),
            "Jupiter": (5, 7, 9),
            "Saturn": (3, 7, 10),
        }.get(p["name"], (7,))
        diff = ((_idx(target_sign) - _idx(p["sign"])) % 12) + 1
        return diff in offsets

    def debilitated(p: dict) -> bool:
        return DEBILITATION.get(p["name"]) == p["sign"]

    def sep(a: dict, b: dict) -> float:
        value = (
            abs(
                float(a.get("sidereal_longitude") or 0)
                - float(b.get("sidereal_longitude") or 0)
            )
            % 360
        )
        return min(value, 360 - value)

    return {
        "planets": planets,
        "houses": houses,
        "lagna": lagna,
        "by_name": by_name,
        "house_of": house_of,
        "sign_of_house": sign_of_house,
        "lord_of_house": lord_of_house,
        "occupant": occupant,
        "aspecting": aspecting,
        "debilitated": debilitated,
        "sep": sep,
    }


def _line(label: str, source: str, detail: str = "", confidence: str = "medium") -> str:
    parts = [
        p
        for p in (
            label,
            detail,
            f"source: {source}",
            f"confidence: {confidence}",
            CAVEAT,
        )
        if p
    ]
    return " (" + "; ".join(parts) + ")"


# --- BPHS chapter 16: kaka-vandhya (progeny defect) -----------------------


def kaka_vandhya(chart: dict) -> list[str]:
    """BPHS ch.16 rules A-C, plus adjacent progeny-defect patterns."""
    c = _ctx(chart)
    by, h = c["by_name"], c["house_of"]
    l5 = c["lord_of_house"](5)
    p5 = by.get(l5)
    out: list[str] = []

    if p5 and h(p5) == 6:
        lagna_lord = by.get(c["lord_of_house"](1))
        if lagna_lord and lagna_lord["sign"] in ("Aries", "Scorpio"):
            out.append(
                "kaka-vandhya A (5th lord in 6th, lagna lord in Mars sign)"
                + _line("", "BPHS ch.16 v.4; Hindi v.77/92")
            )
        if lagna_lord and by.get("Mars") and lagna_lord["sign"] == by["Mars"]["sign"]:
            out.append(
                "kaka-vandhya A variant (5th lord in 6th, lagna lord conjunct Mars)"
                + _line("", "Santhanam reading of BPHS ch.16 v.4", confidence="low")
            )

    mercury, ketu = by.get("Mercury"), by.get("Ketu")
    if (
        p5
        and c["debilitated"](p5)
        and mercury
        and ketu
        and h(mercury) == 5
        and h(ketu) == 5
    ):
        for houses, source in (
            ((6, 7, 8), "BPHS ch.16 v.5 (Tara Chandra)"),
            ((6, 8, 12), "BPHS ch.16 v.5 (Santhanam/Ganesh Datta)"),
        ):
            if h(p5) in houses:
                out.append(
                    f"kaka-vandhya B (5th lord debilitated in {h(p5)}th, Mercury+Ketu in 5th)"
                    + _line("", source, confidence="medium")
                )

    saturn = by.get("Saturn")
    if (
        p5
        and c["debilitated"](p5)
        and saturn
        and mercury
        and h(saturn) == 5
        and h(mercury) == 5
        and not c["aspecting"](p5, c["sign_of_house"](5))
    ):
        out.append(
            "kaka-vandhya C (debilitated 5th lord not aspecting 5th, Saturn+Mercury in 5th)"
            + _line("", "BPHS ch.16 v.6; Hindi v.79/94")
        )

    if p5 and c["debilitated"](p5):
        if c["sep"](p5, by["Sun"]) <= 12 if by.get("Sun") else False:
            out.append(
                "progeny-defect: combust 5th lord"
                + _line("", "BPHS ch.16 v.3", confidence="low")
            )
        if any(n in MALEFICS for n in c["occupant"](5)):
            out.append(
                "progeny-defect: malefic in 5th with afflicted 5th lord"
                + _line("", "BPHS ch.16 v.3", confidence="low")
            )
    l9 = by.get(c["lord_of_house"](9))
    if (
        l9
        and h(l9) == 1
        and p5
        and c["debilitated"](p5)
        and mercury
        and ketu
        and h(mercury) == 5
        and h(ketu) == 5
    ):
        out.append(
            "progeny-defect: 9th lord in lagna with afflicted 5th"
            + _line("", "BPHS ch.16 v.7", confidence="low")
        )
    rahu, moon = by.get("Rahu"), by.get("Moon")
    if rahu and moon and rahu["sign"] == moon["sign"]:
        movable_5th = c["sign_of_house"](5) in ("Aries", "Cancer", "Libra", "Capricorn")
        if movable_5th and saturn and h(saturn) == 5:
            out.append(
                "progeny-defect: movable 5th, Saturn in 5th, Rahu with Moon"
                + _line("", "BPHS ch.16 v.14", confidence="low")
            )
    return out


# --- Node and malefic conjunction defects ---------------------------------


def conjunction_defects(chart: dict) -> list[str]:
    """Guru Chandal, Angarak, Shrapit and Vish Yoga pattern flags."""
    c = _ctx(chart)
    by, sep = c["by_name"], c["sep"]
    out: list[str] = []
    pairs = (
        ("Jupiter", "Rahu", "Guru Chandal", "jagannathhora; Phaladeepika antecedent"),
        ("Jupiter", "Ketu", "Guru Chandal (Ketu variant)", "jagannathhora"),
        ("Mars", "Rahu", "Angarak", "jagannathhora"),
        ("Saturn", "Rahu", "Shrapit", "jagannathhora"),
        ("Saturn", "Ketu", "Shrapit (Ketu variant)", "jagannathhora"),
        ("Saturn", "Moon", "Vish Yoga", "Jataka Parijata VII.78-79"),
    )
    for a, b, label, source in pairs:
        pa, pb = by.get(a), by.get(b)
        if not pa or not pb or pa["sign"] != pb["sign"]:
            continue
        orb = sep(pa, pb)
        grade = "strong" if orb <= 8 else ("weak" if orb <= 20 else "minimal")
        out.append(
            f"{label} ({a}+{b}, orb {orb:.1f}deg, {grade})"
            + _line("", source, confidence="medium" if grade != "minimal" else "low")
        )
    return out


# --- Wealth, rashi and divisional defects ---------------------------------


def daridra_variants(chart: dict) -> list[str]:
    c = _ctx(chart)
    by = c["by_name"]
    out: list[str] = []
    for n, label in ((2, "2nd"), (11, "11th")):
        lord = by.get(c["lord_of_house"](n))
        if lord and (c["debilitated"](lord) or c["house_of"](lord) in (6, 8, 12)):
            out.append(
                f"Daridra pattern: afflicted {label} lord"
                + _line("", "BPHS ch.42; Jataka Parijata VII.77", confidence="medium")
            )
    jupiter = by.get("Jupiter")
    if jupiter and c["debilitated"](jupiter):
        out.append(
            "Daridra pattern: debilitated Jupiter"
            + _line("", "BPHS ch.42", confidence="medium")
        )
    return out


def dagdha_rashi(chart: dict) -> list[str]:
    c = _ctx(chart)
    out: list[str] = []
    for p in c["planets"]:
        if p["name"] not in ENEMY_SIGNS:
            continue
        if p["sign"] not in ENEMY_SIGNS[p["name"]]:
            continue
        i = _idx(p["sign"])
        before, after = SIGNS[(i - 1) % 12], SIGNS[(i + 1) % 12]
        occupants = {q["sign"]: q["name"] for q in c["planets"]}
        if occupants.get(before) in MALEFICS and occupants.get(after) in MALEFICS:
            out.append(
                f"Dagdha rashi: {p['name']} in enemy sign {p['sign']} hemmed by malefics"
                + _line(
                    "", "Phaladeepika (standard rashi-defect rule)", confidence="low"
                )
            )
    return out


def neech_kartari(chart: dict) -> list[str]:
    c = _ctx(chart)
    deb = [
        p["name"] for p in c["planets"] if c["debilitated"](p) and c["house_of"](p) == 1
    ]
    if not deb:
        return []
    malefic_12th = [n for n in c["occupant"](12) if n in MALEFICS]
    if not malefic_12th:
        return []
    return [
        "Neecha Kartari (partial: debilitated planet in lagna, malefic in 12th)"
        + _line("", "Deva Keralam s.5260", confidence="low")
        + " (D9 debilitation not checked)"
    ]


# --- Ancient arishta patterns (labels only, never predictions) ------------


def balarishta_patterns(chart: dict) -> list[str]:
    c = _ctx(chart)
    by = c["by_name"]
    out: list[str] = []
    kendras = [c["occupant"](n) for n in (1, 4, 7, 10)]
    moon = by.get("Moon")
    if moon and sum(1 for names in kendras for n in names if n in MALEFICS) >= 3:
        out.append(
            "Balarishta pattern: three malefics in kendras with Moon"
            + _line("", "Brihat Jataka VI.1", confidence="low")
        )
    if moon and c["house_of"](moon) in (6, 8):
        aspects = [
            p["name"]
            for p in c["planets"]
            if p["name"] in MALEFICS and c["aspecting"](p, moon["sign"])
        ]
        if aspects:
            out.append(
                f"Balarishta pattern: Moon in {c['house_of'](moon)}th, malefic aspect ({', '.join(aspects)})"
                + _line("", "Brihat Jataka VI.6", confidence="low")
            )
    return out


def sensory_arishta_patterns(chart: dict) -> list[str]:
    """BJ XXIII house-array patterns. Labels only; no outcome asserted."""
    c = _ctx(chart)
    out: list[str] = []
    groups = [
        ((8, 6, 2, 12), "sensory-affliction array", "Brihat Jataka XXIII.10"),
        ((9, 11, 3, 5), "hearing-affliction array", "Brihat Jataka XXIII.11"),
    ]
    for houses, label, source in groups:
        found = {}
        for n in houses:
            occupants = [
                name
                for name in c["occupant"](n)
                if name in ("Sun", "Moon", "Mars", "Saturn")
            ]
            if occupants:
                found[n] = occupants
        if len(found) >= 3:
            out.append(
                f"{label} (malefics at houses {', '.join(str(n) for n in found)})"
                + _line("", source, confidence="low")
            )
    lagna_lord = by_lagna = c["by_name"].get(c["lord_of_house"](1))
    saturn, mars, jupiter = (c["by_name"].get(n) for n in ("Saturn", "Mars", "Jupiter"))
    if jupiter and c["house_of"](jupiter) == 1:
        if saturn and c["house_of"](saturn) == 7:
            out.append(
                "mental-affliction pattern: Saturn 7th with Jupiter lagna"
                + _line("", "Brihat Jataka XXIII.13", confidence="low")
            )
        if mars and c["house_of"](mars) == 7:
            out.append(
                "mental-affliction pattern: Mars 7th with Jupiter lagna"
                + _line("", "Brihat Jataka XXIII.13", confidence="low")
            )
    moon = c["by_name"].get("Moon")
    if moon and saturn and c["house_of"](moon) == 12 and c["house_of"](saturn) == 12:
        phase = (
            float(moon.get("sidereal_longitude") or 0)
            - float((c["by_name"].get("Sun") or {}).get("sidereal_longitude") or 0)
        ) % 360
        if phase >= 180:
            out.append(
                "mental-affliction pattern: waning Moon with Saturn in 12th"
                + _line("", "Brihat Jataka XXIII.13", confidence="low")
            )
    return out


# --- Lal Kitab (separate system, kept isolated) ---------------------------


def lal_kitab_defects(chart: dict) -> list[str]:
    c = _ctx(chart)
    out: list[str] = []
    src = "Lal Kitab 1952 ed."
    rin = {"Venus", "Mercury", "Rahu"}
    for n in (2, 5, 9, 12):
        found = [name for name in c["occupant"](n) if name in rin]
        if found:
            out.append(
                f"Pitri Rin ({', '.join(found)} in house {n})"
                + _line("", src + " Dhanwantri pp.47-48", confidence="low")
            )
    ajanma = [name for name in c["occupant"](12) if name in {"Sun", "Venus", "Mars"}]
    if ajanma:
        out.append(
            f"Ajanma Rin ({', '.join(ajanma)} in house 12)"
            + _line("", src + " Dhanwantri pp.51-52", confidence="low")
        )
    jupiter = c["by_name"].get("Jupiter")
    if jupiter and c["house_of"](jupiter) == 6:
        out.append(
            "Lal Kitab: Jupiter in 6" + _line("", src + " T1/109,117", confidence="low")
        )
    sun, mercury = c["by_name"].get("Sun"), c["by_name"].get("Mercury")
    if sun and mercury and sun["sign"] == mercury["sign"] and c["house_of"](sun) == 12:
        out.append(
            "Lal Kitab: Sun+Mercury in 12"
            + _line("", src + " T1/128-129", confidence="low")
        )
    moon = c["by_name"].get("Moon")
    if moon and c["house_of"](moon) in (6, 8, 12):
        out.append(
            f"Lal Kitab: Moon in house {c['house_of'](moon)}"
            + _line("", src + " p.57", confidence="low")
        )
    return out


def sarpa_yoga_classical(chart: dict) -> list[str]:
    """Classical Sarpa yoga: malefics in three kendras, Moon excluded."""
    c = _ctx(chart)
    counts = sum(
        1
        for n in (1, 4, 7, 10)
        if any(name in MALEFICS and name != "Moon" for name in c["occupant"](n))
    )
    if counts < 3:
        return []
    return [
        "Sarpa Yoga (classical; malefics in three kendras)"
        + _line("", "BPHS 35.8; Brihat Jataka XII.2", confidence="medium")
        + " (distinct from modern Kaal Sarp)"
    ]


def kaal_sarpa_types(chart: dict) -> list[str]:
    """Modern Kaal Sarp by longitude, with the 12 named types."""
    c = _ctx(chart)
    by = c["by_name"]
    rahu, ketu = by.get("Rahu"), by.get("Ketu")
    if not rahu or not ketu:
        return []
    names = (
        "Anant",
        "Kulik",
        "Vasuki",
        "Shankhpal",
        "Padma",
        "Mahapadma",
        "Takshak",
        "Karkotak",
        "Shankhchud",
        "Ghatak",
        "Vishdhar",
        "Sheshnag",
    )
    rahu_house = c["house_of"](rahu)
    grahas = [
        p
        for p in c["planets"]
        if p["name"] in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    ]
    axis = float(rahu.get("sidereal_longitude") or 0) % 360
    side_a = [
        p
        for p in grahas
        if (float(p.get("sidereal_longitude") or 0) - axis) % 360 <= 180
    ]
    side_b = [p for p in grahas if p not in side_a]
    full, partial = len(side_b) == 0, len(side_b) == 1
    if not (full or partial):
        return []
    direction = "Rahu to Ketu" if len(side_a) >= len(side_b) else "Ketu to Rahu"
    label = "Kala Amrita" if direction == "Ketu to Rahu" else "Kaal Sarp"
    return [
        f"{label} ({names[rahu_house - 1]}, Rahu in house {rahu_house}, {direction}, "
        f"{'full' if full else 'partial'})"
        + _line("", "modern Kaal Sarp convention; not in BPHS", confidence="low")
    ]


def kuja_sign_exceptions(chart: dict) -> list[str]:
    """Modern Manglik house count with classical sign exceptions."""
    c = _ctx(chart)
    mars = c["by_name"].get("Mars")
    if not mars:
        return []
    house = c["house_of"](mars)
    if house not in (1, 2, 4, 7, 8, 12):
        return []
    exceptions = {
        (1, "Aries"),
        (2, "Gemini"),
        (2, "Virgo"),
        (4, "Aries"),
        (4, "Scorpio"),
        (7, "Cancer"),
        (7, "Capricorn"),
        (7, "Pisces"),
        (8, "Cancer"),
        (8, "Sagittarius"),
        (12, "Sagittarius"),
        (12, "Taurus"),
        (12, "Libra"),
    }
    cancelled = (house, mars["sign"]) in exceptions
    return [
        f"Manglik pattern (Mars in house {house} {mars['sign']}; "
        f"sign exception {'yes' if cancelled else 'no'})"
        + _line(
            "",
            "modern 1/2/4/7/8/12 rule; BPHS 80.47 excludes house 2",
            confidence="low",
        )
    ]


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


def ganda_moola(chart: dict) -> list[str]:
    """Moon in the six Ganda Moola nakshatras, plus Abhukta Mula."""
    moon = _ctx(chart)["by_name"].get("Moon")
    if not moon:
        return []
    lon = float(moon.get("sidereal_longitude") or 0) % 360
    idx = int(lon / (360 / 27))
    if NAKSHATRAS[idx] not in (
        "Ashwini",
        "Ashlesha",
        "Magha",
        "Jyeshtha",
        "Mula",
        "Revati",
    ):
        return []
    abhukta = 208.0 <= lon <= 212.0
    label = "Abhukta Mula (Jyeshtha-Mula junction)" if abhukta else "Ganda Moola"
    return [
        f"{label} (Moon in {NAKSHATRAS[idx]})"
        + _line("", "Jataka Parijata IX.45; Phaladeepika XII.9", confidence="low")
    ]


LAL_KITAB_SIGHTS = {
    1: (7,),
    2: (6,),
    3: (9, 11),
    4: (10,),
    5: (9,),
    6: (12,),
    8: (2,),
}


def lal_kitab_sleeping(chart: dict) -> list[str]:
    c = _ctx(chart)
    out: list[str] = []
    occupied = {n for n in range(1, 13) if c["occupant"](n)}
    for p in c["planets"]:
        h = c["house_of"](p)
        for target in LAL_KITAB_SIGHTS.get(h, ()):
            if target not in occupied:
                out.append(
                    f"Lal Kitab: sleeping {p['name']} (sights empty house {target})"
                    + _line("", "Lal Kitab 1952; sleeping planets", confidence="low")
                )
    return out


def lal_kitab_manusia(chart: dict) -> list[str]:
    c = _ctx(chart)
    by = c["by_name"]
    out: list[str] = []
    sun, mercury, mars = by.get("Sun"), by.get("Mercury"), by.get("Mars")
    if sun and mercury and sun["sign"] == mercury["sign"]:
        out.append(
            "Lal Kitab: artificial Mars (Sun+Mercury)"
            + _line("", "Lal Kitab 1952; masnui planets", confidence="low")
        )
    if mars and mercury and mars["sign"] == mercury["sign"]:
        out.append(
            "Lal Kitab: artificial Saturn/Rahu (Mars+Mercury)"
            + _line("", "Lal Kitab 1952; masnui planets", confidence="low")
        )
    return out


def lal_kitab_extra_rins(chart: dict) -> list[str]:
    c = _ctx(chart)
    by = c["by_name"]
    out: list[str] = []
    jupiter = by.get("Jupiter")
    enemies = {"Sun", "Moon", "Mars"}
    if jupiter:
        for n in (2, 5, 9, 12):
            found = [name for name in c["occupant"](n) if name in enemies]
            if found:
                out.append(
                    f"Lal Kitab: Jupiter Rin ({', '.join(found)} in house {n})"
                    + _line("", "Lal Kitab 1952 p.47,57", confidence="low")
                )
    venus = by.get("Venus")
    if venus and c["house_of"](venus) == 11:
        out.append(
            "Lal Kitab: Venus in 11 (marriage charity rule)"
            + _line("", "Lal Kitab 1952 T1/212-213", confidence="low")
        )
    rahu = by.get("Rahu")
    if rahu and c["house_of"](rahu) == 9 and not c["occupant"](1):
        out.append(
            "Lal Kitab: Rahu in 9 with empty lagna"
            + _line("", "Lal Kitab 1952 diary p.169", confidence="low")
        )
    return out


def detect_all_defects(chart: dict) -> list[str]:
    """Every defect detector, in a stable order."""
    out: list[str] = []
    for detector in (
        kaka_vandhya,
        conjunction_defects,
        daridra_variants,
        dagdha_rashi,
        neech_kartari,
        balarishta_patterns,
        sensory_arishta_patterns,
        sarpa_yoga_classical,
        kaal_sarpa_types,
        kuja_sign_exceptions,
        ganda_moola,
        lal_kitab_defects,
        lal_kitab_sleeping,
        lal_kitab_manusia,
        lal_kitab_extra_rins,
    ):
        out.extend(detector(chart))
    return out
