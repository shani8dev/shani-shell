"""Defect pattern detectors: provenance, known positives, no predictions."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_defects as d  # noqa: E402


def make_chart(lagna="Aries", positions=None):
    houses = [
        {"house_number": i + 1, "sign": s}
        for i, s in enumerate(
            d.SIGNS[d.SIGNS.index(lagna) :] + d.SIGNS[: d.SIGNS.index(lagna)]
        )
    ]
    planets = []
    for name, sign in (positions or {}).items():
        planets.append(
            {
                "name": name,
                "sign": sign,
                "sidereal_longitude": d.SIGNS.index(sign) * 30.0 + 5.0,
            }
        )
    return {"ascendant_sign": lagna, "houses": houses, "planets": planets}


def test_kaka_vandhya_a_positive_and_negative():
    positive = make_chart("Aries", {"Sun": "Virgo", "Mars": "Aries"})
    assert any(x.startswith("kaka-vandhya A (") for x in d.kaka_vandhya(positive))
    negative = make_chart("Aries", {"Sun": "Leo", "Mars": "Aries"})
    assert not any(x.startswith("kaka-vandhya A (") for x in d.kaka_vandhya(negative))


def test_kaka_vandhya_b_recensions():
    # Virgo lagna: 5th lord Saturn debilitates in Aries, the 8th house.
    chart = make_chart(
        "Virgo",
        {
            "Saturn": "Aries",
            "Mercury": "Capricorn",
            "Ketu": "Capricorn",
        },
    )
    lines = d.kaka_vandhya(chart)
    assert any("kaka-vandhya B" in x and "Tara Chandra" in x for x in lines)
    assert any("kaka-vandhya B" in x and "Santhanam" in x for x in lines)


def test_kaka_vandhya_c_positive():
    chart = make_chart(
        "Aries",
        {
            "Sun": "Libra",
            "Saturn": "Leo",
            "Mercury": "Leo",
        },
    )
    assert any(x.startswith("kaka-vandhya C (") for x in d.kaka_vandhya(chart))


def test_conjunction_defects_grade_orb():
    chart = make_chart("Aries", {"Jupiter": "Leo", "Rahu": "Leo"})
    lines = d.conjunction_defects(chart)
    assert any("Guru Chandal" in x and "orb" in x for x in lines)
    assert all("pattern only" in x for x in lines)


def test_vish_yoga_and_shrapit():
    chart = make_chart(
        "Aries", {"Saturn": "Cancer", "Moon": "Cancer", "Rahu": "Cancer"}
    )
    lines = d.conjunction_defects(chart)
    assert any("Vish Yoga" in x for x in lines)
    assert any("Shrapit" in x for x in lines)


def test_daridra_variants():
    chart = make_chart("Aries", {"Venus": "Virgo"})
    assert any("2nd lord" in x for x in d.daridra_variants(chart))


def test_dagdha_rashi_requires_enemy_sign_and_two_malefics():
    positive = make_chart(
        "Aries",
        {
            "Mars": "Gemini",
            "Sun": "Taurus",
            "Saturn": "Cancer",
        },
    )
    assert any("Dagdha rashi" in x for x in d.dagdha_rashi(positive))
    negative = make_chart("Aries", {"Mars": "Gemini"})
    assert d.dagdha_rashi(negative) == []


def test_neech_kartari_partial_flag():
    positive = make_chart("Aries", {"Saturn": "Aries", "Mars": "Pisces"})
    lines = d.neech_kartari(positive)
    assert lines and "D9 debilitation not checked" in lines[0]
    assert d.neech_kartari(make_chart("Aries", {"Saturn": "Aries"})) == []


def test_balarishta_is_label_only():
    chart = make_chart(
        "Aries",
        {
            "Moon": "Aries",
            "Sun": "Cancer",
            "Mars": "Libra",
            "Saturn": "Capricorn",
        },
    )
    for line in d.balarishta_patterns(chart):
        assert "pattern only" in line and "not a prediction" in line


def test_lal_kitab_defects_are_tagged_as_separate_system():
    chart = make_chart("Aries", {"Rahu": "Taurus", "Sun": "Pisces", "Venus": "Pisces"})
    lines = d.lal_kitab_defects(chart)
    assert any("Pitri Rin" in x and "Lal Kitab" in x for x in lines)
    assert any("Ajanma Rin" in x for x in lines)


def test_classical_sarpa_yoga_is_distinct_from_kaal_sarp():
    chart = make_chart(
        "Aries",
        {
            "Sun": "Aries",
            "Mars": "Cancer",
            "Saturn": "Libra",
            "Moon": "Capricorn",
        },
    )
    lines = d.sarpa_yoga_classical(chart)
    assert lines and "distinct from modern Kaal Sarp" in lines[0]


def test_kaal_sarpa_type_naming():
    chart = make_chart(
        "Aries",
        {
            "Rahu": "Taurus",
            "Ketu": "Scorpio",
            "Sun": "Gemini",
            "Moon": "Gemini",
            "Mars": "Gemini",
            "Mercury": "Gemini",
            "Jupiter": "Gemini",
            "Venus": "Gemini",
            "Saturn": "Gemini",
        },
    )
    lines = d.kaal_sarpa_types(chart)
    assert lines and "Kulik" in lines[0] and "Kaal Sarp" in lines[0]


def test_kuja_sign_exception_and_ganda_moola():
    mars_chart = make_chart("Aries", {"Mars": "Aries"})
    assert "sign exception yes" in d.kuja_sign_exceptions(mars_chart)[0]
    moon_chart = make_chart("Aries", {"Moon": "Aries"})
    assert any(
        "Ganda Moola" in x or "Abhukta Mula" in x for x in d.ganda_moola(moon_chart)
    )


def test_lal_kitab_sleeping_manusia_and_extra_rins():
    chart = make_chart(
        "Aries",
        {
            "Sun": "Taurus",
            "Mercury": "Taurus",
            "Mars": "Gemini",
            "Jupiter": "Aries",
        },
    )
    assert d.lal_kitab_manusia(chart)
    assert d.lal_kitab_sleeping(chart)
    assert d.lal_kitab_extra_rins(chart)


def test_all_defects_carry_provenance_and_no_prediction_words():
    chart = make_chart(
        "Aries",
        {
            "Sun": "Virgo",
            "Mars": "Aries",
            "Jupiter": "Leo",
            "Rahu": "Leo",
            "Moon": "Capricorn",
            "Saturn": "Cancer",
            "Mercury": "Leo",
            "Ketu": "Aquarius",
            "Venus": "Virgo",
        },
    )
    for line in d.detect_all_defects(chart):
        assert "source:" in line and "confidence:" in line
        assert "pattern only" in line
        assert "will die" not in line.lower()
        assert "will become blind" not in line.lower()
