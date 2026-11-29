"""Pure BPHS-only yoga detectors for whole-sign (D1) charts.

Every emitted string carries its BPHS chapter and verse. Nothing here imports
``astronomy`` or any other module: input is a chart dict with ``planets``,
``houses`` and ``ascendant_sign``, as produced by
``astronomy.compute_chart`` / ``compute_full_chart_v2``.

Scope: high-confidence rules from the Santhanam translation of the Brihat
Parashara Hora Shastra. Rules belonging to Phaladeepika, Jataka Parijata or
modern practice are deliberately absent. No rule emits a death prediction.

Dignity, combustion and enemy-sign gates are needed by BPHS 36.3-4. The
combustion orbs below are conventional values, not exact BPHS degrees; the
source verse names the condition without quantifying it.
"""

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
SIGN_INDEX = {sign: i for i, sign in enumerate(SIGNS)}

RULERS = {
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
MOOLATRIKONA = {
    "Sun": "Leo",
    "Moon": "Taurus",
    "Mercury": "Virgo",
    "Venus": "Libra",
    "Mars": "Aries",
    "Jupiter": "Sagittarius",
    "Saturn": "Aquarius",
}
ENEMIES = {
    "Sun": ("Venus", "Saturn"),
    "Moon": (),
    "Mercury": ("Moon",),
    "Venus": ("Sun", "Moon"),
    "Mars": ("Mercury",),
    "Jupiter": ("Mercury", "Venus"),
    "Saturn": ("Sun",),
}
BENEFICS = ("Jupiter", "Venus", "Mercury", "Moon")
GAIN_BENEFICS = ("Jupiter", "Mercury", "Venus")
MALEFICS = ("Sun", "Mars", "Saturn", "Rahu", "Ketu")
GRAHAS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
KENDRA = (1, 4, 7, 10)
TRIKONA = (5, 9)
MOVABLE = ("Aries", "Cancer", "Libra", "Capricorn")
FIXED = ("Taurus", "Leo", "Scorpio", "Aquarius")
UPACHAYA = (3, 6, 10, 11)
COMBUST_ORB = {
    "Moon": 12.0,
    "Mercury": 14.0,
    "Venus": 10.0,
    "Mars": 14.0,
    "Jupiter": 11.0,
    "Saturn": 15.0,
}
ASPECT_OFFSETS = {"Mars": (4, 7, 8), "Jupiter": (5, 7, 9), "Saturn": (3, 7, 10)}


def _line(yoga, source, detail):
    """Stable, provenance-tagged output line."""
    return "%s (BPHS %s; %s)" % (yoga, source, detail)


def _context(chart):
    """Read-only view of a chart. ``houses`` is whole-sign from house 1."""
    houses = chart.get("houses") or []
    lagna = chart.get("ascendant_sign")
    if not lagna and houses:
        lagna = houses[0].get("sign")
    lagna = lagna or "Aries"
    planets = list(chart.get("planets") or [])
    by_name = {}
    for planet in planets:
        by_name.setdefault(planet.get("name"), planet)
    moon = by_name.get("Moon")
    return {
        "lagna": lagna,
        "planets": planets,
        "by_name": by_name,
        "moon_sign": moon.get("sign") if moon else None,
        "karakas": chart.get("chara_karakas") or {},
    }


def _offset(from_sign, to_sign):
    """1..12: number of signs from ``from_sign`` to ``to_sign``."""
    if not from_sign or not to_sign:
        return None
    return (SIGN_INDEX[to_sign] - SIGN_INDEX[from_sign]) % 12 + 1


def _house_sign(number, lagna):
    return SIGNS[(SIGN_INDEX[lagna] + number - 1) % 12]


def _mutual_kendra(sign_a, sign_b):
    """Whole-sign angular relation, including the same sign."""
    if not sign_a or not sign_b:
        return False
    return (SIGN_INDEX[sign_a] - SIGN_INDEX[sign_b]) % 12 in (0, 3, 6, 9)


def _house_of(planet, lagna):
    return _offset(lagna, planet.get("sign"))


def _occupants(ctx, house_number, base=None, include_nodes=True):
    base = base or ctx["lagna"]
    target = _house_sign(house_number, base)
    out = []
    for planet in ctx["planets"]:
        if not include_nodes and planet.get("name") in ("Rahu", "Ketu"):
            continue
        if planet.get("sign") == target:
            out.append(planet)
    return out


def _is_benefic(planet):
    return planet.get("name") in BENEFICS


def _is_malefic(planet):
    return planet.get("name") in MALEFICS


def _dignity(name, sign):
    if not name or not sign:
        return "Neutral"
    if EXALTATION.get(name) == sign:
        return "Exalted"
    if DEBILITATION.get(name) == sign:
        return "Debilitated"
    if sign in OWN_SIGNS.get(name, ()):
        return "Own Sign"
    if RULERS.get(sign) in ENEMIES.get(name, ()):
        return "Enemy"
    return "Neutral"


def _longitude(planet):
    value = planet.get("sidereal_longitude")
    if value is not None:
        return float(value) % 360.0
    sign = planet.get("sign") or "Aries"
    return (
        SIGN_INDEX[sign] * 30
        + (planet.get("degree") or 0)
        + (planet.get("minute") or 0) / 60.0
    ) % 360.0


def _combust(planet, sun):
    if not sun or planet.get("name") == "Sun":
        return False
    orb = COMBUST_ORB.get(planet.get("name"), 10.0)
    diff = abs(_longitude(planet) - _longitude(sun)) % 360.0
    return min(diff, 360.0 - diff) <= orb


def _aspects_sign(name, sign, target_sign):
    diff = _offset(sign, target_sign)
    if diff is None:
        return False
    return diff in ASPECT_OFFSETS.get(name, (7,))


def _aspects_planet(ctx, a_name, b_name):
    a, b = ctx["by_name"].get(a_name), ctx["by_name"].get(b_name)
    return bool(a and b and _aspects_sign(a_name, a.get("sign"), b.get("sign")))


def _aspects_lagna(ctx, name):
    planet = ctx["by_name"].get(name)
    return bool(planet and _aspects_sign(name, planet.get("sign"), ctx["lagna"]))


def _same_sign(ctx, a_name, b_name):
    a, b = ctx["by_name"].get(a_name), ctx["by_name"].get(b_name)
    return bool(a and b and a.get("sign") == b.get("sign"))


def _exchange(ctx, a_name, b_name):
    a, b = ctx["by_name"].get(a_name), ctx["by_name"].get(b_name)
    if not a or not b:
        return False
    return RULERS.get(a.get("sign")) == b_name and RULERS.get(b.get("sign")) == a_name


def _lord(ctx, house_number):
    return RULERS.get(_house_sign(house_number, ctx["lagna"]))


def _strong(name, ctx):
    """Strength proxy used by BPHS verses that say 'strong'."""
    planet = ctx["by_name"].get(name)
    if not planet:
        return False
    house = _house_of(planet, ctx["lagna"])
    return (
        _dignity(name, planet.get("sign")) in ("Exalted", "Own Sign", "Moolatrikona")
        or house in KENDRA + TRIKONA
    )


def _navamsa_sign(planet):
    sign = planet.get("sign") or "Aries"
    start = SIGN_INDEX[sign]
    part = int(((_longitude(planet) % 30.0) / (30.0 / 9.0)))
    part = min(8, max(0, part))
    base = 0 if start % 2 == 0 else 6  # odd sign from Aries, even sign from Libra
    return SIGNS[(base + part) % 12]


def _benefic_aspect_or_conjunction(ctx, name, include=None):
    """Benefics (other than ``name``) joining or aspecting ``name``."""
    target = ctx["by_name"].get(name)
    if not target:
        return []
    out = []
    for planet in ctx["planets"]:
        pname = planet.get("name")
        if pname == name or pname in ("Rahu", "Ketu") or not _is_benefic(planet):
            continue
        if include is not None and pname not in include:
            continue
        if planet.get("sign") == target.get("sign") or _aspects_sign(
            pname, planet.get("sign"), target.get("sign")
        ):
            out.append(pname)
    return out


def _karaka_planet(ctx, role):
    entry = ctx["karakas"].get(role) or {}
    name = entry.get("planet") if isinstance(entry, dict) else None
    return name if name in ctx["by_name"] else None


# --- BPHS chapter 36 -------------------------------------------------------


def amala_yoga(chart):
    """BPHS 36.5-6: benefic alone in the 10th from Lagna or Moon."""
    ctx = _context(chart)
    out = []
    for label, base in (("Lagna", ctx["lagna"]), ("Moon", ctx["moon_sign"])):
        if not base:
            continue
        tenants = _occupants(ctx, 10, base)
        if len(tenants) == 1 and _is_benefic(tenants[0]):
            out.append(
                _line(
                    "Amala Yoga",
                    "36.5-6",
                    "%s alone in 10th from %s" % (tenants[0]["name"], label),
                )
            )
    return out


def parvatha_yoga(chart):
    """BPHS 36.7-8: benefics in all angles; 7th/8th free of malefics."""
    ctx = _context(chart)
    for house in KENDRA:
        tenants = _occupants(ctx, house)
        if not any(_is_benefic(p) for p in tenants):
            return []
    if any(_is_malefic(p) for h in (7, 8) for p in _occupants(ctx, h)):
        return []
    return [
        _line(
            "Parvatha Yoga",
            "36.7-8",
            "benefics in all angles; 7th and 8th free of malefics",
        )
    ]


def gaja_kesari_yoga(chart):
    """BPHS 36.3-4: strict form with dignity, combustion and enemy gates."""
    ctx = _context(chart)
    jupiter = ctx["by_name"].get("Jupiter")
    if not jupiter:
        return []
    places = []
    jhouse = _house_of(jupiter, ctx["lagna"])
    if jhouse in KENDRA:
        places.append("Lagna")
    if ctx["moon_sign"] and _offset(ctx["moon_sign"], jupiter.get("sign")) in KENDRA:
        places.append("Moon")
    if not places:
        return []
    if (
        _dignity("Jupiter", jupiter.get("sign")) == "Debilitated"
        or _combust(jupiter, ctx["by_name"].get("Sun"))
        or RULERS.get(jupiter.get("sign")) in ENEMIES["Jupiter"]
    ):
        return []
    helpers = _benefic_aspect_or_conjunction(ctx, "Jupiter")
    if not helpers:
        return []
    return [
        _line(
            "Gaja Kesari Yoga",
            "36.3-4",
            "Jupiter in kendra from %s; benefic %s joins/aspects; "
            "not debilitated, combust or in enemy sign"
            % (" or ".join(places), ", ".join(helpers)),
        )
    ]


def kahala_yoga(chart):
    """BPHS 36.9-10: 4th lord / Jupiter mutual angles, or 4th+10th conjunction."""
    ctx = _context(chart)
    out = []
    l4, l10, lagna_lord = _lord(ctx, 4), _lord(ctx, 10), _lord(ctx, 1)
    jupiter = ctx["by_name"].get("Jupiter")
    if l4 and jupiter and lagna_lord and _strong(lagna_lord, ctx):
        if l4 in ctx["by_name"] and _mutual_kendra(
            ctx["by_name"][l4].get("sign"), jupiter.get("sign")
        ):
            out.append(
                _line(
                    "Kahala Yoga",
                    "36.9",
                    "%s (4th lord) and Jupiter in mutual angles; "
                    "%s (Lagna lord) strong" % (l4, lagna_lord),
                )
            )
    if l4 and l10:
        lord = ctx["by_name"].get(l4)
        if (
            lord
            and _dignity(l4, lord.get("sign")) in ("Exalted", "Own Sign")
            and _same_sign(ctx, l4, l10)
        ):
            out.append(
                _line(
                    "Kahala Yoga",
                    "36.10",
                    "%s (4th lord) exalted/own and conjunct %s (10th lord)" % (l4, l10),
                )
            )
    return out


def chamara_yoga(chart):
    """BPHS 36.11-12: exalted Lagna lord in angle + Jupiter aspect, or 2 benefics."""
    ctx = _context(chart)
    out = []
    lagna_lord = _lord(ctx, 1)
    lord = ctx["by_name"].get(lagna_lord)
    if (
        lord
        and _dignity(lagna_lord, lord.get("sign")) == "Exalted"
        and _house_of(lord, ctx["lagna"]) in KENDRA
        and _aspects_planet(ctx, "Jupiter", lagna_lord)
    ):
        out.append(
            _line(
                "Chamara Yoga",
                "36.11",
                "%s (Lagna lord) exalted in angle, aspected by Jupiter" % lagna_lord,
            )
        )
    for house in (1, 9, 10, 7):
        benefics = [p["name"] for p in _occupants(ctx, house) if _is_benefic(p)]
        if len(benefics) >= 2:
            out.append(
                _line(
                    "Chamara Yoga",
                    "36.12",
                    "benefics %s in %dth house" % (", ".join(benefics), house),
                )
            )
    return out


def sankha_yoga(chart):
    """BPHS 36.13-14: 5th/6th lords in mutual angles, or movable-sign pair."""
    ctx = _context(chart)
    out = []
    lagna_lord = _lord(ctx, 1)
    l5, l6, l9, l10 = _lord(ctx, 5), _lord(ctx, 6), _lord(ctx, 9), _lord(ctx, 10)
    if lagna_lord and _strong(lagna_lord, ctx) and l5 and l6:
        if (
            l5 in ctx["by_name"]
            and l6 in ctx["by_name"]
            and _mutual_kendra(
                ctx["by_name"][l5].get("sign"), ctx["by_name"][l6].get("sign")
            )
        ):
            out.append(
                _line(
                    "Sankha Yoga",
                    "36.13",
                    "%s (5th lord) and %s (6th lord) in mutual angles" % (l5, l6),
                )
            )
    a, b = ctx["by_name"].get(lagna_lord), ctx["by_name"].get(l10)
    if (
        a
        and b
        and l9
        and _strong(l9, ctx)
        and a.get("sign") in MOVABLE
        and b.get("sign") in MOVABLE
    ):
        out.append(
            _line(
                "Sankha Yoga",
                "36.14",
                "%s (Lagna lord) and %s (10th lord) in movable signs; "
                "%s (9th lord) strong" % (lagna_lord, l10, l9),
            )
        )
    return out


def bheri_yoga(chart):
    """BPHS 36.15-16: 12/1/2/7 occupied with strong 9th lord, or 3-in-an-angle."""
    ctx = _context(chart)
    out = []
    l9, lagna_lord = _lord(ctx, 9), _lord(ctx, 1)
    if not l9 or not _strong(l9, ctx):
        return out
    if all(_occupants(ctx, h) for h in (12, 1, 2, 7)):
        out.append(
            _line(
                "Bheri Yoga",
                "36.15",
                "12th, Lagna, 2nd and 7th occupied; %s (9th lord) strong" % l9,
            )
        )
    trio = [ctx["by_name"].get(n) for n in ("Venus", "Jupiter", lagna_lord)]
    if all(trio) and len({_house_of(p, ctx["lagna"]) for p in trio}) == 1:
        house = _house_of(trio[0], ctx["lagna"])
        if house in KENDRA:
            out.append(
                _line(
                    "Bheri Yoga",
                    "36.16",
                    "Venus, Jupiter and %s (Lagna lord) in %dth angle"
                    % (lagna_lord, house),
                )
            )
    return out


def mridanga_yoga(chart):
    """BPHS 36.17: strong Lagna lord; other planets angular/trinal or dignified."""
    ctx = _context(chart)
    lagna_lord = _lord(ctx, 1)
    if not lagna_lord or not _strong(lagna_lord, ctx):
        return []
    others = [
        p for p in ctx["planets"] if p.get("name") not in (lagna_lord, "Rahu", "Ketu")
    ]
    if not others:
        return []
    for planet in others:
        name = planet.get("name")
        if _house_of(planet, ctx["lagna"]) not in (1, 4, 5, 7, 9, 10) and _dignity(
            name, planet.get("sign")
        ) not in ("Own Sign", "Exalted"):
            return []
    return [
        _line(
            "Mridanga Yoga",
            "36.17",
            "%s (Lagna lord) strong; other planets angular/trinal or dignified"
            % lagna_lord,
        )
    ]


def srinatha_yoga(chart):
    """BPHS 36.18: 7th lord in 10th, 10th lord exalted, with 9th lord."""
    ctx = _context(chart)
    l7, l9, l10 = _lord(ctx, 7), _lord(ctx, 9), _lord(ctx, 10)
    lord10 = ctx["by_name"].get(l10)
    if (
        l7
        and l9
        and l10
        and lord10
        and _house_of(ctx["by_name"][l7], ctx["lagna"]) == 10
        and _dignity(l10, lord10.get("sign")) == "Exalted"
        and _same_sign(ctx, l10, l9)
    ):
        return [
            _line(
                "Srinatha Yoga",
                "36.18",
                "%s (7th lord) in 10th; %s (10th lord) exalted with %s (9th lord)"
                % (l7, l10, l9),
            )
        ]
    return []


def sarada_yoga(chart):
    """BPHS 36.19-20: 10th lord in 5th + Mercury angular + strong Sun in Leo."""
    ctx = _context(chart)
    out = []
    l10 = _lord(ctx, 10)
    mercury, sun = ctx["by_name"].get("Mercury"), ctx["by_name"].get("Sun")
    if (
        l10
        and l10 in ctx["by_name"]
        and mercury
        and sun
        and _house_of(ctx["by_name"][l10], ctx["lagna"]) == 5
        and _house_of(mercury, ctx["lagna"]) in KENDRA
        and sun.get("sign") == "Leo"
    ):
        out.append(
            _line(
                "Sarada Yoga",
                "36.19",
                "%s (10th lord) in 5th; Mercury in angle; Sun strong in Leo" % l10,
            )
        )
    moon_sign = ctx["moon_sign"]
    mars = ctx["by_name"].get("Mars")
    for name in ("Jupiter", "Mercury"):
        planet = ctx["by_name"].get(name)
        if (
            planet
            and moon_sign
            and mars
            and _offset(moon_sign, planet.get("sign")) in TRIKONA
            and _house_of(mars, ctx["lagna"]) == 11
        ):
            out.append(
                _line(
                    "Sarada Yoga", "36.20", "%s in trine from Moon; Mars in 11th" % name
                )
            )
    return out


def matsya_yoga(chart):
    """BPHS 36.21-22: benefic 9th+Lagna, mixed 5th, malefic 4th+8th."""
    ctx = _context(chart)

    def kind(house):
        tenants = _occupants(ctx, house)
        good = any(_is_benefic(p) for p in tenants)
        bad = any(_is_malefic(p) for p in tenants)
        if good and bad:
            return "mixed"
        if good:
            return "benefic"
        if bad:
            return "malefic"
        return "empty"

    if (
        kind(9) == "benefic"
        and kind(1) == "benefic"
        and kind(5) == "mixed"
        and kind(4) == "malefic"
        and kind(8) == "malefic"
    ):
        return [
            _line(
                "Matsya Yoga",
                "36.21-22",
                "benefics in 9th and Lagna, mixed 5th, malefics in 4th and 8th",
            )
        ]
    return []


def koorma_yoga(chart):
    """BPHS 36.23-24: benefic 5/6/7 in good signs, malefics 3/11, strong Lagna lord."""
    ctx = _context(chart)
    for house in (5, 6, 7):
        tenants = _occupants(ctx, house)
        if not any(_is_benefic(p) for p in tenants):
            return []
        if any(
            _dignity(p.get("name"), p.get("sign")) in ("Enemy", "Debilitated")
            for p in tenants
        ):
            return []
    for house in (3, 11):
        if not any(_is_malefic(p) for p in _occupants(ctx, house)):
            return []
    lagna_lord = _lord(ctx, 1)
    lord = ctx["by_name"].get(lagna_lord)
    if not lord or _dignity(lagna_lord, lord.get("sign")) not in (
        "Own Sign",
        "Exalted",
    ):
        return []
    return [
        _line(
            "Koorma Yoga",
            "36.23-24",
            "benefics in 5th/6th/7th; malefics in 3rd/11th; "
            "%s (Lagna lord) own/exalted" % lagna_lord,
        )
    ]


def khadga_yoga(chart):
    """BPHS 36.25-26: 2nd and 9th lords exchange; Lagna lord angular/trinal."""
    ctx = _context(chart)
    l2, l9, lagna_lord = _lord(ctx, 2), _lord(ctx, 9), _lord(ctx, 1)
    lord = ctx["by_name"].get(lagna_lord)
    if (
        l2
        and l9
        and lagna_lord
        and lord
        and _exchange(ctx, l2, l9)
        and _house_of(lord, ctx["lagna"]) in (1, 4, 5, 7, 9, 10)
    ):
        return [
            _line(
                "Khadga Yoga",
                "36.25-26",
                "%s (2nd lord) and %s (9th lord) exchange signs; "
                "%s (Lagna lord) in kendra/trikona" % (l2, l9, lagna_lord),
            )
        ]
    return []


def kusuma_yoga(chart):
    """BPHS 36.29-30: fixed Lagna, Venus angle, Moon trine+benefic, Saturn 10th."""
    ctx = _context(chart)
    moon = ctx["by_name"].get("Moon")
    venus, saturn = ctx["by_name"].get("Venus"), ctx["by_name"].get("Saturn")
    if not (moon and venus and saturn) or ctx["lagna"] not in FIXED:
        return []
    if (
        _house_of(venus, ctx["lagna"]) not in KENDRA
        or _house_of(saturn, ctx["lagna"]) != 10
        or _house_of(moon, ctx["lagna"]) not in TRIKONA
    ):
        return []
    helpers = [
        p["name"]
        for p in _occupants(ctx, _house_of(moon, ctx["lagna"]))
        if _is_benefic(p) and p.get("name") != "Moon"
    ]
    if not helpers:
        return []
    return [
        _line(
            "Kusuma Yoga",
            "36.29-30",
            "fixed Lagna; Venus in angle; Moon in trine with %s; Saturn in 10th"
            % ", ".join(helpers),
        )
    ]


def kalanidhi_yoga(chart):
    """BPHS 36.31-32: Jupiter in 2nd/5th aspected by Mercury and Venus."""
    ctx = _context(chart)
    jupiter = ctx["by_name"].get("Jupiter")
    if not jupiter or _house_of(jupiter, ctx["lagna"]) not in (2, 5):
        return []
    helpers = _benefic_aspect_or_conjunction(ctx, "Jupiter", ("Mercury", "Venus"))
    if set(helpers) != {"Mercury", "Venus"}:
        return []
    return [
        _line(
            "Kalanidhi Yoga",
            "36.31-32",
            "Jupiter in %dth; aspected by Mercury and Venus"
            % _house_of(jupiter, ctx["lagna"]),
        )
    ]


def kalpadroma_yoga(chart):
    """BPHS 36.33-34: Lagna lord -> three dispositors -> D9 dispositor."""
    ctx = _context(chart)
    lagna_lord = _lord(ctx, 1)
    if not lagna_lord or lagna_lord not in ctx["by_name"]:
        return []
    chain = [lagna_lord]
    cursor = ctx["by_name"][lagna_lord]
    for _ in range(2):
        holder = RULERS.get(cursor.get("sign"))
        if not holder or holder not in ctx["by_name"]:
            return []
        chain.append(holder)
        cursor = ctx["by_name"][holder]
    fourth = RULERS.get(_navamsa_sign(cursor))
    if not fourth:
        return []
    chain.append(fourth)
    if fourth in ctx["by_name"]:
        cursor = ctx["by_name"][fourth]
    for name in chain:
        planet = ctx["by_name"].get(name)
        if not planet:
            return []
        if _dignity(name, planet.get("sign")) != "Exalted" and _house_of(
            planet, ctx["lagna"]
        ) not in (1, 4, 5, 7, 9, 10):
            return []
    return [
        _line(
            "Kalpadroma Yoga",
            "36.33-34",
            "chain %s in kendras/trikonas or exalted" % " -> ".join(chain),
        )
    ]


def trimurthi_yogas(chart):
    """BPHS 36.35-36: Hari, Hara and Brahma yogas."""
    ctx = _context(chart)
    out = []
    for yoga, source, base_house, houses in (
        ("Hari Yoga", "36.35", 2, (2, 12, 8)),
        ("Hara Yoga", "36.35-36", 7, (4, 9, 8)),
        ("Brahma Yoga", "36.36", 1, (4, 10, 11)),
    ):
        lord = _lord(ctx, base_house)
        if not lord:
            continue
        lord_planet = ctx["by_name"].get(lord)
        if not lord_planet:
            continue
        base = lord_planet.get("sign")
        if all(any(_is_benefic(p) for p in _occupants(ctx, h, base)) for h in houses):
            out.append(
                _line(
                    yoga,
                    source,
                    "benefics in %s from %s (%dth lord)"
                    % (", ".join("%dth" % h for h in houses), lord, base_house),
                )
            )
    return out


def lagnadhi_yoga(chart):
    """BPHS 36.37 (7th+8th) and the Moon-centred Adhi rule at BPHS 37.5."""
    ctx = _context(chart)
    out = []
    occupants = [p for h in (7, 8) for p in _occupants(ctx, h)]
    benign = [p for p in occupants if _is_benefic(p)]
    if benign and len(benign) == len(occupants):
        afflicted = False
        for planet in benign:
            if any(
                _is_malefic(other) and other.get("sign") == planet.get("sign")
                for other in ctx["planets"]
            ):
                afflicted = True
            if any(
                _is_malefic(other)
                and _aspects_sign(
                    other.get("name"), other.get("sign"), planet.get("sign")
                )
                for other in ctx["planets"]
            ):
                afflicted = True
        if not afflicted:
            out.append(
                _line(
                    "Lagnadhi Yoga",
                    "36.37",
                    "benefics in 7th and 8th, free of malefic aspect/conjunction",
                )
            )
    if ctx["moon_sign"]:
        moon_occupants = [
            p for h in (6, 7, 8) for p in _occupants(ctx, h, ctx["moon_sign"])
        ]
        if len(moon_occupants) >= 3 and all(_is_benefic(p) for p in moon_occupants):
            out.append(
                _line("Adhi Yoga", "37.5", "benefics in 6th, 7th and 8th from Moon")
            )
    return out


# --- BPHS chapter 37 -------------------------------------------------------


def upachaya_dhana_yoga(chart):
    """BPHS 37.6: benefics in upachayas from the Moon (3/6/10/11)."""
    ctx = _context(chart)
    if not ctx["moon_sign"]:
        return []
    found = []
    for planet in ctx["planets"]:
        if planet.get("name") not in GAIN_BENEFICS:
            continue
        if _offset(ctx["moon_sign"], planet.get("sign")) in UPACHAYA:
            found.append(planet["name"])
    if not found:
        return []
    grade = {3: "very affluent", 2: "medium wealth", 1: "negligible wealth"}[
        min(3, len(found))
    ]
    return [
        _line(
            "Dhana Yoga",
            "37.6",
            "%s in upachayas from Moon; %s" % (", ".join(found), grade),
        )
    ]


# --- BPHS chapter 38 -------------------------------------------------------


def vesi_vosi_ubhayachari_yoga(chart):
    """BPHS 38.1: planets other than Moon in 2nd/12th from the Sun."""
    ctx = _context(chart)
    sun = ctx["by_name"].get("Sun")
    if not sun:
        return []
    vesi, vosi = [], []
    for name in ("Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
        planet = ctx["by_name"].get(name)
        if not planet:
            continue
        place = _offset(sun.get("sign"), planet.get("sign"))
        if place == 2:
            vesi.append(name)
        elif place == 12:
            vosi.append(name)
    out = []
    if vesi:
        out.append(_line("Vesi Yoga", "38.1", "%s in 2nd from Sun" % ", ".join(vesi)))
    if vosi:
        out.append(_line("Vosi Yoga", "38.1", "%s in 12th from Sun" % ", ".join(vosi)))
    if vesi and vosi:
        out.append(
            _line(
                "Ubhayachari Yoga",
                "38.1",
                "planets in 2nd (%s) and 12th (%s) from Sun"
                % (", ".join(vesi), ", ".join(vosi)),
            )
        )
    return out


# --- BPHS chapter 36.1-2 ---------------------------------------------------


def subha_asubha_yoga(chart):
    """BPHS 36.1-2: benefics or malefics in Lagna, or in both 2nd and 12th."""
    ctx = _context(chart)
    out = []
    for label, predicate, source in (
        ("Subha Yoga", _is_benefic, "36.1-2"),
        ("Asubha Yoga", _is_malefic, "36.1-2"),
    ):
        if any(predicate(p) for p in _occupants(ctx, 1)):
            out.append(_line(label, source, "in Lagna"))
        if any(predicate(p) for p in _occupants(ctx, 2)) and any(
            predicate(p) for p in _occupants(ctx, 12)
        ):
            out.append(_line(label, source, "in both 2nd and 12th"))
    return out


# --- BPHS chapter 34 -------------------------------------------------------


def same_lord_yogakaraka(chart):
    """BPHS 34.13: one planet owns a kendra and a trine."""
    ctx = _context(chart)
    out = []
    for name in GRAHAS:
        owned = [h for h in range(1, 13) if _lord(ctx, h) == name]
        goods = [h for h in owned if h in KENDRA + TRIKONA]
        if goods:
            out.append(
                _line(
                    "Yogakaraka",
                    "34.13",
                    "%s owns %s" % (name, ", ".join("%dth" % h for h in goods)),
                )
            )
    return out


def dusthana_lordship_blocker(chart):
    """BPHS 34.15: kendra/trikona lordship fails if an evil lordship prevails."""
    ctx = _context(chart)
    out = []
    for name in GRAHAS:
        owned = [h for h in range(1, 13) if _lord(ctx, h) == name]
        good = [h for h in owned if h in KENDRA + TRIKONA]
        bad = [h for h in owned if h in (3, 6, 8, 11, 12)]
        moola_house = _offset(ctx["lagna"], MOOLATRIKONA.get(name))
        if good and bad and moola_house not in good:
            out.append(
                _line(
                    "Raja Yoga blocker",
                    "34.15",
                    "%s owns good %s and evil %s; moolatrikona does not "
                    "override the evil lordship"
                    % (
                        name,
                        ",".join("%dth" % h for h in good),
                        ",".join("%dth" % h for h in bad),
                    ),
                )
            )
    return out


# --- BPHS chapter 39 -------------------------------------------------------


def raja_yoga_chapter39(chart):
    """D1-detectable raja yogas from BPHS chapter 39."""
    ctx = _context(chart)
    out = []
    ll, l4, l5, l9, l10 = (_lord(ctx, h) for h in (1, 4, 5, 9, 10))

    # 39.6-7 Maha Raja Yoga.
    if ll and l5 and _exchange(ctx, ll, l5):
        out.append(
            _line(
                "Maha Raja Yoga",
                "39.6-7",
                "%s (Lagna lord) and %s (5th lord) exchange signs" % (ll, l5),
            )
        )
    ak, pk = _karaka_planet(ctx, "Atmakaraka"), _karaka_planet(ctx, "Putrakaraka")
    if ak and pk:
        a, b = ctx["by_name"][ak], ctx["by_name"][pk]
        places = {_house_of(a, ctx["lagna"]), _house_of(b, ctx["lagna"])}
        dignified = _dignity(ak, a.get("sign")) in ("Exalted", "Own Sign") and _dignity(
            pk, b.get("sign")
        ) in ("Exalted", "Own Sign")
        if (places <= {1, 5} or dignified) and (
            _benefic_aspect_or_conjunction(ctx, ak)
            or _benefic_aspect_or_conjunction(ctx, pk)
        ):
            out.append(
                _line(
                    "Maha Raja Yoga",
                    "39.6-7",
                    "Atmakaraka %s and Putrakaraka %s in 1st/5th or "
                    "own/exalt signs, with benefic aspect" % (ak, pk),
                )
            )
    # 39.8 Lagna lord and Atmakaraka in 1/5/7 with benefic.
    if ak and ll and ll != ak:
        a, b = ctx["by_name"].get(ll), ctx["by_name"].get(ak)
        if (
            a
            and b
            and _house_of(a, ctx["lagna"]) in (1, 5, 7)
            and _house_of(b, ctx["lagna"]) in (1, 5, 7)
            and (
                _benefic_aspect_or_conjunction(ctx, ll)
                or _benefic_aspect_or_conjunction(ctx, ak)
            )
        ):
            out.append(
                _line(
                    "Raja Yoga",
                    "39.8",
                    "%s (Lagna lord) and Atmakaraka %s in 1st/5th/7th "
                    "with benefic" % (ll, ak),
                )
            )
    # 39.9-10 benefices 2/4/5 and malefics 3/6 from Lagna lord or Atmakaraka.
    for label, base_planet in (("Lagna lord", ll), ("Atmakaraka", ak)):
        if not base_planet or base_planet not in ctx["by_name"]:
            continue
        base = ctx["by_name"][base_planet].get("sign")
        good = all(
            any(_is_benefic(p) for p in _occupants(ctx, h, base)) for h in (2, 4, 5)
        )
        bad = all(any(_is_malefic(p) for p in _occupants(ctx, h, base)) for h in (3, 6))
        if good and bad:
            out.append(
                _line(
                    "Raja Yoga",
                    "39.9-10",
                    "benefics in 2nd/4th/5th and malefics in 3rd/6th from %s" % label,
                )
            )
    # 39.12 a planet aspecting the Lagna.
    for planet in ctx["planets"]:
        name = planet.get("name")
        if name in ("Rahu", "Ketu"):
            continue
        if _aspects_sign(name, planet.get("sign"), ctx["lagna"]):
            out.append(_line("Raja Yoga", "39.12", "%s aspects Lagna" % name))
    # 39.17 benefics in 1/2/4 and a malefic in 3rd.
    if all(any(_is_benefic(p) for p in _occupants(ctx, h)) for h in (1, 2, 4)) and any(
        _is_malefic(p) for p in _occupants(ctx, 3)
    ):
        out.append(
            _line("Raja Yoga", "39.17", "benefics in 1st/2nd/4th; malefic in 3rd")
        )
    # 39.18 exalted Moon/Jupiter/Venus/Mercury in the 2nd.
    for name in ("Moon", "Jupiter", "Venus", "Mercury"):
        planet = ctx["by_name"].get(name)
        if (
            planet
            and _house_of(planet, ctx["lagna"]) == 2
            and _dignity(name, planet.get("sign")) == "Exalted"
        ):
            out.append(_line("Raja Yoga", "39.18", "%s exalted in 2nd" % name))
    # 39.21 10th lord own/exalted and aspecting Lagna.
    if l10 and l10 in ctx["by_name"]:
        lord = ctx["by_name"][l10]
        if _dignity(l10, lord.get("sign")) in (
            "Exalted",
            "Own Sign",
        ) and _aspects_lagna(ctx, l10):
            out.append(
                _line(
                    "Raja Yoga",
                    "39.21",
                    "%s (10th lord) own/exalted, aspects Lagna" % l10,
                )
            )
    # 39.33-34 5th and 9th lords related.
    if l5 and l9 and l5 in ctx["by_name"] and l9 in ctx["by_name"]:
        same = _same_sign(ctx, l5, l9)
        seventh = (
            l5 in ctx["by_name"]
            and l9 in ctx["by_name"]
            and _offset(ctx["by_name"][l5].get("sign"), ctx["by_name"][l9].get("sign"))
            == 7
        )
        mutual = _aspects_planet(ctx, l5, l9) and _aspects_planet(ctx, l9, l5)
        if same or seventh or mutual:
            how = (
                "conjunct"
                if same
                else "mutually 7th"
                if seventh
                else "mutually aspecting"
            )
            out.append(
                _line(
                    "Raja Yoga",
                    "39.33-34",
                    "%s (5th lord) and %s (9th lord) %s" % (l5, l9, how),
                )
            )
    # 39.35 4th/10th exchange with aspect of 5th and 9th lords.
    if (
        l4
        and l10
        and l4 in ctx["by_name"]
        and l10 in ctx["by_name"]
        and _house_of(ctx["by_name"][l4], ctx["lagna"]) == 10
        and _house_of(ctx["by_name"][l10], ctx["lagna"]) == 4
        and l5
        and l9
    ):
        crossed = (_aspects_planet(ctx, l5, l4) and _aspects_planet(ctx, l9, l10)) or (
            _aspects_planet(ctx, l5, l10) and _aspects_planet(ctx, l9, l4)
        )
        if crossed:
            out.append(
                _line(
                    "Raja Yoga",
                    "39.35",
                    "%s (4th lord) and %s (10th lord) exchange, "
                    "aspected by %s and %s" % (l4, l10, l5, l9),
                )
            )
    # 39.36 5th/10th/4th/Lagna lords together in the 9th.
    quartet = [
        name
        for name in (l5, l10, l4, ll)
        if name
        and name in ctx["by_name"]
        and _house_of(ctx["by_name"][name], ctx["lagna"]) == 9
    ]
    if len(quartet) == 4:
        out.append(
            _line("Raja Yoga", "39.36", "%s together in 9th" % ", ".join(quartet))
        )
    # 39.37 4th or 10th lord joins 5th or 9th lord.
    for angular in (l4, l10):
        for trinal in (l5, l9):
            if (
                angular
                and trinal
                and angular != trinal
                and _same_sign(ctx, angular, trinal)
            ):
                out.append(
                    _line(
                        "Raja Yoga",
                        "39.37",
                        "%s (kendra lord) with %s (trikona lord)" % (angular, trinal),
                    )
                )
    # 39.38 5th lord in 1/4/10 with 9th or Lagna lord.
    if l5 and l5 in ctx["by_name"]:
        lord5 = ctx["by_name"][l5]
        if _house_of(lord5, ctx["lagna"]) in (1, 4, 10):
            for mate in (l9, ll):
                if mate and mate != l5 and _same_sign(ctx, l5, mate):
                    out.append(
                        _line(
                            "Raja Yoga",
                            "39.38",
                            "%s (5th lord) in %dth with %s"
                            % (l5, _house_of(lord5, ctx["lagna"]), mate),
                        )
                    )
    # 39.39 Jupiter in own sign identical with the 9th house.
    jupiter = ctx["by_name"].get("Jupiter")
    if (
        jupiter
        and _house_of(jupiter, ctx["lagna"]) == 9
        and _dignity("Jupiter", jupiter.get("sign")) == "Own Sign"
    ):
        for mate in ("Venus", l5):
            if mate and mate != "Jupiter" and _same_sign(ctx, "Jupiter", mate):
                out.append(
                    _line("Raja Yoga", "39.39", "Jupiter in own 9th with %s" % mate)
                )
    # 39.41 Moon and Venus mutually 3rd/11th or aspecting.
    moon, venus = ctx["by_name"].get("Moon"), ctx["by_name"].get("Venus")
    if moon and venus:
        if (
            _offset(moon.get("sign"), venus.get("sign")) == 3
            and _offset(venus.get("sign"), moon.get("sign")) == 11
        ):
            out.append(_line("Raja Yoga", "39.41", "Moon and Venus in mutual 3rd/11th"))
        elif _aspects_planet(ctx, "Moon", "Venus") and _aspects_planet(
            ctx, "Venus", "Moon"
        ):
            out.append(_line("Raja Yoga", "39.41", "Moon and Venus mutually aspect"))
    # 39.44-46 exalted planets counted.
    exalted = [
        p["name"]
        for p in ctx["planets"]
        if p.get("name") in GRAHAS and _dignity(p["name"], p.get("sign")) == "Exalted"
    ]
    if 1 <= len(exalted) <= 3:
        out.append(
            _line(
                "Raja Yoga",
                "39.44",
                "%d exalted planets (%s)" % (len(exalted), ",".join(exalted)),
            )
        )
    elif 4 <= len(exalted) <= 5:
        out.append(
            _line(
                "Raja Yoga",
                "39.45",
                "%d exalted planets (%s)" % (len(exalted), ",".join(exalted)),
            )
        )
    elif len(exalted) == 6:
        out.append(
            _line("Raja Yoga", "39.46", "six exalted planets (%s)" % ",".join(exalted))
        )
    # 39.47 one of the four benefics exalted with a benefic in an angle.
    if any(name in exalted for name in ("Moon", "Mercury", "Venus", "Jupiter")) and any(
        _is_benefic(p) for h in KENDRA for p in _occupants(ctx, h)
    ):
        out.append(
            _line("Raja Yoga", "39.47", "benefic exalted and benefic in an angle")
        )
    # 39.48 all benefics in angles, malefics in 3rd/6th/11th.
    if all(any(_is_benefic(p) for p in _occupants(ctx, h)) for h in KENDRA) and all(
        any(_is_malefic(p) for p in _occupants(ctx, h)) for h in (3, 6, 11)
    ):
        out.append(
            _line("Raja Yoga", "39.48", "benefics in angles; malefics in 3rd/6th/11th")
        )
    return out


def debilitated_lagna_raja_yoga(chart):
    """BPHS 22.26-30 variant (Santhanam recension 39.19-31).

    A debilitated planet that aspects the Lagna gives raja yoga in this
    recension. This is NOT the Phaladeepika Neecha Bhanga rule already in
    ``astronomy.classical_yogas``; the two are kept separate.
    """
    ctx = _context(chart)
    out = []
    debilitated, exalted = [], []
    for planet in ctx["planets"]:
        name = planet.get("name")
        if name not in GRAHAS or not _aspects_lagna(ctx, name):
            continue
        dignity = _dignity(name, planet.get("sign"))
        if dignity == "Debilitated":
            debilitated.append(name)
        elif dignity == "Exalted":
            exalted.append(name)
    for name in debilitated:
        planet = ctx["by_name"][name]
        house = _house_of(planet, ctx["lagna"])
        verse = "22.26-27" if house in (3, 6, 8, 11) else "22.26"
        out.append(
            _line(
                "Raja Yoga",
                verse + " variant",
                "debilitated %s in %dth aspects Lagna" % (name, house),
            )
        )
    for name in exalted:
        out.append(
            _line("Raja Yoga", "22.28 variant", "exalted %s aspects Lagna" % name)
        )
    for name in debilitated:
        if name in (_lord(ctx, 6), _lord(ctx, 8)):
            out.append(
                _line(
                    "Raja Yoga",
                    "22.29 variant",
                    "debilitated %s, lord of 6th/8th, aspects Lagna" % name,
                )
            )
    l6, l8 = _lord(ctx, 6), _lord(ctx, 8)
    if l6 and l8 and l6 != l8 and l6 in debilitated and l8 in debilitated:
        out.append(
            _line(
                "Raja Yoga",
                "22.30 variant",
                "debilitated lords of 6th (%s) and 8th (%s) both aspect Lagna"
                % (l6, l8),
            )
        )
    return out


def detect_all(chart):
    """Run every detector above in a stable order. Pure and dependency-free."""
    result = []
    for detector in (
        subha_asubha_yoga,
        amala_yoga,
        parvatha_yoga,
        gaja_kesari_yoga,
        kahala_yoga,
        chamara_yoga,
        sankha_yoga,
        bheri_yoga,
        mridanga_yoga,
        srinatha_yoga,
        sarada_yoga,
        matsya_yoga,
        koorma_yoga,
        khadga_yoga,
        kusuma_yoga,
        kalanidhi_yoga,
        kalpadroma_yoga,
        trimurthi_yogas,
        lagnadhi_yoga,
        upachaya_dhana_yoga,
        vesi_vosi_ubhayachari_yoga,
        raja_yoga_chapter39,
        same_lord_yogakaraka,
        dusthana_lordship_blocker,
        debilitated_lagna_raja_yoga,
    ):
        result.extend(detector(chart))
    return result
