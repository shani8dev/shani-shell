"""Classical rashi/graha defect patterns from primary texts.

Pure, stdlib-only functions on a chart dict. Every emitted line is a *pattern*
with provenance and the standing caveat "pattern only; not a prediction".
Nothing here asserts death, blindness, imprisonment or any other outcome.

Research gaps, stated rather than filled:

* Mrityu Bhaga: Phaladeepika XIII.10 gives a Moon-specific degree table and
  XIII.11 gives a different table attributed to "some others". Both are
  reproduced as variants; there is no single reconciled table here.
* Graha Yuddha: BPHS 79.9 makes Venus the winner regardless of latitude and
  otherwise makes the northern planet the winner and the southern planet the
  loser. A lower-longitude convention also appears in the Santhanam BPHS
  chapter 46 note. Brihat Jataka VI.6 (note) lists defeat marks (southern
  planet, dim or flickering light, retrograde, small size, conjunction with
  the Sun, unusual appearance, no light or colour). Appearance data is usually
  absent from a chart dict, so only longitude, retrograde, Sun-conjunction and
  an optional latitude can be checked.
* Combustion orbs: Brihat Jataka VII.2 (note, Chidambaram Iyar translation)
  gives planet-specific orbs. Mercury's retrograde orb is 12 degrees. The
  Venus retrograde value is OCR-ambiguous in that edition, so it is not
  applied. Grade bands below are a local convenience, not a classical rule.
* Bhava-sandhi: Phaladeepika I.4-6 gives the strict Riksha/Bhava Sandhi as the
  last navamsa of Cancer, Scorpio and Pisces, and records a broader variant
  applying it to the last navamsa of every sign. Both are tagged.
* Upagrahas: BPHS 3.61-65 and Phaladeepika XXV.5 compute Dhuma, Vyatipata,
  Parivesha, Indrachapa and Upaketu from the Sun. Gulika, Mandi, Kala and
  Mrityu need birth-time portions (BPHS 3.66-69), so they are read only when
  the chart supplies positions; they are never guessed.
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

MALEFICS = {"Sun", "Mars", "Saturn"}
BENEFICS = {"Mercury", "Jupiter", "Venus"}
WAR_PLANETS = ("Mars", "Mercury", "Jupiter", "Venus", "Saturn")
CAVEAT = "pattern only; not a prediction"
NAVAMSA = 30.0 / 9.0

MRITYU_BHAGA_MOON = (26, 12, 13, 25, 24, 11, 26, 14, 13, 25, 5, 12)
MRITYU_BHAGA_OTHER = (8, 9, 22, 22, 25, 14, 4, 21, 18, 20, 21, 10)

COMBUSTION_ORBS = {
    "Moon": 12.0,
    "Mars": 17.0,
    "Mercury": 14.0,
    "Jupiter": 11.0,
    "Venus": 10.0,
    "Saturn": 15.0,
}


def _sign_index(sign: str) -> int:
    return SIGNS.index(sign)


def _norm(lon: float) -> float:
    return float(lon) % 360.0


def _ctx(chart: dict) -> dict:
    planets = list(chart.get("planets") or [])
    houses = list(chart.get("houses") or [])
    lagna = chart.get("ascendant_sign") or (houses[0]["sign"] if houses else "Aries")
    by_name = {p["name"]: p for p in planets}

    def lon(p: dict) -> float:
        return _norm(p.get("sidereal_longitude", 0.0))

    def sign(p: dict) -> str:
        return p.get("sign") or SIGNS[int(lon(p) // 30)]

    def house(p: dict) -> int:
        s = sign(p)
        return ((_sign_index(s) - _sign_index(lagna)) % 12) + 1

    def sign_of_house(n: int) -> str:
        return SIGNS[(_sign_index(lagna) + n - 1) % 12]

    def occupant(n: int) -> list[str]:
        return [p["name"] for p in planets if house(p) == n]

    def lord_of_house(n: int) -> str:
        return LORDS.get(sign_of_house(n), "")

    def sep(a: dict, b: dict) -> float:
        d = abs(lon(a) - lon(b)) % 360.0
        return min(d, 360.0 - d)

    def deg_in_sign(p: dict) -> float:
        return lon(p) % 30.0

    def aspects(p: dict, target_sign: str) -> bool:
        offsets = {
            "Mars": (4, 7, 8),
            "Jupiter": (5, 7, 9),
            "Saturn": (3, 7, 10),
        }.get(p["name"], (7,))
        diff = ((_sign_index(target_sign) - _sign_index(sign(p))) % 12) + 1
        return diff in offsets

    def between(a: dict, b: dict, mid: dict) -> bool:
        """True when mid's sign sits between a and b in the same element triad."""
        if sign(a) == sign(mid) or sign(b) == sign(mid):
            return False
        ia, ib, im = (_sign_index(sign(x)) for x in (a, b, mid))
        forward = (im - ia) % 12 < (ib - ia) % 12
        backward = (ia - im) % 12 < (ia - ib) % 12
        return forward or backward

    return {
        "planets": planets,
        "houses": houses,
        "lagna": lagna,
        "by_name": by_name,
        "lon": lon,
        "sign": sign,
        "house": house,
        "sign_of_house": sign_of_house,
        "lord_of_house": lord_of_house,
        "occupant": occupant,
        "sep": sep,
        "deg_in_sign": deg_in_sign,
        "aspects": aspects,
        "between": between,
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


# --- Mrityu Bhaga ----------------------------------------------------------


def mrityu_bhaga(chart: dict, subjects: tuple[str, ...] = ("Moon",)) -> list[str]:
    """Flag subject longitudes that match either Phaladeepika degree table."""
    c = _ctx(chart)
    out: list[str] = []
    for name in subjects:
        p = c["by_name"].get(name)
        if not p:
            continue
        deg = c["deg_in_sign"](p)
        s = c["sign"](p)
        for table, source, label in (
            (
                MRITYU_BHAGA_MOON,
                "Phaladeepika XIII.10 (Moon-specific table)",
                "Mrityu Bhaga degree pattern (Moon table)",
            ),
            (
                MRITYU_BHAGA_OTHER,
                "Phaladeepika XIII.11 ('some others' table)",
                "Mrityu Bhaga degree pattern (alternate table)",
            ),
        ):
            value = table[_sign_index(s)]
            if abs(deg - value) <= 0.5:
                out.append(
                    label
                    + _line(
                        "",
                        source,
                        f"{name} in {s} {deg:.2f}deg; table degree {value}",
                        confidence="medium" if label.endswith("Moon table)") else "low",
                    )
                )
    return out


# --- Graha Yuddha ----------------------------------------------------------


def graha_yuddha_defeat(chart: dict) -> list[str]:
    """Planetary-war defeat patterns from BPHS 79.9 and BJ VI.6 note."""
    c = _ctx(chart)
    out: list[str] = []
    planets = [c["by_name"][n] for n in WAR_PLANETS if n in c["by_name"]]
    sun = c["by_name"].get("Sun")

    def hemisphere(p: dict) -> str | None:
        lat = p.get("latitude")
        if lat is None:
            return None
        return "North" if lat >= 0 else "South"

    for i, a in enumerate(planets):
        for b in planets[i + 1 :]:
            if c["sign"](a) != c["sign"](b) or c["sep"](a, b) > 1.0:
                continue
            if "Venus" in (a["name"], b["name"]):
                winner = next(p for p in (a, b) if p["name"] == "Venus")
                rule = "BPHS 79.9 Venus winner regardless of latitude"
            else:
                ha, hb = hemisphere(a), hemisphere(b)
                if ha and hb and ha != hb:
                    winner = a if ha == "North" else b
                    rule = "BPHS 79.9 northern winner, southern defeated"
                else:
                    winner = min((a, b), key=lambda p: c["lon"](p))
                    rule = (
                        "BPHS ch.46 note lower-longitude variant (latitude unavailable)"
                    )
            loser = b if winner is a else a

            marks: list[str] = []
            for p in (loser, winner):
                found: list[str] = []
                if p.get("retrograde"):
                    found.append("retrograde")
                if sun and c["sign"](p) == c["sign"](sun):
                    found.append("conjunct Sun")
                lat = p.get("latitude")
                if lat is not None and lat < 0:
                    found.append("southern latitude")
                if p.get("dim") or p.get("low_light"):
                    found.append("low light")
                if found:
                    marks.append(f"{p['name']}: {', '.join(found)}")
            detail = (
                f"{a['name']}+{b['name']} within 1deg; "
                f"loser {loser['name']} by {rule}; "
                f"defeat marks {'; '.join(marks) if marks else 'none readable from chart'}"
            )
            out.append(
                "Graha Yuddha defeat-pattern"
                + _line(
                    "",
                    "BPHS 79.9; Brihat Jataka VI.6 note",
                    detail,
                    confidence="medium" if marks else "low",
                )
            )
    return out


# --- Combustion ------------------------------------------------------------


def combustion_grades(chart: dict) -> list[str]:
    """Planet-specific combustion orbs with locally graded bands."""
    c = _ctx(chart)
    sun = c["by_name"].get("Sun")
    if not sun:
        return []
    out: list[str] = []
    for name in ("Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
        p = c["by_name"].get(name)
        if not p:
            continue
        orb = COMBUSTION_ORBS[name]
        if name == "Mercury" and p.get("retrograde"):
            orb = 12.0
        d = c["sep"](p, sun)
        if d > orb + 5.0:
            continue
        if d <= orb:
            grade = (
                "deep" if d <= orb / 3 else ("moderate" if d <= 2 * orb / 3 else "mild")
            )
            status = f"combust ({grade})"
        else:
            status = "near-combust"
        out.append(
            f"Combustion pattern: {name} {status}"
            + _line(
                "",
                "Brihat Jataka VII.2 note (Chidambaram Iyar); grade bands local convention",
                f"separation {d:.2f}deg; orb {orb:.0f}deg",
                confidence="medium" if d <= orb else "low",
            )
        )
    return out


# --- Bhava-sandhi ----------------------------------------------------------


def bhava_sandhi_patterns(chart: dict) -> list[str]:
    """Planet in the last navamsa of a sign (Riksha/Bhava Sandhi)."""
    c = _ctx(chart)
    out: list[str] = []
    strict = {"Cancer", "Scorpio", "Pisces"}
    for p in c["planets"]:
        deg = c["deg_in_sign"](p)
        if deg < 30.0 - NAVAMSA:
            continue
        s = c["sign"](p)
        detail = f"{p['name']} in {s} {deg:.2f}deg; lagna house {c['house'](p)}"
        if s in strict:
            out.append(
                "Riksha Sandhi pattern (strict)"
                + _line(
                    "",
                    "Phaladeepika I.4-6; Brihat Jataka I.7; XXII.12,14",
                    detail,
                )
            )
        else:
            out.append(
                "Bhava Sandhi pattern (broad variant)"
                + _line(
                    "",
                    "Phaladeepika I.4-6 ('others apply to last portions of all signs')",
                    detail,
                    confidence="low",
                )
            )
    return out


# --- Upagrahas -------------------------------------------------------------


def _sun_upagrahas(sun_lon: float) -> dict[str, float]:
    dhuma = _norm(sun_lon + 133 + 20 / 60)
    vyatipata = _norm(360 - dhuma)
    parivesha = _norm(vyatipata + 180)
    indrachapa = _norm(360 - parivesha)
    upaketu = _norm(indrachapa + 16 + 40 / 60)
    return {
        "Dhuma": dhuma,
        "Parivesha": parivesha,
        "Indrachapa": indrachapa,
        "Upaketu": upaketu,
    }


def _position_value(value) -> float | None:
    if isinstance(value, dict):
        for key in ("sidereal_longitude", "longitude", "lon"):
            if key in value:
                return _norm(value[key])
        sign = value.get("sign")
        if sign in SIGNS:
            return _norm(_sign_index(sign) * 30.0 + float(value.get("degree", 0)))
        return None
    if isinstance(value, (int, float)):
        return _norm(value)
    return None


def upagraha_defects(chart: dict) -> list[str]:
    """Dusthana/kendra and luminary-affliction patterns for named upagrahas."""
    c = _ctx(chart)
    supplied = dict(chart.get("upagrahas") or chart.get("upagraha_positions") or {})
    sun = c["by_name"].get("Sun")
    positions = _sun_upagrahas(c["lon"](sun)) if sun else {}
    for name in ("Gulika", "Mandi", "Kala", "Mrityu"):
        value = _position_value(supplied.get(name))
        if value is not None:
            positions[name] = value
    for name in ("Dhuma", "Parivesha", "Indrachapa", "Upaketu"):
        value = _position_value(supplied.get(name))
        if value is not None:
            positions[name] = value

    out: list[str] = []
    for name in (
        "Gulika",
        "Mandi",
        "Kala",
        "Mrityu",
        "Dhuma",
        "Parivesha",
        "Indrachapa",
        "Upaketu",
    ):
        value = positions.get(name)
        if value is None:
            continue
        s = SIGNS[int(value // 30)]
        house = ((_sign_index(s) - _sign_index(c["lagna"])) % 12) + 1
        reasons: list[str] = []
        if house in (6, 8, 12):
            reasons.append(f"dusthana house {house}")
        if house in (1, 4, 7, 10):
            reasons.append(f"kendra house {house}")
        if sun and c["sign"](sun) == s:
            reasons.append("afflicts Sun by conjunction")
        moon = c["by_name"].get("Moon")
        if moon and c["sign"](moon) == s:
            reasons.append("afflicts Moon by conjunction")
        if not reasons:
            continue
        source = (
            "BPHS 3.66-69; Phaladeepika XXV.2-4"
            if name in ("Gulika", "Mandi", "Kala", "Mrityu")
            else "BPHS 3.61-65; Phaladeepika XXV.5, 22"
        )
        out.append(
            f"Upagraha pattern: {name} ({'; '.join(reasons)})"
            + _line("", source, f"{name} at {s} {value % 30:.2f}deg")
        )
    return out


# --- BPHS / Brihat Jataka / Garga arishta arrays ---------------------------


def arishta_house_arrays(chart: dict) -> list[str]:
    """House-array arishta patterns not already emitted by jyotish_defects."""
    c = _ctx(chart)
    by, occ, house = c["by_name"], c["occupant"], c["house"]
    out: list[str] = []

    def add(label: str, source: str, detail: str = "") -> None:
        out.append(label + _line("", source, detail, confidence="low"))

    # Brihat Jataka VI.1: Moon and three malefics, one in each kendra.
    kendras = (1, 4, 7, 10)
    moon = by.get("Moon")
    if moon:
        occupied_kendras = [n for n in kendras if occ(n)]
        malefic_kendras = [n for n in kendras if any(x in MALEFICS for x in occ(n))]
        if house(moon) in kendras and len(malefic_kendras) >= 3:
            add(
                "Balarishta pattern: Moon and three malefics in four kendras",
                "Brihat Jataka VI.1",
                f"Moon in house {house(moon)}; kendras occupied {occupied_kendras}",
            )

    # Brihat Jataka VI.2: Cancer/Scorpio lagna with paired malefic dusthanas.
    if c["lagna"] in ("Cancer", "Scorpio"):
        mal = MALEFICS
        if all(any(x in mal for x in occ(n)) for n in (2, 12)) or all(
            any(x in mal for x in occ(n)) for n in (6, 8)
        ):
            add(
                "Balarishta pattern: Cancer/Scorpio lagna with malefic pairs",
                "Brihat Jataka VI.2; Garga's four-pair reading noted",
                "malefics in 2/12 or 6/8 from lagna",
            )

    # Brihat Jataka VI.3: lagna, 7th and Moon sign each hold a malefic.
    if moon:
        moon_sign = c["sign"](moon)
        mal_lagna = any(x in MALEFICS for x in occ(1))
        mal_7 = any(x in MALEFICS for x in occ(7))
        mal_moon_sign = any(
            p["name"] in MALEFICS and c["sign"](p) == moon_sign for p in c["planets"]
        )
        benefic_aspect = any(
            p["name"] in BENEFICS and c["aspects"](p, moon_sign) for p in c["planets"]
        )
        if mal_lagna and mal_7 and mal_moon_sign and not benefic_aspect:
            add(
                "Balarishta pattern: lagna, 7th and Moon sign each malefic-occupied",
                "Brihat Jataka VI.3",
                "Moon not aspected by a benefic",
            )

    # Brihat Jataka VI.4 and VI.5: weak Moon with malefic company.
    if moon:
        moon_sign = c["sign"](moon)
        waning = False
        if sun := by.get("Sun"):
            waning = (c["lon"](moon) - c["lon"](sun)) % 360 >= 180
        if (
            waning
            and house(moon) == 12
            and any(x in MALEFICS for x in occ(1))
            and any(x in MALEFICS for x in occ(8))
            and not any(occ(n) for n in kendras if any(x in BENEFICS for x in occ(n)))
        ):
            add(
                "Balarishta pattern: waning Moon in 12th, malefics in 1st and 8th",
                "Brihat Jataka VI.4",
                "no benefic in a kendra",
            )
        if house(moon) in (1, 7, 8, 12):
            with_malefic = any(
                p["name"] in MALEFICS and c["sign"](p) == moon_sign
                for p in c["planets"]
            )
            helper = any(
                p["name"] in ("Venus", "Mercury", "Jupiter")
                and (c["sign"](p) == moon_sign or c["aspects"](p, moon_sign))
                for p in c["planets"]
            )
            if with_malefic and not helper:
                add(
                    "Balarishta pattern: Moon with malefic in 1/7/8/12",
                    "Brihat Jataka VI.5",
                    "no Venus, Mercury or Jupiter aspect or conjunction",
                )

    # Brihat Jataka VI.10: four fixed houses.
    saturn, sun, mars = (by.get(n) for n in ("Saturn", "Sun", "Mars"))
    if moon and saturn and sun and mars:
        if (
            house(saturn) == 12
            and house(sun) == 9
            and house(moon) == 1
            and house(mars) == 8
        ):
            add(
                "Balarishta pattern: Saturn 12th, Sun 9th, Moon lagna, Mars 8th",
                "Brihat Jataka VI.10",
                "escape condition (powerful Jupiter aspecting all four) not evaluated",
            )

    # Brihat Jataka XXIII.3.
    if sun and moon and {house(sun), house(moon)} == {12, 6}:
        add(
            "Sensory-arafshta pattern: Sun and Moon in 6th/12th",
            "Brihat Jataka XXIII.3",
        )
    venus = by.get("Venus")
    if venus and sun and house(venus) == house(sun) and house(sun) in (5, 7, 9):
        add(
            "Limb-arafshta pattern: Venus with Sun in 5th/7th/9th",
            "Brihat Jataka XXIII.3",
            "Garga reads 'Venus or Sun' here",
        )

    # Brihat Jataka XXIII.7.
    if moon and saturn and mars and sun:
        if (
            house(moon) == 1
            and house(saturn) == 12
            and house(mars) == 2
            and house(sun) == 7
        ):
            add(
                "Skin-arafshta pattern: Moon lagna, Saturn 12th, Mars 2nd, Sun 7th",
                "Brihat Jataka XXIII.7",
            )
        if c["sign"](sun) == "Capricorn" and c["between"](saturn, mars, moon):
            add(
                "Respiratory-arafshta pattern: Moon between Saturn and Mars, Sun in Capricorn",
                "Brihat Jataka XXIII.8",
            )
        if c["sign"](sun) == c["sign"](moon) and c["sign"](sun) in ("Cancer", "Leo"):
            add(
                "Emaciation-arafshta pattern: Sun and Moon together in Cancer or Leo",
                "Brihat Jataka XXIII.8",
            )

    # Brihat Jataka XXIII.12: eclipsed luminary in lagna with Saturn 5th, Mars 9th.
    for luminary in ("Moon", "Sun"):
        p = by.get(luminary)
        if (
            p
            and p.get("eclipsed")
            and house(p) == 1
            and saturn
            and house(saturn) == 5
            and mars
            and house(mars) == 9
        ):
            add(
                f"Grahan-arafshta pattern: eclipsed {luminary} in lagna, Saturn 5th, Mars 9th",
                "Brihat Jataka XXIII.12",
            )

    # Brihat Jataka XXIII.16: imprisonment array.
    if all(any(x in MALEFICS for x in occ(n)) for n in (12, 6, 2, 9)):
        add(
            "Restraint-arafshta pattern: malefics in 12th, 6th, 2nd and 9th",
            "Brihat Jataka XXIII.16",
        )

    # Garga Hora: exchange and fixed arrays.
    jupiter = by.get("Jupiter")
    rahu = by.get("Rahu")
    if mars and jupiter and c["sign"](mars) != c["sign"](jupiter):
        if c["sign"](mars) == c["lord_of_house"](
            (SIGNS.index(c["sign"](jupiter)) - SIGNS.index(c["lagna"])) % 12 + 1
        ) and c["sign"](jupiter) == c["lord_of_house"](
            (SIGNS.index(c["sign"](mars)) - SIGNS.index(c["lagna"])) % 12 + 1
        ):
            add(
                "Longevity-arafshta pattern: Mars and Jupiter exchange signs",
                "Garga Hora 1.6",
            )
    if sun and saturn and c["sign"](sun) != c["sign"](saturn):
        if c["sign"](sun) == c["lord_of_house"](
            (SIGNS.index(c["sign"](saturn)) - SIGNS.index(c["lagna"])) % 12 + 1
        ) and c["sign"](saturn) == c["lord_of_house"](
            (SIGNS.index(c["sign"](sun)) - SIGNS.index(c["lagna"])) % 12 + 1
        ):
            add(
                "Longevity-arafshta pattern: Sun and Saturn exchange signs",
                "Garga Hora 1.13",
            )
    if (
        jupiter
        and rahu
        and c["sign"](jupiter) == c["sign"](rahu)
        and house(jupiter) in (1, 4)
    ):
        add(
            "Longevity-arafshta pattern: Jupiter with Rahu in lagna or 4th",
            "Garga Hora 1.67",
        )
    if mars and venus and sun:
        if house(mars) == 7 and house(venus) == 8 and house(sun) == 9:
            add(
                "Longevity-arafshta pattern: Mars 7th, Venus 8th, Sun 9th",
                "Garga Hora 1.63",
            )
    return out


def detect_all(chart: dict) -> list[str]:
    """Every detector in a stable order."""
    out: list[str] = []
    for detector in (
        mrityu_bhaga,
        graha_yuddha_defeat,
        combustion_grades,
        bhava_sandhi_patterns,
        upagraha_defects,
        arishta_house_arrays,
    ):
        out.extend(detector(chart))
    return out
