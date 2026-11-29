"""Uttara Kalamrita rules, as data flags with provenance.

Pure, stdlib-only functions over a chart dict:
    {"planets": [...], "houses": [{"sign": ...}, ...], "ascendant_sign": ...}

Nothing here is wired into the main engine. Every emitted label and dict
carries a ``source`` tag so a caller can keep Uttara Kalamrita separate from
BPHS / Phaladeepika / Jataka Parijata rules.
"""

SIGNS = [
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
]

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

EXALTATION = {"Moon": "Taurus"}

BENEFICS = {"Moon", "Mercury", "Venus", "Jupiter"}
MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}
CLASSICAL = {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"}

# Planet friendship used only for the "enemy house" flag and Moon dignity.
FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mercury": {"Sun", "Venus"},
    "Venus": {"Mercury", "Saturn"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Saturn": {"Mercury", "Venus"},
    "Rahu": set(),
    "Ketu": set(),
}
ENEMIES = {
    "Sun": {"Saturn", "Venus"},
    "Moon": set(),
    "Mercury": {"Moon"},
    "Venus": {"Sun", "Moon"},
    "Mars": {"Mercury"},
    "Jupiter": {"Mercury", "Venus"},
    "Saturn": {"Sun", "Moon", "Mars"},
    "Rahu": set(),
    "Ketu": set(),
}

COMBUSTION_ORB = {
    "Moon": 12.0,
    "Mercury": 14.0,
    "Venus": 10.0,
    "Mars": 14.0,
    "Jupiter": 11.0,
    "Saturn": 15.0,
}

MEAN_SPEED = {
    "Sun": 0.9856,
    "Moon": 13.176,
    "Mercury": 4.092,
    "Venus": 1.602,
    "Mars": 0.524,
    "Jupiter": 0.083,
    "Saturn": 0.033,
    "Rahu": 0.053,
    "Ketu": 0.053,
}

SRC_STRICT = "Uttara Kalamrita v.5173-5180"
SRC_RAJA = "Uttara Kalamrita v.3736-3785"
SRC_ADHI = "Uttara Kalamrita v.5470-5495"
SRC_DESTROY = "Uttara Kalamrita v.3608-3704"
SRC_ORB = "Uttara Kalamrita v.5840-5860"
SRC_MOON = "Uttara Kalamrita v.5869-5880"


def _tag(label: str, source: str) -> str:
    return f"{label} (source: {source})"


def _idx(sign: str) -> int:
    return SIGNS.index(sign)


def _sign(p: dict) -> str:
    if p.get("sign") in SIGNS:
        return p["sign"]
    return SIGNS[int(float(p.get("sidereal_longitude", 0.0)) / 30) % 12]


def _lon(p: dict) -> float:
    return float(p.get("sidereal_longitude", 0.0)) % 360.0


def _lagna_sign(chart: dict) -> str:
    houses = chart.get("houses") or []
    if houses and houses[0].get("sign") in SIGNS:
        return houses[0]["sign"]
    return chart.get("ascendant_sign", "Aries")


def _house_of(p: dict, lagna_sign: str) -> int:
    return ((_idx(_sign(p)) - _idx(lagna_sign)) % 12) + 1


def _by_name(chart: dict) -> dict:
    return {p["name"]: p for p in chart.get("planets", [])}


def _lords(chart: dict) -> dict:
    """House number -> ruling planet dict (a planet may rule two houses)."""
    by_name = _by_name(chart)
    lagna = _lagna_sign(chart)
    out = {}
    for n in range(1, 13):
        sign = SIGNS[(_idx(lagna) + n - 1) % 12]
        lord = SIGN_RULERS[sign]
        if lord in by_name:
            out[n] = by_name[lord]
    return out


def _offsets(name: str) -> tuple:
    return {
        "Mars": (4, 7, 8),
        "Jupiter": (5, 7, 9),
        "Saturn": (3, 7, 10),
    }.get(name, (7,))


def _aspects(a: dict, b: dict) -> bool:
    diff = ((_idx(_sign(b)) - _idx(_sign(a))) % 12) + 1
    return diff in _offsets(a["name"])


def _conjoined(a: dict, b: dict) -> bool:
    return _sign(a) == _sign(b)


def _exchanged(a: dict, b: dict) -> bool:
    return _sign(a) in OWN_SIGNS.get(b["name"], ()) and _sign(b) in OWN_SIGNS.get(
        a["name"], ()
    )


def _relation(a: dict, b: dict) -> str | None:
    if _conjoined(a, b):
        return "conjunction"
    if _exchanged(a, b):
        return "mutual exchange"
    if _aspects(a, b) or _aspects(b, a):
        return "mutual aspect"
    return None


def _star_exchange(a: dict, b: dict) -> bool:
    d9_a, d9_b = a.get("navamsa_sign"), b.get("navamsa_sign")
    if d9_a not in SIGNS or d9_b not in SIGNS:
        return False
    return (
        _sign(a) in OWN_SIGNS.get(b["name"], ())
        and _sign(b) in OWN_SIGNS.get(a["name"], ())
        and d9_a == _sign(b)
        and d9_b == _sign(a)
    )


def strict_viparita_raja(chart: dict) -> list:
    """Strict Uttara Kalamrita Viparita Raja Yoga, as data flags.

    A dusthana lord sits in another dusthana; the two lords must be related
    by conjunction, mutual aspect or mutual exchange, and neither may have
    that relation with any other planet. All three dusthana lords involved
    -> stronger variant.
    """
    lords = _lords(chart)
    planets = chart.get("planets", [])
    lagna = _lagna_sign(chart)
    if not lords:
        return []

    def related_only_to_each_other(a: dict, b: dict) -> bool:
        for other in planets:
            if other["name"] in (a["name"], b["name"]):
                continue
            if _relation(a, other) or _relation(b, other):
                return False
        return True

    configs = (
        (8, (6, 12), "Sarala Yoga (strict Viparita)"),
        (6, (8, 12), "Harsha Yoga (strict Viparita)"),
        (12, (6, 8), "Vimala Yoga (strict Viparita)"),
    )
    out = []
    triple = {}
    for lord_house, targets, label in configs:
        lord = lords.get(lord_house)
        if not lord:
            continue
        place = _house_of(lord, lagna)
        if place not in targets:
            continue
        partner = lords.get(place)
        if not partner or partner["name"] == lord["name"]:
            continue
        rel = _relation(lord, partner)
        triple[lord_house] = (lord, place, partner, rel)
        if not rel or not related_only_to_each_other(lord, partner):
            continue
        out.append(
            {
                "name": label,
                "label": _tag(label, SRC_STRICT),
                "source": SRC_STRICT,
                "lord": lord["name"],
                "lord_house": lord_house,
                "occupied_house": place,
                "related_lord": partner["name"],
                "relation": rel,
                "stronger": False,
            }
        )

    if len(triple) == 3:
        members = [triple[n][0]["name"] for n in (6, 8, 12)]
        trio = [triple[n][0] for n in (6, 8, 12)]
        connected = all(any(_relation(a, b) for b in trio if b is not a) for a in trio)
        outsiders_clean = all(
            _relation(p, q) is None
            for p in trio
            for q in planets
            if q["name"] not in members
        )
        if connected and outsiders_clean:
            out.append(
                {
                    "name": "Viparita Raja Yoga (all three dusthana lords)",
                    "label": _tag(
                        "Viparita Raja Yoga (all three dusthana lords; stronger)",
                        SRC_STRICT,
                    ),
                    "source": SRC_STRICT,
                    "lords": members,
                    "relation": "trio connected",
                    "stronger": True,
                }
            )
    return out


def special_raja_yoga(chart: dict) -> dict:
    """9th+10th lord Raja Yoga with the 8th/11th ownership veto."""
    lords = _lords(chart)
    lagna = _lagna_sign(chart)
    by_name = _by_name(chart)
    lord9, lord10 = lords.get(9), lords.get(10)
    result = {
        "name": "Special Raja Yoga (9th and 10th lords)",
        "label": _tag("Special Raja Yoga (9th and 10th lords)", SRC_RAJA),
        "source": SRC_RAJA,
        "present": False,
        "veto": False,
        "satisfied": [],
        "source_data_missing": False,
    }
    if not lord9 or not lord10:
        result["source_data_missing"] = True
        return result

    veto_lords = {lords.get(8, {}).get("name"), lords.get(11, {}).get("name")}
    veto = lord9["name"] in veto_lords or lord10["name"] in veto_lords
    result["veto"] = bool(veto)

    checks = []

    def add(key: str, ok: bool) -> None:
        if ok:
            checks.append(key)

    add(
        "both lords in own signs",
        _sign(lord9) in OWN_SIGNS.get(lord9["name"], ())
        and _sign(lord10) in OWN_SIGNS.get(lord10["name"], ()),
    )
    h9, h10 = _house_of(lord9, lagna), _house_of(lord10, lagna)
    add("together in 9th or 10th", h9 == h10 and h9 in (9, 10))
    add(
        "mutual house exchange",
        _exchanged(lord9, lord10) or _star_exchange(lord9, lord10),
    )
    add("mutual aspect", _aspects(lord9, lord10) or _aspects(lord10, lord9))
    aux = [lords.get(n) for n in (1, 4, 5, 7)]
    add(
        "joins lord of 1st/4th/5th/7th",
        any(p and _conjoined(lord9, p) or p and _conjoined(lord10, p) for p in aux),
    )
    add("both in 1st/4th/5th/7th", h9 in (1, 4, 5, 7) and h10 in (1, 4, 5, 7))

    result["satisfied"] = checks
    result["present"] = bool(checks) and not veto
    result["lords"] = {"9th": lord9["name"], "10th": lord10["name"]}
    result["note"] = _tag("8th/11th ownership veto applied", SRC_RAJA)
    return result


def adhi_yoga(chart: dict) -> dict:
    """Benefics in 6/7/8 from the Moon, with no malefic in those houses."""
    by_name = _by_name(chart)
    moon = by_name.get("Moon")
    lagna = _lagna_sign(chart)
    result = {
        "name": "Adhi Yoga",
        "label": _tag("Adhi Yoga", SRC_ADHI),
        "source": SRC_ADHI,
        "present": False,
        "benefics": [],
        "malefics": [],
        "count": 0,
        "grade": None,
        "source_data_missing": False,
    }
    if not moon:
        result["source_data_missing"] = True
        return result
    mh = _house_of(moon, lagna)
    target = {((mh + k - 2) % 12) + 1 for k in (6, 7, 8)}
    for p in chart.get("planets", []):
        if p["name"] == "Moon":
            continue
        if _house_of(p, lagna) not in target:
            continue
        if p["name"] in BENEFICS:
            result["benefics"].append(p["name"])
        elif p["name"] in MALEFICS:
            result["malefics"].append(p["name"])
    result["count"] = len(result["benefics"])
    result["grade"] = {1: "leader", 2: "minister"}.get(
        result["count"], "eminent" if result["count"] >= 3 else None
    )
    result["present"] = result["count"] > 0 and not result["malefics"]
    result["note"] = _tag("no-malefic clause; Srutakirti 1/2/3 counting", SRC_ADHI)
    return result


def _sep(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _is_retro(p: dict) -> bool:
    return bool(p.get("retrograde", False))


def yoga_destruction_causes(chart: dict) -> dict:
    """Data flags for Uttara Kalamrita yoga-breaking causes.

    No forecasts: callers decide what to do with each flag.
    """
    planets = chart.get("planets", [])
    by_name = _by_name(chart)
    lagna = _lagna_sign(chart)
    lords = _lords(chart)
    out = {
        "source": SRC_DESTROY,
        "debilitation": [],
        "planetary_war": [],
        "enemy_house": [],
        "malefic_association": [],
        "combustion": [],
        "bhava_sandhi": [],
        "low_shadbala": [],
        "dusthana_lords_with_kendra_trikona": [],
    }

    def flag(cause: str, planet: str, detail: str) -> None:
        out[cause].append(
            {
                "cause": cause,
                "planet": planet,
                "detail": detail,
                "source": SRC_DESTROY,
                "label": _tag(f"{cause}: {planet} ({detail})", SRC_DESTROY),
            }
        )

    for p in planets:
        name, sign = p["name"], _sign(p)
        if DEBILITATION.get(name) == sign:
            flag("debilitation", name, f"in {sign}")
        if SIGN_RULERS.get(sign) in ENEMIES.get(name, set()):
            flag("enemy_house", name, f"in enemy sign {sign}")
        lon = _lon(p)
        degree = lon % 30.0
        if degree <= 1.0 or degree >= 29.0:
            flag("bhava_sandhi", name, f"{degree:.2f} degrees in {sign}")

        rupas = p.get("shadbala_rupas", chart.get("shadbala", {}).get(name))
        if isinstance(rupas, (int, float)):
            if rupas < 5.0:
                flag("low_shadbala", name, f"{rupas} rupas (below 5)")
        else:
            flag("low_shadbala", name, "shadbala not supplied")

        if name in COMBUSTION_ORB and by_name.get("Sun"):
            gap = _sep(lon, _lon(by_name["Sun"]))
            if gap <= COMBUSTION_ORB[name]:
                flag("combustion", name, f"{gap:.2f} degrees from Sun")

        for other in planets:
            if other["name"] == name:
                continue
            if (other["name"] in MALEFICS or _is_retro(other)) and _relation(p, other):
                flag("malefic_association", name, f"with/aspected by {other['name']}")
                break
        before = SIGNS[(_idx(sign) - 1) % 12]
        after = SIGNS[(_idx(sign) + 1) % 12]
        signs = {_sign(q) for q in planets}
        if before in signs and after in signs:
            flag("malefic_association", name, "between planets in adjacent signs")

    classic = [p for p in planets if p["name"] in CLASSICAL]
    for i, a in enumerate(classic):
        for b in classic[i + 1 :]:
            if _sign(a) == _sign(b) and _sep(_lon(a), _lon(b)) <= 1.0:
                flag("planetary_war", a["name"], f"within 1 degree of {b['name']}")
                flag("planetary_war", b["name"], f"within 1 degree of {a['name']}")

    dusthana = [lords[n] for n in (6, 8, 12) if n in lords]
    kendra_trikona = [lords[n] for n in (1, 4, 5, 7, 9, 10) if n in lords]
    for a in dusthana:
        for b in kendra_trikona:
            if a["name"] == b["name"]:
                continue
            rel = _relation(a, b)
            if rel:
                flag(
                    "dusthana_lords_with_kendra_trikona",
                    a["name"],
                    f"{rel} with {b['name']}",
                )

    out["causes_present"] = sum(
        len(v) for k, v in out.items() if isinstance(v, list) and k != "low_shadbala"
    )
    return out


def conjunction_orb_grade(planet_a: dict, planet_b: dict) -> dict:
    """12-degree outer orb, full at 1 degree, linear in between.

    ``spoiled`` means the faster planet is 12+ degrees ahead of the slower.
    """
    a_name, b_name = planet_a["name"], planet_b["name"]
    speed_a = MEAN_SPEED.get(a_name, 0.0)
    speed_b = MEAN_SPEED.get(b_name, 0.0)
    fast, slow = (planet_a, planet_b) if speed_a >= speed_b else (planet_b, planet_a)
    gap = _sep(_lon(planet_a), _lon(planet_b))
    forward = (_lon(fast) - _lon(slow)) % 360.0
    fast_ahead = forward if forward <= 180.0 else 0.0
    slow_ahead = 0.0 if forward <= 180.0 else 360.0 - forward
    grade = 0.0 if gap >= 12.0 else round((12.0 - gap) / 11.0, 4)
    grade = min(1.0, max(0.0, grade))
    spoiled = fast_ahead >= 12.0
    status = (
        "spoiled"
        if spoiled
        else "full"
        if gap <= 1.0
        else "applying"
        if slow_ahead > 0.0 and gap < 12.0
        else "separating"
        if fast_ahead > 0.0 and gap < 12.0
        else "outside orb"
    )
    return {
        "name": f"Conjunction orb: {a_name}-{b_name}",
        "label": _tag(f"Conjunction orb: {a_name}-{b_name} ({status})", SRC_ORB),
        "source": SRC_ORB,
        "separation": round(gap, 4),
        "grade": grade if not spoiled else 0.0,
        "status": status,
        "faster": fast["name"],
        "slower": slow["name"],
    }


def moon_application_modifier(chart: dict, planet_a: dict, planet_b: dict) -> dict:
    """Strong Moon applying to one of two yoga planets lifts the result."""
    moon = _by_name(chart).get("Moon")
    lagna = _lagna_sign(chart)
    base = {
        "name": "Moon application modifier",
        "label": _tag("Moon application modifier", SRC_MOON),
        "source": SRC_MOON,
        "applies": False,
        "target": None,
        "strength": None,
        "dignity": None,
        "factor": 1.0,
        "source_data_missing": False,
    }
    if not moon:
        base["source_data_missing"] = True
        return base

    moon_lon = _lon(moon)
    for target in (planet_a, planet_b):
        diff = (_lon(target) - moon_lon) % 360.0
        orb = abs(diff - 180.0)
        if 0.0 < diff < 180.0 and orb <= 12.0:
            base["applies"] = True
            base["target"] = target["name"]
            break
    if not base["applies"]:
        return base

    mh = _house_of(moon, lagna)
    sign = _sign(moon)
    if sign in EXALTATION.values():
        dignity, factor = "exalted", 1.5
    elif sign in OWN_SIGNS.get("Moon", ()):
        dignity, factor = "own", 1.5
    elif SIGN_RULERS.get(sign) in FRIENDS.get("Moon", set()):
        dignity, factor = "friend", 1.25
    else:
        dignity, factor = "neutral", 1.0
    base["dignity"] = dignity
    base["factor"] = factor if mh not in (6, 8, 12) else 1.0
    base["strength"] = (
        "weak" if mh in (6, 8, 12) else "strong" if factor > 1.0 else "average"
    )
    base["house_from_lagna"] = mh
    return base


def analyse(chart: dict) -> dict:
    """All Uttara Kalamrita outputs for one chart, tagged and prediction-free."""
    planets = chart.get("planets", [])
    by_name = _by_name(chart)
    return {
        "sources": [SRC_STRICT, SRC_RAJA, SRC_ADHI, SRC_DESTROY, SRC_ORB, SRC_MOON],
        "strict_viparita_raja": strict_viparita_raja(chart),
        "special_raja_yoga": special_raja_yoga(chart),
        "adhi_yoga": adhi_yoga(chart),
        "yoga_destruction_causes": yoga_destruction_causes(chart),
        "conjunction_orb": [
            conjunction_orb_grade(planets[i], planets[j])
            for i in range(len(planets))
            for j in range(i + 1, len(planets))
        ],
        "moon_application": moon_application_modifier(
            chart,
            by_name.get("Sun", {}),
            by_name.get("Jupiter", {}),
        )
        if by_name.get("Sun") and by_name.get("Jupiter")
        else {
            "label": _tag("Moon application modifier: insufficient planets", SRC_MOON),
            "source": SRC_MOON,
            "source_data_missing": True,
        },
    }
