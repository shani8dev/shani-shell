"""KP / modern cusp and chart defect screens.

Pure functions on a chart dict. Every result carries a provenance tag and a
caveat. This module is deliberately KP/modern: it does not compute classical
yogas, and its Arudha and Chara Karaka sections are labelled Jaimini, not KP.
No detector makes an event, death or illness prediction.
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

NAKSHATRA_LORDS = (
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
)
NAKSHATRA_ARC = 360.0 / 27.0

DEBILITATION = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mars": "Cancer",
    "Mercury": "Pisces",
    "Jupiter": "Capricorn",
    "Venus": "Virgo",
    "Saturn": "Aries",
}

MALEFICS = frozenset({"Sun", "Mars", "Saturn", "Rahu", "Ketu"})
NODES = frozenset({"Rahu", "Ketu"})
VISIBLE = frozenset({"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"})

ASPECTS = {
    "Mars": frozenset({4, 7, 8}),
    "Jupiter": frozenset({5, 7, 9}),
    "Saturn": frozenset({3, 7, 10}),
}

DAY_LORDS = {
    "sunday": "Sun",
    "monday": "Moon",
    "tuesday": "Mars",
    "wednesday": "Mercury",
    "thursday": "Jupiter",
    "friday": "Venus",
    "saturday": "Saturn",
}

SOURCE_KP = "KP readers 1/3/4; KP Astrology Pro; jagannathhora.com KP cusp rules"
SOURCE_MODERN = "modern engine convention (Parasara Jyotish; Jagannatha Hora guides)"
SOURCE_JAIMINI = "Jaimini/engine convention (jagannathhora.com; Kalmanas)"
CAVEAT = (
    "Pattern only; not a prediction. KP/modern rules, kept separate from "
    "classical yoga rules."
)

# Parasara Jyotish, Shadbala calculator: minimum rupas per graha. Nodes are
# outside the six-fold system and are deliberately absent.
SHADBALA_MINIMA = {
    "Sun": 6.5,
    "Moon": 6.0,
    "Mars": 5.0,
    "Mercury": 7.0,
    "Jupiter": 6.5,
    "Venus": 5.5,
    "Saturn": 5.0,
}
SHADBALA_COMPONENT_MINIMA = {
    "high": {"sthana": 165, "dig": 35, "kala": 50, "cheshta": 112, "ayana": 30},
    "mid": {"sthana": 133, "dig": 50, "kala": 30, "cheshta": 100, "ayana": 40},
    "low": {"sthana": 96, "dig": 30, "kala": 40, "cheshta": 67, "ayana": 20},
}

# KP cusp adverse sets. Marriage 1/6/10/12: KP reader 4. Job 1/5/9/12 is the
# separate job-loss rule from KP Astrology Pro; health 6/8/12 is the modern
# adverse-only screen, not a promise test.
MATTERS = {
    "marriage": {
        "cusp": 7,
        "required": frozenset({2, 7, 11}),
        "adverse": frozenset({1, 6, 10, 12}),
        "confidence": "high",
    },
    "job": {
        "cusp": 10,
        "required": frozenset({2, 6, 10, 11}),
        "adverse": frozenset({1, 5, 9, 12}),
        "confidence": "high",
    },
    "health": {
        "cusp": 6,
        "required": frozenset(),
        "adverse": frozenset({6, 8, 12}),
        "confidence": "medium",
    },
}

ALLOWED_AL_HOUSES = frozenset({3, 4, 5, 9, 10, 11})
KARAKA_ROLES_8 = (
    "Atmakaraka",
    "Amatyakaraka",
    "Bhratrikaraka",
    "Matrikaraka",
    "Pitrikaraka",
    "Putrakaraka",
    "Gnatikaraka",
    "Darakaraka",
)
KARAKA_ROLES_7 = (
    "Atmakaraka",
    "Amatyakaraka",
    "Bhratrikaraka",
    "PitruMatriKaraka",
    "Putrakaraka",
    "Gnatikaraka",
    "Darakaraka",
)

_ALIASES = {
    name.casefold(): name
    for name in (
        *SIGNS,
        *VISIBLE,
        *NODES,
        "PitruMatriKaraka",
    )
}
_ALIASES.update(
    {
        "asc": "Ascendant",
        "lagna": "Ascendant",
        "ju": "Jupiter",
        "sa": "Saturn",
        "su": "Sun",
        "mo": "Moon",
        "ma": "Mars",
        "me": "Mercury",
        "ve": "Venus",
        "ra": "Rahu",
        "ke": "Ketu",
    }
)


def _name(value: object) -> str:
    """Canonical planet or sign name; unknown values pass through as text."""
    key = " ".join(str(value or "").split()).casefold()
    return _ALIASES.get(key, str(value or "").strip())


def _index(sign: str) -> int:
    try:
        return SIGNS.index(_name(sign))
    except ValueError as exc:
        raise ValueError(f"Unknown sign: {sign!r}") from exc


def _planets(chart: dict) -> list[dict]:
    return [p for p in chart.get("planets") or [] if isinstance(p, dict)]


def _by_name(chart: dict) -> dict[str, dict]:
    return {_name(p.get("name")): p for p in _planets(chart)}


def _lagna(chart: dict) -> str:
    houses = chart.get("houses") or []
    sign = chart.get("ascendant_sign") or (houses[0].get("sign") if houses else None)
    return _name(sign) if sign in _ALIASES.values() else "Aries"


def _house_of(object_sign: str, lagna: str) -> int:
    return ((_index(object_sign) - _index(lagna)) % 12) + 1


def _sign_of_house(number: int, lagna: str) -> str:
    return SIGNS[(_index(lagna) + int(number) - 1) % 12]


def _longitude(planet: dict) -> float:
    raw = planet.get("sidereal_longitude", planet.get("longitude"))
    if isinstance(raw, (int, float)):
        return float(raw) % 360.0
    sign = planet.get("sign")
    degree = planet.get("degree", 0.0)
    if sign:
        return (_index(sign) * 30.0 + float(degree or 0.0)) % 360.0
    return 0.0


def _star_lord(longitude: float) -> str:
    return NAKSHATRA_LORDS[int(longitude // NAKSHATRA_ARC) % 9]


def _separation(a: float, b: float) -> float:
    gap = abs(a - b) % 360.0
    return min(gap, 360.0 - gap)


def _aspects(planet: dict, target_sign: str) -> bool:
    name = _name(planet.get("name"))
    offsets = ASPECTS.get(name, frozenset({7}))
    source_sign = planet.get("sign")
    if not source_sign:
        return False
    distance = ((_index(target_sign) - _index(source_sign)) % 12) + 1
    return distance in offsets


def _conjoined(a: dict, b: dict, orb: float) -> bool:
    if (
        not a.get("sign")
        or not b.get("sign")
        or _name(a.get("sign")) != _name(b.get("sign"))
    ):
        return False
    return _separation(_longitude(a), _longitude(b)) <= orb


def _significators(chart: dict) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    raw = chart.get("significators") or {}
    for planet, houses in raw.items():
        try:
            out[_name(planet)] = {int(h) for h in houses}
        except (TypeError, ValueError):
            continue
    return out


def _houses_signified(chart: dict, planet_name: str) -> set[int]:
    """Houses occupied and owned by a planet (explicit grid wins)."""
    explicit = _significators(chart).get(planet_name)
    if explicit is not None:
        return set(explicit)
    planet = _by_name(chart).get(planet_name)
    if not planet or not planet.get("sign"):
        return set()
    lagna = _lagna(chart)
    houses = chart.get("houses") or []
    out = {_house_of(_name(planet["sign"]), lagna)}
    for house in houses:
        if not isinstance(house, dict):
            continue
        number = house.get("house_number")
        sign = house.get("sign")
        if number and sign and _name(LORDS.get(_name(sign))) == planet_name:
            try:
                out.add(int(number))
            except (TypeError, ValueError):
                pass
    if not houses:
        for number in range(1, 13):
            if LORDS.get(_sign_of_house(number, lagna)) == planet_name:
                out.add(number)
    return out


def _cusps(chart: dict) -> dict[int, dict]:
    raw = chart.get("cusps") or {}
    out: dict[int, dict] = {}
    if isinstance(raw, dict):
        items = raw.items()
    else:
        items = (
            (c.get("house", c.get("house_number", c.get("number"))), c)
            for c in raw
            if isinstance(c, dict)
        )
    for number, cusp in items:
        try:
            out[int(number)] = cusp if isinstance(cusp, dict) else {}
        except (TypeError, ValueError):
            continue
    return out


def _cusp_levels(chart: dict, number: int) -> list[str]:
    """Cusp sub-lord, its star lord and its sub lord: the KP three levels."""
    cusp = _cusps(chart).get(number)
    if not cusp:
        return []
    sub = _name(cusp.get("sub_lord") or cusp.get("sublord") or cusp.get("sub"))
    if not sub:
        return []
    chain = (chart.get("sub_lord_chains") or {}).get(sub) or {}
    star = _name(cusp.get("sub_lord_star_lord") or chain.get("star_lord"))
    sub_sub = _name(cusp.get("sub_lord_sub_lord") or chain.get("sub_lord"))
    return [p for p in (sub, star, sub_sub) if p]


def cusp_adverse_significators(chart: dict, matter: str = "marriage") -> dict:
    """Screen one KP cusp against its adverse house set.

    ``chart['cusps']`` may be a house-number keyed dict or a list of dicts with
    ``house`` and ``sub_lord``. ``chart['significators']`` may override the
    occupied/owned house calculation. No verdict is an event prediction.
    """
    key = str(matter).strip().casefold()
    rule = MATTERS.get(key)
    if not rule:
        raise ValueError(f"Unknown matter: {matter!r}")
    number = rule["cusp"]
    levels = _cusp_levels(chart, number)
    houses: set[int] = set()
    for planet in levels:
        houses |= _houses_signified(chart, planet)
    adverse = sorted(houses & set(rule["adverse"]))
    required = sorted(houses & set(rule["required"]))
    if not levels:
        status = "no_cusp_data"
    elif adverse and required:
        status = "mixed"
    elif adverse:
        status = "adverse_only"
    elif required:
        status = "required_only"
    else:
        status = "none"
    return {
        "matter": key,
        "cusp": number,
        "levels": levels,
        "houses_signified": sorted(houses),
        "required_houses": list(rule["required"]),
        "required_hits": required,
        "adverse_houses": list(rule["adverse"]),
        "adverse_hits": adverse,
        "adverse_present": bool(adverse),
        "status": status,
        "source": SOURCE_KP,
        "confidence": rule["confidence"],
        "caveat": CAVEAT,
    }


def detect_cusp_adverse_patterns(chart: dict) -> list[dict]:
    """All KP cusp adverse screens that have cusp sub-lord data."""
    return [
        cusp_adverse_significators(chart, matter)
        for matter in MATTERS
        if _cusp_levels(chart, MATTERS[matter]["cusp"])
    ]


def node_signification(chart: dict, node: str = "Rahu", orb: float = 10.0) -> dict:
    """KP node chain: conjoined planets, star lord, aspecting planet, sign lord.

    The nodes themselves cast no aspects. Aspecting planets are those whose
    sign-based graha aspect falls on the node's sign.
    """
    name = _name(node)
    if name not in NODES:
        raise ValueError(f"Unknown node: {node!r}")
    planet = _by_name(chart).get(name)
    if not planet or not planet.get("sign"):
        return {
            "node": name,
            "present": False,
            "conjoined": [],
            "star_lord": None,
            "aspecting_planets": [],
            "sign_lord": None,
            "node_aspects": [],
            "source": SOURCE_KP,
            "confidence": "high",
            "caveat": CAVEAT,
        }
    sign = _name(planet["sign"])
    others = [p for p in _planets(chart) if _name(p.get("name")) != name]
    conjoined = sorted(
        _name(p.get("name")) for p in others if _conjoined(planet, p, float(orb))
    )
    aspecting = sorted(
        _name(p.get("name"))
        for p in others
        if _name(p.get("name")) not in NODES and _aspects(p, sign)
    )
    return {
        "node": name,
        "present": True,
        "sign": sign,
        "longitude": round(_longitude(planet), 4),
        "conjoined": conjoined,
        "star_lord": _star_lord(_longitude(planet)),
        "aspecting_planets": aspecting,
        "sign_lord": LORDS.get(sign),
        "node_aspects": [],
        "rule": "Node signifies conjunct planets, star lord, aspecting planets, sign lord; no node aspects",
        "source": SOURCE_KP,
        "confidence": "high",
        "caveat": CAVEAT,
    }


def detect_node_signification_defects(chart: dict, orb: float = 10.0) -> list[dict]:
    """Affliction flags on the node chain; no event or health prediction."""
    out: list[dict] = []
    lagna = _lagna(chart)
    for node in ("Rahu", "Ketu"):
        info = node_signification(chart, node, orb)
        if not info["present"]:
            continue
        flags: list[str] = []
        if any(_name(p) in MALEFICS for p in info["conjoined"]):
            flags.append("malefic_conjunct")
        star = _by_name(chart).get(info["star_lord"])
        if (
            star
            and star.get("sign")
            and _name(star["sign"]) == DEBILITATION.get(info["star_lord"])
        ):
            flags.append("star_lord_debilitated")
        lord = info["sign_lord"]
        lord_planet = _by_name(chart).get(lord) or {}
        lord_sign = _name(lord_planet.get("sign")) if lord_planet.get("sign") else None
        lord_house = _house_of(lord_sign, lagna) if lord_sign else None
        if lord_house in (6, 8, 12):
            flags.append("sign_lord_in_dusthana")
        out.append(
            {
                "node": node,
                "flags": flags,
                "detail": info,
                "source": SOURCE_KP,
                "confidence": "medium",
                "caveat": CAVEAT,
            }
        )
    return out


def expected_ruling_planets(chart: dict, scheme: str = "primary") -> dict:
    """KP ruling planets at judgment: day, Moon star/sign, lagna sign/star."""
    key = str(scheme).strip().casefold()
    if key not in ("primary", "modern"):
        raise ValueError(f"Unknown ruling-planet scheme: {scheme!r}")
    by_name = _by_name(chart)
    day = chart.get("day_lord") or chart.get("weekday")
    day_lord = DAY_LORDS.get(str(day).strip().casefold(), _name(day))
    moon = by_name.get("Moon")
    moon_sign = _name(moon.get("sign")) if moon and moon.get("sign") else None
    moon_star = _name(chart.get("moon_star_lord")) or (
        _star_lord(_longitude(moon)) if moon else None
    )
    lagna = _lagna(chart)
    lagna_star = _name(chart.get("ascendant_star_lord"))
    if not lagna_star and isinstance(chart.get("ascendant_longitude"), (int, float)):
        lagna_star = _star_lord(float(chart["ascendant_longitude"]))
    expected = [
        day_lord if day_lord in VISIBLE or day_lord in NODES else None,
        moon_star,
        LORDS.get(moon_sign) if moon_sign else None,
        LORDS.get(lagna),
        lagna_star,
    ]
    if key == "modern":
        expected.extend(
            [
                _name(chart.get("moon_sub_lord")) or None,
                _name(chart.get("ascendant_sub_lord")) or None,
            ]
        )
    return {
        "scheme": key,
        "planets": [p for p in expected if p],
        "unknown": [p for p in expected if not p],
        "source": SOURCE_KP,
        "confidence": "high" if key == "primary" else "low",
    }


def ruling_planet_mismatch(chart: dict, scheme: str = "primary") -> dict:
    """Compare reported ruling planets with the KP judgment-time set."""
    expected = expected_ruling_planets(chart, scheme)
    reported = sorted({_name(p) for p in chart.get("ruling_planets") or []})
    wanted = sorted(set(expected["planets"]))
    missing = [p for p in wanted if p not in reported]
    extra = [p for p in reported if p not in wanted]
    return {
        "status": "ok" if not missing and not extra else "mismatch",
        "reported": reported,
        "expected": wanted,
        "missing": missing,
        "extra": extra,
        "unknown_expected": expected["unknown"],
        "detail": expected,
        "source": SOURCE_KP,
        "confidence": expected["confidence"],
        "caveat": CAVEAT
        + " Ruling planets corroborate timing only; they do not decide a natal verdict.",
    }


def _shadbala_value(chart: dict, name: str) -> float | None:
    planet = _by_name(chart).get(name) or {}
    value = planet.get("shadbala_rupas")
    if value is None:
        value = (chart.get("shadbala") or {}).get(name)
    return float(value) if isinstance(value, (int, float)) else None


def shadbala_defects(chart: dict) -> dict:
    """Total and component shadbala shortfalls against modern engine minima."""
    rows: list[dict] = []
    for name, minimum in SHADBALA_MINIMA.items():
        value = _shadbala_value(chart, name)
        row = {
            "planet": name,
            "minimum_rupas": minimum,
            "rupas": value,
            "below_minimum": None if value is None else value < minimum,
        }
        components = (chart.get("shadbala_components") or {}).get(name) or {}
        if not components:
            components = (_by_name(chart).get(name) or {}).get(
                "shadbala_components"
            ) or {}
        group = (
            "high"
            if name in ("Sun", "Jupiter", "Mercury")
            else "mid"
            if name in ("Moon", "Venus")
            else "low"
        )
        minima = SHADBALA_COMPONENT_MINIMA[group]
        short = []
        for component, floor in minima.items():
            number = components.get(component)
            if isinstance(number, (int, float)) and float(number) < floor:
                short.append(
                    {"component": component, "value": float(number), "minimum": floor}
                )
        row["component_shortfalls"] = short
        rows.append(row)
    return {
        "planets": rows,
        "nodes_excluded": ["Rahu", "Ketu"],
        "source": SOURCE_MODERN,
        "confidence": "medium",
        "caveat": CAVEAT
        + " Shadbala is force, not benevolence; nodes have no six-fold score.",
    }


def arudha_lagna_sign(chart: dict) -> str | None:
    """AL by lord-distance with the 1st/7th exception rule (whole signs)."""
    raw = chart.get("arudha_lagna") or (chart.get("arudha_padas") or {}).get("A1")
    if raw:
        return _name(raw)
    lagna = _lagna(chart)
    lord = LORDS.get(lagna)
    planet = _by_name(chart).get(lord)
    if not planet or not planet.get("sign"):
        return None
    lord_sign = _name(planet["sign"])
    distance = ((_index(lord_sign) - _index(lagna)) % 12) + 1
    raw_index = (_index(lord_sign) + distance - 1) % 12
    house = ((raw_index - _index(lagna)) % 12) + 1
    if house == 1:
        house = 10
    elif house == 7:
        house = 4
    return SIGNS[(_index(lagna) + house - 1) % 12]


def arudha_defects(chart: dict, orb: float = 10.0) -> dict:
    """Modern/Jaimini AL affliction flags, isolated from KP cusp rules."""
    sign = arudha_lagna_sign(chart)
    if not sign:
        return {
            "present": False,
            "flags": [],
            "source": SOURCE_JAIMINI,
            "confidence": "medium",
            "caveat": CAVEAT,
        }
    lagna = _lagna(chart)
    number = _house_of(sign, lagna)
    lord = LORDS.get(sign)
    lord_planet = _by_name(chart).get(lord)
    lord_sign = (
        _name(lord_planet.get("sign"))
        if lord_planet and lord_planet.get("sign")
        else None
    )
    lord_house = _house_of(lord_sign, lagna) if lord_sign else None
    lord_al_house = _house_of(lord_sign, sign) if lord_sign else None
    flags: list[str] = []
    if number not in ALLOWED_AL_HOUSES:
        flags.append("impossible_al_house")
    if lord_house in (6, 8, 12) or lord_al_house in (6, 8, 12):
        flags.append("al_lord_in_dusthana")
    if lord_sign and lord_sign == DEBILITATION.get(lord):
        flags.append("al_lord_debilitated")
    if lord and _shadbala_value(chart, lord) is not None:
        minimum = SHADBALA_MINIMA.get(lord)
        if minimum is not None and _shadbala_value(chart, lord) < minimum:
            flags.append("al_lord_below_shadbala")
    if lord_planet and lord_planet.get("sign") and "Sun" in _by_name(chart):
        sun = _by_name(chart)["Sun"]
        if _conjoined(lord_planet, sun, float(orb)):
            flags.append("al_lord_combust")
    at_al = sorted(
        _name(p.get("name"))
        for p in _planets(chart)
        if p.get("sign") and _name(p.get("sign")) == sign
    )
    malefics_at_al = [p for p in at_al if p in MALEFICS]
    if malefics_at_al:
        flags.append("malefic_conjunct_al")
    twelfth = SIGNS[(_index(sign) + 11) % 12]
    drains = sorted(
        _name(p.get("name"))
        for p in _planets(chart)
        if p.get("sign")
        and _name(p.get("sign")) == twelfth
        and _name(p.get("name")) in MALEFICS
    )
    if drains:
        flags.append("malefic_in_12th_from_al")
    return {
        "present": True,
        "sign": sign,
        "house_from_lagna": number,
        "lord": lord,
        "lord_house_from_lagna": lord_house,
        "lord_house_from_al": lord_al_house,
        "malefics_at_al": malefics_at_al,
        "malefics_in_12th_from_al": drains,
        "flags": flags,
        "source": SOURCE_JAIMINI,
        "confidence": "medium",
        "caveat": CAVEAT
        + " Arudha Lagna is Jaimini, not KP; it is kept separate here.",
    }


def _karaka_degree(planet: dict, name: str, include_rahu: bool) -> float:
    degree = _longitude(planet) % 30.0
    if name == "Rahu" and include_rahu:
        return 30.0 - degree
    return degree


def chara_karakas(chart: dict, scheme: str = "8") -> list[dict]:
    """Rank chara karakas by within-sign degree, high to low."""
    key = str(scheme).strip()
    if key not in ("7", "8"):
        raise ValueError(f"Unknown chara-karaka scheme: {scheme!r}")
    include_rahu = key == "8"
    roles = KARAKA_ROLES_8 if include_rahu else KARAKA_ROLES_7
    pool = [
        p
        for p in _planets(chart)
        if _name(p.get("name")) in VISIBLE
        or (include_rahu and _name(p.get("name")) == "Rahu")
    ]
    ranked = sorted(
        pool,
        key=lambda p: (
            -_karaka_degree(p, _name(p.get("name")), include_rahu),
            _name(p.get("name")),
        ),
    )
    return [
        {
            "role": role,
            "planet": _name(p.get("name")),
            "degree": round(_karaka_degree(p, _name(p.get("name")), include_rahu), 4),
        }
        for role, p in zip(roles, ranked)
    ]


def chara_karaka_defects(chart: dict, scheme: str = "8", orb: float = 10.0) -> dict:
    """Affliction flags for the ranked karakas; no event or lifespan claim."""
    ranking = chara_karakas(chart, scheme)
    lagna = _lagna(chart)
    by_name = _by_name(chart)
    defects: list[dict] = []
    for row in ranking:
        name = row["planet"]
        planet = by_name.get(name) or {}
        sign = _name(planet.get("sign")) if planet.get("sign") else None
        flags: list[str] = []
        if sign and sign == DEBILITATION.get(name):
            flags.append("debilitated")
        sun = by_name.get("Sun")
        if (
            name != "Sun"
            and name not in NODES
            and sign
            and sun
            and sun.get("sign")
            and _conjoined(planet, sun, orb)
        ):
            flags.append("combust")
        if sign and _house_of(sign, lagna) in (6, 8, 12):
            flags.append("in_dusthana")
        value = _shadbala_value(chart, name)
        minimum = SHADBALA_MINIMA.get(name)
        if value is not None and minimum is not None and value < minimum:
            flags.append("below_shadbala")
        if sign:
            for other in _planets(chart):
                other_name = _name(other.get("name"))
                if other_name == name or other_name in NODES:
                    continue
                if other_name in MALEFICS and (
                    _conjoined(planet, other, orb) or _aspects(other, sign)
                ):
                    flags.append("malefic_association")
                    break
        defects.append({**row, "sign": sign, "flags": sorted(set(flags))})
    return {
        "scheme": str(scheme),
        "ranked": ranking,
        "defects": defects,
        "source": SOURCE_JAIMINI,
        "confidence": "low",
        "caveat": CAVEAT
        + " Chara Karakas are Jaimini, not KP; seven- and eight-planet schemes are not mixed.",
    }


def detect_all_kp_modern_defects(chart: dict) -> dict:
    """All KP/modern screens in one plain-data result."""
    scheme = str(chart.get("chara_karaka_scheme") or "8")
    rp_scheme = str(chart.get("ruling_planet_scheme") or "primary")
    return {
        "system": "KP / modern",
        "caveat": CAVEAT,
        "cusp_adverse": detect_cusp_adverse_patterns(chart),
        "node_signification": [
            node_signification(chart, n)
            for n in ("Rahu", "Ketu")
            if _name(n) in _by_name(chart)
        ],
        "node_defects": detect_node_signification_defects(chart),
        "ruling_planets": ruling_planet_mismatch(chart, rp_scheme),
        "shadbala": shadbala_defects(chart),
        "arudha": arudha_defects(chart),
        "chara_karaka": chara_karaka_defects(chart, scheme),
    }
