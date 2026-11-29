"""Functional nature and gemstone guidance stay lagna-specific and sourced.

Rules live in ``bridge/jyotish_functional.py``: Raman ch.XVII key planets,
VedicPlanet/BPHS 34.13 strict kendra+trikona yogakaraka, and the rule that
only functional benefics get gemstones.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_functional as jf  # noqa: E402

# lagna, strict YK, Raman key planet, Raman benefics, Raman malefics
TABLE = (
    ("Aries", None, "Jupiter", ("Jupiter", "Sun"), ("Saturn", "Mercury", "Venus")),
    ("Taurus", "Saturn", "Saturn", ("Saturn",), ("Jupiter", "Venus", "Moon")),
    ("Gemini", None, "Venus", ("Venus",), ("Mars", "Jupiter", "Sun")),
    ("Cancer", "Mars", "Mars", ("Mars", "Jupiter"), ("Venus", "Mercury")),
    ("Leo", "Mars", "Mars", ("Mars",), ("Saturn", "Venus", "Mercury")),
    ("Virgo", None, "Venus", ("Venus",), ("Mars", "Moon")),
    ("Libra", "Saturn", "Saturn", ("Saturn", "Mercury"), ("Jupiter", "Sun", "Mars")),
    ("Scorpio", None, "Jupiter", ("Jupiter",), ("Mercury", "Venus")),
    ("Sagittarius", None, "Mars", ("Mars", "Sun"), ("Venus",)),
    ("Capricorn", "Venus", "Venus", ("Venus",), ("Mars", "Jupiter", "Moon")),
    ("Aquarius", "Venus", "Venus", ("Venus",), ("Jupiter", "Moon")),
    ("Pisces", None, "Mars", ("Moon", "Mars"), ("Saturn", "Venus", "Sun", "Mercury")),
)


@pytest.mark.parametrize("lagna,strict_yk,raman_yk,benefics,malefics", TABLE)
def test_functional_nature_all_twelve_lagnas(
    lagna, strict_yk, raman_yk, benefics, malefics
):
    nature = jf.functional_nature(lagna)
    assert nature["lagna"] == lagna
    assert nature["strict"]["yogakaraka"] == strict_yk
    assert nature["raman"]["key_planet"] == raman_yk
    assert tuple(nature["raman"]["functional_benefics"]) == benefics
    assert tuple(nature["raman"]["functional_malefics"]) == malefics
    assert nature["functional_benefics"] == list(benefics)
    assert nature["functional_malefics"] == list(malefics)
    assert "Raman ch.XVII" in nature["source"]
    assert "VedicPlanet" in nature["source"]
    assert "BPHS 34.13" in nature["strict"]["source"]
    assert "Raman ch.XVII" in nature["raman"]["source"]
    assert nature["caveat"].startswith("Caveat:")


@pytest.mark.parametrize("lagna,strict_yk,raman_yk,benefics,malefics", TABLE)
def test_yogakaraka_both_variants_for_all_lagnas(
    lagna, strict_yk, raman_yk, benefics, malefics
):
    assert jf.yogakaraka(lagna, strict=True) == strict_yk
    assert jf.yogakaraka(lagna, strict=False) == raman_yk
    assert jf.yogakaraka(lagna) == strict_yk


def test_strict_yogakaraka_exists_for_exactly_six_lagnas():
    strict = {row[0] for row in TABLE if jf.yogakaraka(row[0], strict=True) is not None}
    assert strict == {"Taurus", "Cancer", "Leo", "Libra", "Capricorn", "Aquarius"}
    assert jf.yogakaraka("Taurus") == "Saturn"
    assert jf.yogakaraka("Cancer") == "Mars"
    assert jf.yogakaraka("Capricorn") == "Venus"


def test_aries_has_no_strict_yogakaraka_and_saturn_is_a_malefic():
    assert jf.yogakaraka("Aries", strict=True) is None
    assert jf.yogakaraka("Aries", strict=False) == "Jupiter"
    assert not jf.is_functional_benefic("Aries", "Saturn", "strict")
    assert not jf.is_functional_benefic("Aries", "Saturn", "raman")
    assert "Saturn" in jf.functional_nature("Aries")["functional_malefics"]
    assert "Saturn" in jf.functional_nature("Aries")["strict"]["functional_malefics"]
    assert jf.gem_for("Saturn", "Aries") is None
    assert "10th and 11th" in jf.functional_nature("Aries")["caveat"]


def test_scorpio_has_no_strict_yogakaraka_but_jupiter_is_key():
    assert jf.yogakaraka("Scorpio", strict=True) is None
    assert jf.yogakaraka("Scorpio", strict=False) == "Jupiter"
    assert jf.is_functional_benefic("Scorpio", "Jupiter", "raman")
    assert jf.is_functional_benefic("Scorpio", "Jupiter", "strict")
    assert "No strict YK" in jf.LAGNA_NATURE["Scorpio"]["note"]


@pytest.mark.parametrize(
    "planet,lagna",
    (
        ("Sun", "Aries"),
        ("Moon", "Cancer"),
        ("Mars", "Leo"),
        ("Mercury", "Gemini"),
        ("Jupiter", "Aries"),
        ("Venus", "Gemini"),
        ("Saturn", "Taurus"),
    ),
)
def test_gem_for_functional_benefics(planet, lagna):
    assert jf.gem_for(planet, lagna) == jf.GEMSTONES[planet]


def test_standard_pairings_include_nodes_but_nodes_get_no_gem():
    assert jf.GEMSTONES == {
        "Sun": "ruby",
        "Moon": "pearl",
        "Mars": "red coral",
        "Mercury": "emerald",
        "Jupiter": "yellow sapphire",
        "Venus": "diamond",
        "Saturn": "blue sapphire",
        "Rahu": "hessonite",
        "Ketu": "cat's eye",
    }
    assert jf.GEMSTONES["Rahu"] == "hessonite"
    assert jf.GEMSTONES["Ketu"] == "cat's eye"
    assert jf.gem_for("Rahu", "Aries") is None
    assert jf.gem_for("Ketu", "Aries") is None


def test_gem_recommendation_for_benefic_dasha_lord():
    rec = jf.gem_recommendation("Aries", "Jupiter")
    assert rec["gem"] == "yellow sapphire"
    assert rec["action"] == "strengthen"
    assert rec["functional_benefic"] is True
    assert "yellow sapphire" in rec["remedy"]
    assert rec["caveat"].startswith("Caveat:")
    assert "not medical" in rec["caveat"]
    assert "Raman ch.XVII" in rec["source"]


def test_gem_recommendation_for_malefic_dasha_lord_never_gives_gem():
    rec = jf.gem_recommendation("Aries", "Saturn")
    assert rec["gem"] is None
    assert rec["action"] == "appease"
    assert rec["functional_benefic"] is False
    assert "mantra and charity" in rec["remedy"]
    assert "never a gemstone" in rec["caveat"]


def test_gem_recommendation_for_strict_yogakaraka():
    rec = jf.gem_recommendation("Libra", "Saturn")
    assert rec["gem"] == "blue sapphire"
    assert jf.yogakaraka("Libra") == "Saturn" and rec["action"] == "strengthen"


def test_schemes_differ_for_raman_helpful_planet():
    assert jf.is_functional_benefic("Aries", "Mars", "strict") is True
    assert jf.is_functional_benefic("Aries", "Mars", "raman") is False
    assert jf.is_functional_benefic("Taurus", "Saturn", "strict") is True
    assert jf.is_functional_benefic("Taurus", "Saturn", "raman") is True
    assert jf.is_functional_benefic("Cancer", "Jupiter", "raman") is True


def test_case_insensitive_names_and_common_abbreviations():
    assert jf.yogakaraka("aries") is None
    assert jf.yogakaraka(" ta ") == "Saturn"
    assert jf.gem_for("JU", "ar") == "yellow sapphire"
    assert jf.is_functional_benefic("sco", "jupiter", "strict") is True


@pytest.mark.parametrize(
    "call",
    (
        lambda: jf.functional_nature("Ophiuchus"),
        lambda: jf.yogakaraka(""),
        lambda: jf.gem_for("Uranus", "Aries"),
        lambda: jf.is_functional_benefic("Aries", "Jupiter", "kp"),
    ),
)
def test_unknown_inputs_raise_value_error(call):
    with pytest.raises(ValueError):
        call()


def test_returned_lists_do_not_mutate_the_table():
    nature = jf.functional_nature("Aries")
    nature["functional_benefics"].append("Saturn")
    nature["strict"]["functional_malefics"].clear()
    assert jf.functional_nature("Aries")["functional_benefics"] == ["Jupiter", "Sun"]
    assert jf.functional_nature("Aries")["strict"]["functional_malefics"] == [
        "Saturn",
        "Mercury",
        "Venus",
    ]
