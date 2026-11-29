"""Tajika / Varshaphal configurations from Hayanaratna, chapter 3.

ANNUAL CHARTS ONLY. Nothing in this module is a natal-yoga rule and nothing
here is wired into the natal engine. Input is an annual chart dict:

    {
      "chart_type": "annual",           # optional; "natal" is rejected
      "houses": [{"sign": ...}, ...],   # annual houses, house 1 first
      "ascendant_sign": ...,            # optional when houses present
      "planets": [{"name": ..., "sidereal_longitude": ..., ...}, ...],
      "karya_house": 10,                # optional; defaults to 10
      "karya_lord": "Saturn",           # optional override
      "lagna_lord": "Mercury",          # optional override
    }

Planets may supply ``daily_speed`` (signed), ``retrograde``,
``heliacally_set``, ``navamsa_sign`` and ``dignity``. Missing optional data
never produces a positive result: it yields ``source_data_missing``.

No death, event or outcome predictions are emitted; results are pattern flags
with provenance, e.g. ``source: Hayanaratna ch.3.3``.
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

#: Hayanaratna ch.3.1 - orbs of light (degrees), Tejahsimha DA 8.9.
LIGHT_ORBS = {
    "Sun": 15.0,
    "Moon": 12.0,
    "Mars": 8.0,
    "Mercury": 7.0,
    "Venus": 7.0,
    "Jupiter": 9.0,
    "Saturn": 9.0,
    "Rahu": 12.0,
    "Ketu": 12.0,  # Prasnavaisnava, noted as secondary
}

#: Mean daily motion, used only when a chart omits ``daily_speed``.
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
TRIPLICITY = {
    "Sun": {"Aries", "Leo", "Sagittarius"},
    "Mars": {"Aries", "Leo", "Sagittarius"},
    "Jupiter": {"Aries", "Leo", "Sagittarius"},
    "Venus": {"Taurus", "Virgo", "Capricorn", "Gemini", "Libra", "Aquarius"},
    "Mercury": {"Taurus", "Virgo", "Capricorn", "Gemini", "Libra", "Aquarius"},
    "Saturn": {"Taurus", "Virgo", "Capricorn", "Gemini", "Libra", "Aquarius"},
    "Moon": {"Cancer", "Scorpio", "Pisces"},
}
BENEFICS = {"Jupiter", "Venus"}
MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}

# Tajika aspects: same sign, sextile, square, trine, opposition (ch.2.1).
ASPECT_TARGET = {0: 0, 2: 60, 3: 90, 4: 120, 6: 180}
ASPECT_NAME = {
    0: "conjunction",
    2: "sextile",
    3: "square",
    4: "trine",
    6: "opposition",
}
PERFECTED = 0.5 / 60.0  # half a minute of arc, TYS 6.7

S = {
    1: "Hayanaratna ch.3.1",
    2: "Hayanaratna ch.3.2",
    3: "Hayanaratna ch.3.3",
    4: "Hayanaratna ch.3.4",
    5: "Hayanaratna ch.3.5",
    6: "Hayanaratna ch.3.6",
    7: "Hayanaratna ch.3.7",
    8: "Hayanaratna ch.3.8",
    9: "Hayanaratna ch.3.9",
    10: "Hayanaratna ch.3.10",
    11: "Hayanaratna ch.3.11",
    12: "Hayanaratna ch.3.12",
    13: "Hayanaratna ch.3.13",
    14: "Hayanaratna ch.3.14",
    15: "Hayanaratna ch.3.15",
    16: "Hayanaratna ch.3.16",
}


def _tag(label: str, section: int) -> str:
    return f"{label} (source: {S[section]})"


def _result(name: str, section: int, **fields) -> dict:
    out = {
        "name": name,
        "label": _tag(name, section),
        "source": S[section],
        "present": False,
    }
    out.update(fields)
    return out


def _require_annual(chart: dict) -> None:
    kind = str(chart.get("chart_type", "annual")).lower()
    if kind in ("natal", "birth", "d1", "d9", "janma"):
        raise ValueError("Tajika configurations require an annual chart")


def _idx(sign: str) -> int:
    return SIGNS.index(sign)


def _sign(p: dict) -> str:
    if p.get("sign") in SIGNS:
        return p["sign"]
    return SIGNS[int(float(p.get("sidereal_longitude", 0.0)) / 30) % 12]


def _lon(p: dict) -> float:
    return float(p.get("sidereal_longitude", 0.0)) % 360.0


def _degree(p: dict) -> float:
    return _lon(p) % 30.0


def _speed(p: dict) -> float:
    if isinstance(p.get("daily_speed"), (int, float)):
        return float(p["daily_speed"])
    value = MEAN_SPEED.get(p["name"], 0.0)
    return -value if p.get("retrograde") else value


def _lagna_idx(chart: dict) -> int:
    houses = chart.get("houses") or []
    if houses and houses[0].get("sign") in SIGNS:
        return _idx(houses[0]["sign"])
    return _idx(chart.get("ascendant_sign", "Aries"))


def _house_of(p: dict, lagna_idx: int) -> int:
    return ((_idx(_sign(p)) - lagna_idx) % 12) + 1


def _by_name(chart: dict) -> dict:
    return {p["name"]: p for p in chart.get("planets", [])}


def _lord_of_house(chart: dict, house: int) -> str:
    sign = SIGNS[(_lagna_idx(chart) + house - 1) % 12]
    return SIGN_RULERS[sign]


def _pair_lords(chart: dict) -> tuple:
    """Annual ascendant lord and karya lord (default karya house 10)."""
    lagna_lord = chart.get("lagna_lord") or _lord_of_house(chart, 1)
    karya_house = int(chart.get("karya_house", 10))
    karya_lord = chart.get("karya_lord") or _lord_of_house(chart, karya_house)
    by_name = _by_name(chart)
    return by_name.get(lagna_lord), by_name.get(karya_lord), karya_house


def _sign_distance(a: dict, b: dict) -> int:
    x, y = _idx(_sign(a)), _idx(_sign(b))
    forward = (y - x) % 12
    return min(forward, 12 - forward)


def aspect_kind(a: dict, b: dict) -> str | None:
    return ASPECT_NAME.get(_sign_distance(a, b))


def aspect_phase(fast: dict, slow: dict) -> dict | None:
    """Signed gap to the exact aspect; positive means fast is behind.

    Sextile/square/trine/opposition are read by sign (ch.2.1); the gap is
    measured in degrees against the exact aspect angle.
    """
    distance = _sign_distance(fast, slow)
    if distance not in ASPECT_TARGET:
        return None
    signed_sep = ((_lon(slow) - _lon(fast) + 180.0) % 360.0) - 180.0
    target = ASPECT_TARGET[distance]
    if signed_sep < 0.0:
        target = -target
    delta = signed_sep - target
    return {
        "kind": ASPECT_NAME[distance],
        "signed_separation": round(signed_sep, 4),
        "delta": round(delta, 4),
        "gap": round(abs(delta), 4),
    }


def _ordered(a: dict, b: dict) -> tuple:
    return (a, b) if abs(_speed(a)) >= abs(_speed(b)) else (b, a)


def application(fast: dict, slow: dict) -> dict | None:
    """Ongoing / perfected / future application inside the faster orb."""
    phase = aspect_phase(fast, slow)
    orb = LIGHT_ORBS.get(fast["name"], 7.0)
    if phase is None:
        deg = _degree(fast)
        sep = ((_lon(slow) - _lon(fast) + 180.0) % 360.0) - 180.0
        if _sign_distance(fast, slow) == 1 and deg >= 27.0 and 0.0 < sep <= orb:
            return {
                "status": "future",
                "kind": "next sign",
                "gap": round(sep, 4),
                "orb": orb,
                "delta": round(sep, 4),
            }
        return None
    delta = phase["delta"]
    if phase["gap"] > orb:
        return None
    if 0.0 <= delta <= PERFECTED:
        status = "perfected"
    elif delta >= -1.0 or delta > PERFECTED:
        status = "ongoing"
    else:
        status = "separating"
    return {
        "status": status,
        "kind": phase["kind"],
        "gap": phase["gap"],
        "orb": orb,
        "delta": delta,
    }


def _dignity(p: dict) -> str:
    sign = _sign(p)
    if sign == EXALTATION.get(p["name"]):
        return "exaltation"
    if sign in OWN_SIGNS.get(p["name"], ()):
        return "own domicile"
    if sign in TRIPLICITY.get(p["name"], set()):
        return "triplicity"
    if sign == DEBILITATION.get(p["name"]):
        return "fall"
    if SIGN_RULERS[sign] in MALEFICS:
        return "enemy domicile"
    return "no dignity"


def _kambula_class(p: dict) -> str:
    if p.get("dignity"):
        return str(p["dignity"])
    if p.get("navamsa_sign") in SIGNS:
        return "middling (ninth-part)"
    dignity = _dignity(p)
    if dignity in ("exaltation", "own domicile"):
        return "superior"
    if dignity in ("fall", "enemy domicile"):
        return "inferior"
    return "middling (decan/term)"


def _malefic_overcome(chart: dict, p: dict) -> str | None:
    for other in chart.get("planets", []):
        if other["name"] in MALEFICS and other["name"] != p["name"]:
            if aspect_kind(p, other) or _sign(p) == _sign(other):
                return other["name"]
    return None


def _enemy_aspect(fast: dict, slow: dict) -> bool:
    """Manau: square / opposition / ksut (eighth) aspect, ch.3.7."""
    distance = _sign_distance(fast, slow)
    if distance not in (3, 6, 7):
        return False
    gap = aspect_phase(fast, slow)
    return bool(gap and gap["gap"] <= LIGHT_ORBS.get(fast["name"], 7.0))


def ikkavala(chart: dict) -> dict:
    _require_annual(chart)
    houses = [_house_of(p, _lagna_idx(chart)) for p in chart.get("planets", [])]
    if not houses:
        return _result("Ikkavala", 2, source_data_missing=True)
    angles = {1, 4, 7, 10}
    succedent = {2, 5, 8, 11}
    cadent = {3, 6, 9, 12}
    primary = all(h in angles | succedent for h in houses)
    yadava = any(
        aspect_kind(a, b) in ("square", "trine", "opposition", "conjunction")
        for i, a in enumerate(chart["planets"])
        for b in chart["planets"][i + 1 :]
        if _house_of(a, _lagna_idx(chart)) in angles
        and _house_of(b, _lagna_idx(chart)) in angles
    )
    return _result(
        "Ikkavala",
        2,
        present=primary or yadava,
        primary=primary,
        yadava_variant=yadava,
        houses=houses,
        note=_tag("Samjnatantra 2.17; Yadava TYS 6.5 variant", 2),
    )


def induvara(chart: dict) -> dict:
    _require_annual(chart)
    houses = [_house_of(p, _lagna_idx(chart)) for p in chart.get("planets", [])]
    if not houses:
        return _result("Induvara", 2, source_data_missing=True)
    cadent = {3, 6, 9, 12}
    angles = {1, 4, 7, 10}
    primary = all(h in cadent for h in houses)
    yadava = any(
        aspect_kind(a, b) == "opposition"
        and {_house_of(a, _lagna_idx(chart)), _house_of(b, _lagna_idx(chart))} & angles
        and {_house_of(a, _lagna_idx(chart)), _house_of(b, _lagna_idx(chart))} & cadent
        for i, a in enumerate(chart["planets"])
        for b in chart["planets"][i + 1 :]
    )
    return _result(
        "Induvara",
        2,
        present=primary or yadava,
        primary=primary,
        yadava_variant=yadava,
        houses=houses,
        note=_tag("Samjnatantra 2.17; Yadava TYS 6.5 variant", 2),
    )


def itthasala(chart: dict, first: str, second: str) -> dict:
    _require_annual(chart)
    by_name = _by_name(chart)
    a, b = by_name.get(first), by_name.get(second)
    if not a or not b:
        return _result("Itthasala", 3, source_data_missing=True, pair=[first, second])
    fast, slow = _ordered(a, b)
    app = application(fast, slow)
    present = bool(app and app["status"] in ("ongoing", "perfected", "future"))
    return _result(
        "Itthasala",
        3,
        present=present,
        pair=[first, second],
        faster=fast["name"],
        slower=slow["name"],
        application=app,
        three_forms=_tag("ongoing / perfected / future", 3),
    )


def isarapha(chart: dict, first: str, second: str) -> dict:
    _require_annual(chart)
    by_name = _by_name(chart)
    a, b = by_name.get(first), by_name.get(second)
    if not a or not b:
        return _result("Isarapha", 4, source_data_missing=True, pair=[first, second])
    fast, slow = _ordered(a, b)
    lead = ((_lon(fast) - _lon(slow) + 180.0) % 360.0) - 180.0
    orb = LIGHT_ORBS.get(fast["name"], 7.0)
    status = (
        "isarapha"
        if 1.0 <= lead < 12.0
        else "musaripha (twelve degrees reached)"
        if lead >= 12.0
        else None
    )
    strength = None
    if status == "isarapha" and orb:
        strength = round(lead * 20.0 / orb, 2)
    benefic = fast["name"] in BENEFICS or slow["name"] in BENEFICS
    return _result(
        "Isarapha",
        4,
        present=status is not None,
        pair=[first, second],
        faster=fast["name"],
        slower=slow["name"],
        lead_degrees=round(lead, 4),
        status=status,
        twenty_point_strength=strength,
        benefic_modifier=benefic,
        note=_tag("1 degree separation; 12 degrees -> good; 20-point strength", 4),
    )


def nakta(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, karya_house = _pair_lords(chart)
    if not lagna_lord or not karya_lord:
        return _result("Nakta", 5, source_data_missing=True)
    if aspect_kind(lagna_lord, karya_lord) is not None:
        return _result(
            "Nakta", 5, present=False, reason="lords already aspect each other"
        )
    carriers = []
    for p in chart.get("planets", []):
        if p["name"] in (lagna_lord["name"], karya_lord["name"]):
            continue
        if abs(_speed(p)) <= max(abs(_speed(lagna_lord)), abs(_speed(karya_lord))):
            continue
        if application(p, lagna_lord) and application(p, karya_lord):
            carriers.append(p["name"])
    return _result(
        "Nakta",
        5,
        present=bool(carriers),
        pair=[lagna_lord["name"], karya_lord["name"]],
        karya_house=karya_house,
        light_carriers=carriers,
    )


def yamaya(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, karya_house = _pair_lords(chart)
    if not lagna_lord or not karya_lord:
        return _result("Yamaya", 6, source_data_missing=True)
    if aspect_kind(lagna_lord, karya_lord) is not None:
        return _result(
            "Yamaya", 6, present=False, reason="pair is not devoid of mutual aspect"
        )
    collectors = []
    for p in chart.get("planets", []):
        if p["name"] in (lagna_lord["name"], karya_lord["name"]):
            continue
        if abs(_speed(p)) >= max(abs(_speed(lagna_lord)), abs(_speed(karya_lord))):
            continue
        if application(p, lagna_lord) and application(p, karya_lord):
            collectors.append(p["name"])
    return _result(
        "Yamaya",
        6,
        present=bool(collectors),
        pair=[lagna_lord["name"], karya_lord["name"]],
        karya_house=karya_house,
        light_collectors=collectors,
    )


def manau(chart: dict, first: str, second: str) -> dict:
    _require_annual(chart)
    by_name = _by_name(chart)
    a, b = by_name.get(first), by_name.get(second)
    if not a or not b:
        return _result("Manau", 7, source_data_missing=True, pair=[first, second])
    fast, slow = _ordered(a, b)
    _, _, karya_house = _pair_lords(chart)
    blockers = []
    for name in ("Mars", "Saturn"):
        p = by_name.get(name)
        if not p:
            continue
        if _enemy_aspect(p, fast) or _house_of(p, _lagna_idx(chart)) == karya_house:
            blockers.append(name)
    return _result(
        "Manau",
        7,
        present=bool(blockers),
        pair=[first, second],
        faster=fast["name"],
        slower=slow["name"],
        malefics=blockers,
        note=_tag("Mars/Saturn enemy aspect (4th/7th/8th) or karya house", 7),
    )


def kambula(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, karya_house = _pair_lords(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna_lord or not karya_lord or not moon:
        return _result("Kambula", 8, source_data_missing=True)
    if not application(*_ordered(lagna_lord, karya_lord)):
        return _result(
            "Kambula", 8, present=False, reason="no application between the two lords"
        )
    touched = [
        p["name"] for p in (lagna_lord, karya_lord) if application(*_ordered(moon, p))
    ]
    if not touched:
        return _result(
            "Kambula", 8, present=False, reason="Moon does not apply to either lord"
        )
    fast, slow = _ordered(lagna_lord, karya_lord)
    return _result(
        "Kambula",
        8,
        present=True,
        pair=[lagna_lord["name"], karya_lord["name"]],
        karya_house=karya_house,
        moon_applies_to=touched,
        classes={p["name"]: _kambula_class(p) for p in (lagna_lord, karya_lord)},
    )


def gairikambula(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, _ = _pair_lords(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna_lord or not karya_lord or not moon:
        return _result("Gairikambula", 9, source_data_missing=True)
    if any(aspect_kind(p, moon) for p in (lagna_lord, karya_lord)):
        return _result(
            "Gairikambula", 9, present=False, reason="Moon sign is aspected by a lord"
        )
    targets = []
    for p in chart.get("planets", []):
        if p["name"] in ("Moon", lagna_lord["name"], karya_lord["name"]):
            continue
        if (
            _sign(moon) == _sign(p)
            and _sign(moon) in (EXALTATION.get(p["name"]),)
            or _sign(moon) in OWN_SIGNS.get(p["name"], ())
        ):
            app = application(*_ordered(moon, p))
            targets.append(
                {
                    "planet": p["name"],
                    "application": bool(app),
                    "domicile_or_exaltation": True,
                }
            )
    return _result(
        "Gairikambula",
        9,
        present=any(t["application"] for t in targets),
        moon_sign=_sign(moon),
        targets=targets,
        note=_tag("equal to Kambula when target is domicile/exaltation", 9),
    )


def khallasara(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, _ = _pair_lords(chart)
    moon = _by_name(chart).get("Moon")
    if not lagna_lord or not karya_lord or not moon:
        return _result("Khallasara", 10, source_data_missing=True)
    aspected = any(aspect_kind(p, moon) for p in (lagna_lord, karya_lord))
    applied = any(application(*_ordered(moon, p)) for p in (lagna_lord, karya_lord))
    joined = any(_sign(moon) == _sign(p) for p in (lagna_lord, karya_lord))
    return _result(
        "Khallasara",
        10,
        present=not aspected and not applied and not joined,
        moon_sign=_sign(moon),
        aspected=aspected,
        applied=applied,
        joined=joined,
    )


def radda(chart: dict, first: str, second: str) -> dict:
    _require_annual(chart)
    by_name = _by_name(chart)
    a, b = by_name.get(first), by_name.get(second)
    if not a or not b:
        return _result("Radda", 11, source_data_missing=True, pair=[first, second])
    fast, slow = _ordered(a, b)
    app = application(fast, slow)
    if not app or app["status"] not in ("ongoing", "perfected"):
        return _result(
            "Radda",
            11,
            present=False,
            pair=[first, second],
            reason="no itthasala to spoil",
        )
    reasons = []
    if fast.get("retrograde"):
        reasons.append("retrograde")
    if fast.get("heliacally_set"):
        reasons.append("heliacally set")
    sun = by_name.get("Sun")
    if sun and abs(_lon(fast) - _lon(sun)) % 360.0 <= LIGHT_ORBS["Sun"]:
        reasons.append("approaching the Sun's rays")
    if _house_of(fast, _lagna_idx(chart)) in (6, 8, 12):
        reasons.append("in 6th/8th/12th")
    malefic = _malefic_overcome(chart, fast)
    if malefic:
        reasons.append(f"overcome by {malefic}")
    return _result(
        "Radda",
        11,
        present=bool(reasons),
        pair=[first, second],
        faster=fast["name"],
        reasons=reasons,
    )


def duhphalikuttha(chart: dict, first: str, second: str) -> dict:
    _require_annual(chart)
    by_name = _by_name(chart)
    a, b = by_name.get(first), by_name.get(second)
    if not a or not b:
        return _result(
            "Duhphalikuttha", 12, source_data_missing=True, pair=[first, second]
        )
    fast, slow = _ordered(a, b)
    app = application(fast, slow)
    slow_dignified = _dignity(slow) in ("exaltation", "own domicile", "triplicity")
    swift_bare = _dignity(fast) == "no dignity"
    return _result(
        "Duhphalikuttha",
        12,
        present=bool(app and slow_dignified and swift_bare),
        pair=[first, second],
        faster=fast["name"],
        slower=slow["name"],
        application=bool(app),
        slower_dignity=_dignity(slow),
        faster_dignity=_dignity(fast),
    )


def dutthotthadabira(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, karya_house = _pair_lords(chart)
    if not lagna_lord or not karya_lord:
        return _result("Dutthotthadabira", 13, source_data_missing=True)
    pair_app = application(*_ordered(lagna_lord, karya_lord))
    pair_weak = (
        _dignity(lagna_lord) == "no dignity" or _dignity(karya_lord) == "no dignity"
    )
    helpers = []
    for p in chart.get("planets", []):
        if p["name"] in (lagna_lord["name"], karya_lord["name"]):
            continue
        if _dignity(p) in ("exaltation", "own domicile", "triplicity"):
            for lord in (lagna_lord, karya_lord):
                if application(*_ordered(p, lord)):
                    helpers.append(
                        {
                            "helper": p["name"],
                            "lord": lord["name"],
                            "mode": "dignified helper applies",
                        }
                    )
    return _result(
        "Dutthotthadabira",
        13,
        present=bool(pair_app and pair_weak and helpers),
        pair=[lagna_lord["name"], karya_lord["name"]],
        karya_house=karya_house,
        helpers=helpers,
    )


def tambira(chart: dict) -> dict:
    _require_annual(chart)
    lagna_lord, karya_lord, karya_house = _pair_lords(chart)
    if not lagna_lord or not karya_lord:
        return _result("Tambira", 14, source_data_missing=True)
    if application(*_ordered(lagna_lord, karya_lord)):
        return _result(
            "Tambira", 14, present=False, reason="lords already form a configuration"
        )
    givers = []
    for lord in (lagna_lord, karya_lord):
        if _degree(lord) < 27.0:
            continue
        for p in chart.get("planets", []):
            if p["name"] == lord["name"]:
                continue
            if (
                _idx(_sign(p)) == (_idx(_sign(lord)) + 1) % 12
                and _dignity(p) != "no dignity"
                and application(*_ordered(lord, p))
            ):
                givers.append({"from": lord["name"], "to": p["name"]})
    return _result(
        "Tambira",
        14,
        present=bool(givers),
        pair=[lagna_lord["name"], karya_lord["name"]],
        karya_house=karya_house,
        givers=givers,
        note=_tag("end-of-sign threshold 27 degrees (reading aid)", 14),
    )


def kuttha(chart: dict, planet_name: str) -> dict:
    _require_annual(chart)
    p = _by_name(chart).get(planet_name)
    if not p:
        return _result("Kuttha", 15, source_data_missing=True, planet=planet_name)
    lagna_idx = _lagna_idx(chart)
    house = _house_of(p, lagna_idx)
    by_name = _by_name(chart)
    asc = {
        "sign": SIGNS[lagna_idx],
        "name": "Ascendant",
        "sidereal_longitude": lagna_idx * 30.0,
    }
    aspects_asc = bool(aspect_kind(p, asc) or _sign(p) == asc["sign"])
    with_benefic = any(
        other["name"] in BENEFICS and aspect_kind(p, other)
        for other in chart.get("planets", [])
    )
    with_malefic = _malefic_overcome(chart, p)
    missing = [
        key for key in ("heliacally_risen", "direct", "strong_by_time") if key not in p
    ]
    reasons = []
    if house not in (1, 4, 7, 10):
        reasons.append("not in an angle")
    if _dignity(p) not in ("exaltation", "own domicile", "triplicity"):
        reasons.append("no zodiacal dignity")
    if not aspects_asc:
        reasons.append("no aspect on the ascendant")
    if not with_benefic:
        reasons.append("no benefic company")
    if with_malefic:
        reasons.append(f"with/aspected by {with_malefic}")
    present = (
        not reasons
        and not missing
        and all(p.get(k) for k in ("heliacally_risen", "direct", "strong_by_time"))
    )
    return _result(
        "Kuttha",
        15,
        present=present,
        planet=planet_name,
        house=house,
        reasons=reasons,
        source_data_missing=bool(missing),
        missing_fields=missing,
    )


def duruhpha(chart: dict, planet_name: str) -> dict:
    _require_annual(chart)
    p = _by_name(chart).get(planet_name)
    if not p:
        return _result("Duruhpha", 16, source_data_missing=True, planet=planet_name)
    reasons = []
    if p.get("heliacally_set"):
        reasons.append("heliacally set")
    if p.get("retrograde"):
        reasons.append("retrograde")
    malefic = _malefic_overcome(chart, p)
    if malefic:
        reasons.append(f"with/aspected by {malefic}")
    house = _house_of(p, _lagna_idx(chart))
    if house in (6, 8, 12):
        reasons.append(f"in the {house}th house")
    own = OWN_SIGNS.get(planet_name, ())
    if any(SIGNS[(_idx(_sign(p)) + 6) % 12] == s for s in own):
        reasons.append("seventh from its domicile")
    sun = _by_name(chart).get("Sun")
    if planet_name == "Moon":
        if sun and _house_of(p, _idx(_sign(sun))) == 12:
            reasons.append("twelfth from the Sun")
        deg = _degree(p)
        if (_sign(p) == "Libra" and deg >= 15.0) or (
            _sign(p) == "Scorpio" and deg < 15.0
        ):
            reasons.append("latter Libra / former Scorpio")
        if str(chart.get("moon_phase", "")).lower() == "waning":
            reasons.append("waning Moon")
        if deg >= 27.0:
            reasons.append("end of a sign")
        for name in ("Mars", "Saturn"):
            other = _by_name(chart).get(name)
            if other and _sign_distance(p, other) == 7:
                reasons.append(f"ksut aspect from {name}")
    if p.get("in_rahu_mouth_or_tail"):
        reasons.append("Rahu mouth or tail")
    return _result(
        "Duruhpha",
        16,
        present=bool(reasons),
        planet=planet_name,
        house=house,
        reasons=reasons,
    )


def analyse(chart: dict) -> dict:
    """All ch.3 configurations for one ANNUAL chart, tagged, no predictions."""
    _require_annual(chart)
    by_name = _by_name(chart)
    pair = [by_name.get("Mercury"), by_name.get("Jupiter")]
    pair_names = [p["name"] for p in pair if p]
    return {
        "scope": "annual_only",
        "sources": list(S.values()),
        "ikkavala": ikkavala(chart),
        "induvara": induvara(chart),
        "itthasala": itthasala(chart, *pair_names)
        if len(pair_names) == 2
        else _result("Itthasala", 3, source_data_missing=True),
        "isarapha": isarapha(chart, *pair_names)
        if len(pair_names) == 2
        else _result("Isarapha", 4, source_data_missing=True),
        "nakta": nakta(chart),
        "yamaya": yamaya(chart),
        "manau": manau(chart, *pair_names)
        if len(pair_names) == 2
        else _result("Manau", 7, source_data_missing=True),
        "kambula": kambula(chart),
        "gairikambula": gairikambula(chart),
        "khallasara": khallasara(chart),
        "radda": radda(chart, *pair_names)
        if len(pair_names) == 2
        else _result("Radda", 11, source_data_missing=True),
        "duhphalikuttha": duhphalikuttha(chart, *pair_names)
        if len(pair_names) == 2
        else _result("Duhphalikuttha", 12, source_data_missing=True),
        "dutthotthadabira": dutthotthadabira(chart),
        "tambira": tambira(chart),
        "kuttha": kuttha(chart, "Jupiter"),
        "duruhpha": duruhpha(chart, "Moon"),
    }
