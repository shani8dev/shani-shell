"""Arishta defect patterns: provenance, positives, negatives, no predictions."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_arishta as a  # noqa: E402


def make_chart(lagna="Aries", positions=None, longitudes=None):
    houses = [
        {"house_number": i + 1, "sign": s}
        for i, s in enumerate(
            a.SIGNS[a.SIGNS.index(lagna) :] + a.SIGNS[: a.SIGNS.index(lagna)]
        )
    ]
    longitudes = longitudes or {}
    planets = []
    for name, sign in (positions or {}).items():
        planets.append(
            {
                "name": name,
                "sign": sign,
                "sidereal_longitude": longitudes.get(
                    name, a.SIGNS.index(sign) * 30.0 + 5.0
                ),
            }
        )
    return {"ascendant_sign": lagna, "houses": houses, "planets": planets}


def test_mrityu_bhaga_both_phaladeepika_tables():
    moon_table = make_chart("Aries", {"Moon": "Aries"}, {"Moon": 26.0})
    lines = a.mrityu_bhaga(moon_table)
    assert any("Moon table" in x and "Phaladeepika XIII.10" in x for x in lines)

    alternate = make_chart("Aries", {"Moon": "Aries"}, {"Moon": 8.0})
    lines = a.mrityu_bhaga(alternate)
    assert any("alternate table" in x and "XIII.11" in x for x in lines)

    none = make_chart("Aries", {"Moon": "Aries"}, {"Moon": 15.0})
    assert a.mrityu_bhaga(none) == []


def test_mrityu_bhaga_subject_can_be_overridden():
    chart = make_chart("Aries", {"Mars": "Aries"}, {"Mars": 26.0})
    assert a.mrityu_bhaga(chart) == []
    assert any("Mars" in x for x in a.mrityu_bhaga(chart, subjects=("Mars",)))


def test_graha_yuddha_defeat_pattern_positive_and_negative():
    chart = make_chart(
        "Aries",
        {"Mars": "Aries", "Saturn": "Aries", "Sun": "Taurus"},
        {"Mars": 100.2, "Saturn": 100.8, "Sun": 35.0},
    )
    chart["planets"][0]["latitude"] = 10.0
    chart["planets"][1]["latitude"] = -5.0
    chart["planets"][1]["retrograde"] = True
    lines = a.graha_yuddha_defeat(chart)
    assert lines and "BPHS 79.9 northern winner" in lines[0]
    assert "loser Saturn" in lines[0] and "retrograde" in lines[0]

    venus_chart = make_chart(
        "Aries",
        {"Venus": "Aries", "Mars": "Aries"},
        {"Venus": 100.8, "Mars": 100.2},
    )
    venus_chart["planets"][0]["latitude"] = -5.0
    venus_chart["planets"][1]["latitude"] = 10.0
    assert any(
        "Venus winner regardless of latitude" in x
        for x in a.graha_yuddha_defeat(venus_chart)
    )

    no_lat = make_chart(
        "Aries",
        {"Mars": "Aries", "Saturn": "Aries"},
        {"Mars": 100.2, "Saturn": 100.8},
    )
    assert any("lower-longitude variant" in x for x in a.graha_yuddha_defeat(no_lat))

    wide = make_chart(
        "Aries",
        {"Mars": "Aries", "Saturn": "Aries"},
        {"Mars": 100.0, "Saturn": 105.0},
    )
    assert a.graha_yuddha_defeat(wide) == []

    luminaries = make_chart(
        "Aries", {"Sun": "Aries", "Moon": "Aries"}, {"Sun": 1.0, "Moon": 1.2}
    )
    assert a.graha_yuddha_defeat(luminaries) == []


def test_combustion_grades_use_planet_specific_orbs():
    close = make_chart(
        "Aries", {"Sun": "Taurus", "Mars": "Taurus"}, {"Sun": 35.0, "Mars": 43.0}
    )
    lines = a.combustion_grades(close)
    assert any("Mars" in x and "combust" in x and "orb 17" in x for x in lines)

    far = make_chart(
        "Aries", {"Sun": "Taurus", "Mars": "Taurus"}, {"Sun": 35.0, "Mars": 60.0}
    )
    assert a.combustion_grades(far) == []

    mercury = make_chart(
        "Aries",
        {"Sun": "Taurus", "Mercury": "Taurus"},
        {"Sun": 35.0, "Mercury": 48.0},
    )
    mercury["planets"][1]["retrograde"] = True
    assert any("orb 12" in x for x in a.combustion_grades(mercury))


def test_bhava_sandhi_strict_and_broad_variants():
    strict = make_chart("Aries", {"Moon": "Cancer"}, {"Moon": 117.0})
    assert any("strict" in x for x in a.bhava_sandhi_patterns(strict))

    broad = make_chart("Aries", {"Mars": "Aries"}, {"Mars": 28.0})
    assert any("broad variant" in x for x in a.bhava_sandhi_patterns(broad))

    none = make_chart("Aries", {"Mars": "Aries"}, {"Mars": 10.0})
    assert a.bhava_sandhi_patterns(none) == []


def test_upagraha_defects_from_sun_and_supplied_positions():
    chart = make_chart("Aries", {"Sun": "Taurus"}, {"Sun": 40.0})
    lines = a.upagraha_defects(chart)
    assert any("Dhuma" in x and "dusthana house 6" in x for x in lines)
    assert all("BPHS 3.61-65" in x for x in lines)

    supplied = make_chart(
        "Aries", {"Sun": "Taurus", "Moon": "Leo"}, {"Sun": 40.0, "Moon": 125.0}
    )
    supplied["upagrahas"] = {"Gulika": 185.0, "Kala": 125.0}
    lines = a.upagraha_defects(supplied)
    assert any("Gulika" in x and "kendra house 7" in x for x in lines)
    assert any("Kala" in x and "afflicts Moon" in x for x in lines)

    empty = make_chart()
    assert a.upagraha_defects(empty) == []


def test_arishta_house_arrays_positive_and_negative():
    chart = make_chart(
        "Aries",
        {
            "Saturn": "Pisces",
            "Sun": "Sagittarius",
            "Moon": "Aries",
            "Mars": "Scorpio",
        },
    )
    lines = a.arishta_house_arrays(chart)
    assert any("Saturn 12th, Sun 9th, Moon lagna, Mars 8th" in x for x in lines)

    sun_moon = make_chart("Aries", {"Sun": "Pisces", "Moon": "Virgo"})
    assert any(
        "Sun and Moon in 6th/12th" in x for x in a.arishta_house_arrays(sun_moon)
    )

    negative = make_chart("Aries", {"Sun": "Leo", "Moon": "Aries"})
    assert not any(
        "Sun and Moon in 6th/12th" in x for x in a.arishta_house_arrays(negative)
    )


def test_every_output_carries_provenance_and_caveat():
    chart = make_chart(
        "Aries",
        {
            "Sun": "Taurus",
            "Moon": "Cancer",
            "Mars": "Taurus",
            "Saturn": "Sagittarius",
            "Jupiter": "Aries",
            "Venus": "Aries",
            "Mercury": "Aries",
            "Rahu": "Aries",
        },
        {"Sun": 35.0, "Moon": 117.0, "Mars": 43.0},
    )
    chart["upagrahas"] = {"Gulika": 215.0}
    lines = a.detect_all(chart)
    assert lines
    for line in lines:
        assert "source:" in line
        assert "confidence:" in line
        assert "pattern only; not a prediction" in line
