"""Remaining Lal Kitab defect rules, kept isolated from Parashari logic.

Pure, stdlib-only functions over a chart dict. Lal Kitab uses fixed houses:
Aries is always house 1 whatever the ascendant. Nothing here reads lordship,
functional benefic/malefic tables, or classical divisional charts.

All lines carry source and confidence. Health rows are traditional themes only,
never a diagnosis or a prediction of illness. Nothing asserts death, violence,
or any certain life outcome.

Sources consulted (secondary summaries of the 1952 edition):
  https://www.astrosage.com/lalkitab/lalkitab.pdf (1952 text, English translation)
  https://astrogurukul.com/web/masnui-planets-artificial-planets/ (1941 p.392 table)
  https://paramarsh.app/wiki/lal-kitab/ (drishti, ages, Mangal Bad, planet roles)
  https://mahadasha.com/lal-kitab/teva-calculator (Teva types)
  https://mahadasha.com/lal-kitab/sleeping-planets-calculator (sleeping houses)
  https://mahadasha.com/lal-kitab/mangal-badd-calculator (Mangal Badd/Nek)
  https://astrobix.com/lalkitabblog/10-relationship-of-planets-according-to-lal-kitab.html
  https://astrobix.com/lalkitabblog/5-aspects-of-planets-in-lal-kitab.html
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

SOURCE = "Lal Kitab 1952"
CAVEAT = "pattern only; not a prediction"
HEALTH_CAVEAT = "traditional theme only; not a medical diagnosis"

# Fixed-house friend/enemy table. Values marked as asymmetric in the sources
# are recorded from the subject planet's own point of view.
ENEMIES = {
    "Sun": {"Venus", "Saturn", "Rahu", "Ketu"},
    "Moon": {"Rahu", "Ketu", "Mercury"},
    "Mars": {"Mercury", "Ketu", "Saturn"},
    "Mercury": {"Moon", "Jupiter"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon", "Rahu", "Jupiter"},
    "Saturn": {"Sun", "Moon", "Mars"},
    "Rahu": {"Sun", "Venus", "Mars"},
    "Ketu": {"Sun", "Moon", "Mars"},
}

PAKKA_GHAR = {
    "Sun": (1,),
    "Moon": (4,),
    "Mars": (1, 8),
    "Mercury": (7,),
    "Jupiter": (2, 4),
    "Venus": (2,),
    "Saturn": (8, 10),
    "Rahu": (12,),
    "Ketu": (6,),
}

EXALTED_HOUSE = {
    "Sun": (1,),
    "Moon": (4,),
    "Mars": (10,),
    "Mercury": (5,),
    "Jupiter": (4,),
    "Venus": (6,),
    "Saturn": (7,),
    "Rahu": (3, 6),
    "Ketu": (9, 12),
}

# house -> ((target house, strength), ...); directional, not reciprocal.
DRISHTI = {
    1: ((7, "full"),),
    2: ((6, "quarter"),),
    3: ((9, "partial"), (11, "partial")),
    4: ((10, "full"),),
    5: ((9, "partial"),),
    6: ((12, "quarter"),),
    8: ((2, "full"),),
}

# The complete two-planet artificial-planet table (1941 ed. p.392).
MANUSIA_PAIRS = (
    ("Sun", "Venus", "Jupiter (khali hawai)"),
    ("Mercury", "Venus", "Sun"),
    ("Sun", "Jupiter", "Moon"),
    ("Rahu", "Ketu", "Venus (khali hawai)"),
    ("Sun", "Mercury", "Mars (Nek)"),
    ("Sun", "Saturn", "Mars (Bad)"),
    ("Jupiter", "Rahu", "Mercury"),
    ("Venus", "Jupiter", "Saturn like Ketu"),
    ("Mars", "Mercury", "Saturn like Rahu (Manda)"),
    ("Mars", "Saturn", "Rahu Uccha"),
    ("Sun", "Saturn", "Rahu Neecha"),
    ("Venus", "Saturn", "Ketu Uccha"),
    ("Moon", "Saturn", "Ketu Neecha"),
)

MATURITY_AGE = {
    "Jupiter": 16,
    "Sun": 22,
    "Moon": 24,
    "Venus": 25,
    "Mars": 28,
    "Mercury": 34,
    "Saturn": 36,
    "Rahu": 42,
    "Ketu": 48,
}

NABALIG_AGE = 12
CHILD_PLANTED_KENDRA = (1, 4, 7, 10)


def _line(
    label: str = "", detail: str = "", confidence: str = "low", health: bool = False
) -> str:
    parts = [
        label,
        detail,
        f"source: {SOURCE}",
        f"confidence: {confidence}",
        HEALTH_CAVEAT if health else CAVEAT,
    ]
    return " (" + "; ".join(p for p in parts if p) + ")"


def _idx(sign: str) -> int:
    return SIGNS.index(sign) if sign in SIGNS else -1


def _ctx(chart: dict) -> dict:
    planets = [p for p in (chart.get("planets") or []) if _idx(p.get("sign", "")) >= 0]
    by_name = {p["name"]: p for p in planets}

    def house_of(p: dict) -> int:
        return _idx(p["sign"]) + 1  # fixed-house Lal Kitab chart; no lagna

    def occupants(n: int) -> list[dict]:
        return [p for p in planets if house_of(p) == n]

    def aspects(p: dict, target: int) -> str | None:
        for house, strength in DRISHTI.get(house_of(p), ()):
            if house == target:
                return strength
        return None

    return {
        "planets": planets,
        "by_name": by_name,
        "house_of": house_of,
        "occupants": occupants,
        "aspects": aspects,
        "is_occupied": lambda n: bool(occupants(n)),
    }


def _enemy_pressure(chart: dict) -> list[dict]:
    """Enemy conjunction/drishti per planet, with Lal Kitab cancellations."""
    c = _ctx(chart)
    out: list[dict] = []
    for p in c["planets"]:
        name = p["name"]
        foes = ENEMIES.get(name)
        if not foes:
            continue
        house = c["house_of"](p)
        conjunct = [
            q["name"] for q in c["occupants"](house) if q["name"] in foes and q is not p
        ]
        aspecting = [
            f"{q['name']} ({c['aspects'](q, house)})"
            for q in c["planets"]
            if q["name"] in foes and q is not p and c["aspects"](q, house)
        ]
        cancellations: list[str] = []
        if len(conjunct) >= 2:
            # Lal Kitab: inimical planets sharing one house do not act as enemies.
            cancellations.append("two or more inimical planets in one house")
        out.append(
            {
                "planet": name,
                "house": house,
                "conjunct": conjunct,
                "aspecting": aspecting,
                "cancellations": cancellations,
            }
        )
    return out


def kayam_status(chart: dict) -> dict:
    """Per-planet Kayam state: no enemy planet conjoins or aspects it."""
    state: dict[str, dict] = {}
    for row in _enemy_pressure(chart):
        foes = row["conjunct"] + row["aspecting"]
        state[row["planet"]] = {
            "kayam": not foes,
            "enemies": foes,
            "cancellations": row["cancellations"],
        }
    return state


def kayam_defects(chart: dict) -> list[str]:
    """Planets whose Kayam state is broken by an enemy, with cancellations."""
    out: list[str] = []
    for row in _enemy_pressure(chart):
        foes = row["conjunct"] + row["aspecting"]
        if not foes or row["cancellations"]:
            continue
        parts = []
        if row["conjunct"]:
            parts.append("conjunct " + ", ".join(row["conjunct"]))
        if row["aspecting"]:
            parts.append("aspected by " + ", ".join(row["aspecting"]))
        out.append(
            f"Kayam broken for {row['planet']} in house {row['house']} "
            f"({'; '.join(parts)})" + _line()
        )
    return out


def enemy_table_defects(chart: dict) -> list[str]:
    """Complete enemy-table check: enemy pressure or its cancellation."""
    out: list[str] = []
    for row in _enemy_pressure(chart):
        foes = row["conjunct"] + row["aspecting"]
        if not foes:
            continue
        detail = "; ".join(
            p
            for p in (
                "conjunct " + ", ".join(row["conjunct"]) if row["conjunct"] else "",
                "aspect " + ", ".join(row["aspecting"]) if row["aspecting"] else "",
                "cancelled: " + ", ".join(row["cancellations"])
                if row["cancellations"]
                else "",
            )
            if p
        )
        out.append(
            f"enemy-table pressure on {row['planet']} in house {row['house']} ({detail})"
            + _line()
        )
    return out


def manusia_artificial_planets(chart: dict) -> list[str]:
    """Full two-planet pair table; pairs must share a fixed house."""
    c = _ctx(chart)
    by, house_of = c["by_name"], c["house_of"]
    out: list[str] = []
    for first, second, result in MANUSIA_PAIRS:
        a, b = by.get(first), by.get(second)
        if not a or not b or house_of(a) != house_of(b):
            continue
        out.append(
            f"Manusia {result} ({first}+{second} in house {house_of(a)})"
            + _line(confidence="low")
        )
    return out


def _sleeping_names(ctx: dict) -> set[str]:
    names: set[str] = set()
    for p in ctx["planets"]:
        targets = [house for house, _ in DRISHTI.get(ctx["house_of"](p), ())]
        if not targets or any(ctx["is_occupied"](n) for n in targets):
            continue
        name = p["name"]
        if ctx["house_of"](p) in PAKKA_GHAR.get(name, ()) + EXALTED_HOUSE.get(name, ()):
            continue
        names.add(name)
    return names


def sleeping_planets(chart: dict) -> list[str]:
    """Planet sleeps when every house it sights is empty."""
    c = _ctx(chart)
    return [
        f"sleeping planet: {name} (all sighted houses empty)" + _line()
        for name in sorted(_sleeping_names(c))
    ]


def sleeping_houses(chart: dict) -> list[str]:
    """Empty house with no incoming drishti; soya teva when 1 and 7 sleep."""
    c = _ctx(chart)
    out: list[str] = []
    sleepers: list[int] = []
    for n in range(1, 13):
        if c["is_occupied"](n):
            continue
        if any(c["aspects"](p, n) for p in c["planets"]):
            continue
        sleepers.append(n)
        out.append(f"sleeping house {n}" + _line())
    if 1 in sleepers and 7 in sleepers:
        out.append("sleeping teva (houses 1 and 7 empty and unsighted)" + _line())
    return out


def nabalig_teva(chart: dict, age: int | None = None) -> list[str]:
    """Strict and loose immature-chart forms, plus pre-12 reading caution."""
    c = _ctx(chart)
    out: list[str] = []
    loose_alone = {"Mercury", "Saturn", "Rahu", "Ketu"}

    def empty_strict(n: int) -> bool:
        return not c["is_occupied"](n)

    def empty_loose(n: int) -> bool:
        return all(p["name"] in loose_alone for p in c["occupants"](n))

    if all(empty_strict(n) for n in CHILD_PLANTED_KENDRA):
        out.append("Nabalig teva (strict: houses 1, 4, 7, 10 empty)" + _line())
    elif all(empty_loose(n) for n in CHILD_PLANTED_KENDRA):
        out.append(
            "Nabalig teva variant (only Mercury/Saturn/Rahu/Ketu in 1, 4, 7, 10)"
            + _line(confidence="low")
        )
    if age is not None and 0 <= age < NABALIG_AGE:
        out.append(
            f"Nabalig age caution (age {age}; readings before {NABALIG_AGE} are unsettled)"
            + _line()
        )
    return out


def maturity_age_rules(chart: dict, age: int) -> list[str]:
    """Traditional age at which a planet comes into its own."""
    c = _ctx(chart)
    sleeping = _sleeping_names(c)
    out: list[str] = []
    for name, due in MATURITY_AGE.items():
        if name not in c["by_name"]:
            continue
        if age < due:
            continue
        note = "sleeping planet may stir" if name in sleeping else "age marker reached"
        out.append(f"maturity age: {name} {due} ({note} at age {age})" + _line())
    return out


def mangal_bad_classification(chart: dict) -> list[str]:
    """Nek / Badd / mixed Mars classification with cancellations."""
    c = _ctx(chart)
    by, house_of = c["by_name"], c["house_of"]
    mars = by.get("Mars")
    if not mars:
        return []
    house = house_of(mars)
    support = [
        name
        for name in ("Sun", "Moon", "Jupiter")
        if name in by and (house_of(by[name]) == house or c["aspects"](by[name], house))
    ]
    spoilers: list[str] = []
    if "Saturn" in by and house_of(by["Saturn"]) == house:
        spoilers.append("Saturn with Mars")
    if "Mercury" in by and house_of(by["Mercury"]) == house:
        spoilers.append("Mercury with Mars")
    if house in (1, 4, 8) and not support:
        spoilers.append(f"Mars in house {house} without Sun/Moon/Jupiter support")
    if "Ketu" in by and house_of(by["Ketu"]) in (1, 8):
        spoilers.append("Ketu in 1 or 8")
    if "Mercury" in by and house_of(by["Mercury"]) == 3:
        spoilers.append("Mercury in 3")
    if "Ketu" in by and house_of(by["Ketu"]) == 3:
        spoilers.append("Ketu in 3")
    sun = by.get("Sun")
    if sun and house_of(sun) in (6, 7, 10, 12):
        spoilers.append(f"Sun in house {house_of(sun)}")
    if "Moon" in by and house_of(by["Moon"]) == 12:
        spoilers.append("Moon in 12")
    if sun and "Saturn" in by and house_of(sun) == house_of(by["Saturn"]):
        spoilers.append("Sun-Saturn conjunction")
    sun_mercury_separate = not (
        sun and "Mercury" in by and house_of(sun) == house_of(by["Mercury"])
    )
    if sun_mercury_separate:
        if "Rahu" in by and house_of(by["Rahu"]) == 5:
            spoilers.append("Rahu in 5")
        if "Venus" in by and house_of(by["Venus"]) == 9:
            spoilers.append("Venus in 9")
    cancellations: list[str] = []
    if support:
        cancellations.append("support from " + ", ".join(support))
    if sun and "Mercury" in by and house_of(sun) == house_of(by["Mercury"]) == 1:
        cancellations.append("Sun+Mercury in 1 cancels adverse Mars indicators")
    if spoilers and cancellations:
        verdict = "mixed (indicators and cancellations both present)"
    elif spoilers:
        verdict = "Badd"
    elif support or (not sun_mercury_separate):
        verdict = "Nek"
    else:
        verdict = "mixed"
    detail = "; ".join(
        p
        for p in (
            "spoilers: " + ", ".join(spoilers) if spoilers else "",
            "cancellations: " + ", ".join(cancellations) if cancellations else "",
        )
        if p
    )
    return [f"Mangal {verdict} (Mars in house {house}; {detail})" + _line()]


def health_house_rules(chart: dict) -> list[str]:
    """Traditional health/sleep themes. Never a diagnosis or prediction."""
    c = _ctx(chart)
    by, house_of = c["by_name"], c["house_of"]
    out: list[str] = []

    jupiter = by.get("Jupiter")
    if jupiter:
        if house_of(jupiter) == 6:
            out.append("Jupiter health theme: Jupiter in house 6" + _line(health=True))
        if house_of(jupiter) == 1 and "Saturn" in by and house_of(by["Saturn"]) == 9:
            out.append(
                "Jupiter health theme: Jupiter in 1 with Saturn in 9"
                + _line(health=True)
            )
        if any(
            name in by and house_of(by[name]) == house_of(jupiter)
            for name in ("Saturn", "Rahu", "Ketu")
        ):
            out.append(
                "Jupiter health theme: Jupiter joined by Saturn/Rahu/Ketu"
                + _line(health=True)
            )

    rahu = by.get("Rahu")
    if rahu:
        if house_of(rahu) == 9 and not c["is_occupied"](1):
            out.append(
                "Rahu health theme: Rahu in 9 with empty house 1" + _line(health=True)
            )
        if house_of(rahu) == 10:
            out.append("Rahu health theme: Rahu in house 10" + _line(health=True))
        if house_of(rahu) == 12:
            out.append("Rahu sleep/mental theme: Rahu in house 12" + _line(health=True))

    sun, mercury = by.get("Sun"), by.get("Mercury")
    if sun and mercury and house_of(sun) == house_of(mercury):
        h = house_of(sun)
        if h in (1, 5, 12):
            out.append(
                f"Sun-Mercury health theme: conjunction in house {h}"
                + _line(health=True)
            )
    return out


def detect_all_lal_kitab_extra(chart: dict) -> list[str]:
    """Every extra Lal Kitab detector, in a stable order."""
    out: list[str] = []
    for detector in (
        kayam_defects,
        enemy_table_defects,
        manusia_artificial_planets,
        sleeping_planets,
        sleeping_houses,
        mangal_bad_classification,
        health_house_rules,
    ):
        out.extend(detector(chart))
    return out
