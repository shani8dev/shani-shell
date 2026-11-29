"""Uttara Kalamrita rules: provenance, strict gates and orb grading.

Pure functions only; no engine wiring. Run:
    python3 -m pytest -q -p no:cacheprovider tests/test_jyotish_uttara.py
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_uttara as uk  # noqa: E402


def make_chart(lagna, placements, degrees=None, extra=None, shadbala=None):
    degrees = degrees or {}
    extra = extra or {}
    shadbala = shadbala or {}
    houses = [
        {"number": n + 1, "sign": uk.SIGNS[(uk._idx(lagna) + n) % 12]}
        for n in range(12)
    ]
    planets = []
    for name, sign in placements.items():
        lon = uk.SIGNS.index(sign) * 30 + degrees.get(name, 5.0)
        p = {
            "name": name,
            "sign": sign,
            "sidereal_longitude": lon,
            "house": ((uk._idx(sign) - uk._idx(lagna)) % 12) + 1,
        }
        if name in shadbala:
            p["shadbala_rupas"] = shadbala[name]
        for key, value in extra.get(name, {}).items():
            p[key] = value
        planets.append(p)
    return {"planets": planets, "houses": houses, "ascendant_sign": lagna}


ARIES_BASE = {
    "Sun": "Leo",
    "Moon": "Cancer",
    "Mercury": "Virgo",
    "Venus": "Libra",
    "Jupiter": "Sagittarius",
    "Saturn": "Aquarius",
}


def test_every_emitted_label_carries_provenance():
    chart = make_chart("Aries", ARIES_BASE)
    results = uk.analyse(chart)
    for yoga in results["strict_viparita_raja"]:
        assert "source:" in yoga["label"]
        assert yoga["source"] == uk.SRC_STRICT
    assert "source:" in results["special_raja_yoga"]["label"]
    assert "source:" in results["adhi_yoga"]["label"]
    causes = results["yoga_destruction_causes"]
    for items in causes.values():
        if isinstance(items, list):
            for item in items:
                assert "source:" in item["label"]
    for item in results["conjunction_orb"]:
        assert "source:" in item["label"]


def test_strict_sarala_requires_exclusive_exchange():
    placements = dict(ARIES_BASE)
    placements["Mars"] = "Virgo"  # 8th lord in 6th
    placements["Mercury"] = "Scorpio"  # 6th lord in Mars' sign: exchange
    placements["Jupiter"] = "Libra"  # outsider not aspecting either lord
    placements["Saturn"] = "Capricorn"  # outsider kept off the pair
    chart = make_chart("Aries", placements)
    found = [
        y
        for y in uk.strict_viparita_raja(chart)
        if y["name"] == "Sarala Yoga (strict Viparita)"
    ]
    assert len(found) == 1
    assert found[0]["relation"] == "mutual exchange"
    assert found[0]["related_lord"] == "Mercury"
    assert found[0]["stronger"] is False

    # A third planet related to either lord breaks exclusivity.
    placements["Jupiter"] = "Pisces"  # Mars aspects Pisces from Virgo
    chart = make_chart("Aries", placements)
    assert not [
        y
        for y in uk.strict_viparita_raja(chart)
        if y["name"] == "Sarala Yoga (strict Viparita)"
    ]


def test_strict_viparita_rejects_plain_occupation():
    placements = dict(ARIES_BASE)
    placements["Mars"] = "Virgo"  # 8th lord in 6th
    placements["Mercury"] = "Taurus"  # no exchange/aspect/conjunction
    chart = make_chart("Aries", placements)
    assert uk.strict_viparita_raja(chart) == []


def test_all_three_dusthana_lords_give_stronger_variant():
    placements = dict(ARIES_BASE)
    placements["Mars"] = "Virgo"  # 8L in 6
    placements["Mercury"] = "Scorpio"  # 6L in 8, exchange with Mars
    placements["Jupiter"] = "Virgo"  # 12L in 6, conjoins Mars
    placements["Saturn"] = "Gemini"  # outsider kept clear of the trio
    chart = make_chart("Aries", placements)
    found = [y for y in uk.strict_viparita_raja(chart) if y.get("stronger")]
    assert len(found) == 1
    assert set(found[0]["lords"]) == {"Mars", "Mercury", "Jupiter"}


def test_special_raja_yoga_and_eighth_eleventh_veto():
    capricorn = {
        "Moon": "Cancer",
        "Mars": "Aries",
        "Mercury": "Virgo",
        "Venus": "Libra",
        "Jupiter": "Pisces",
        "Saturn": "Capricorn",
        "Sun": "Leo",
    }
    result = uk.special_raja_yoga(make_chart("Capricorn", capricorn))
    assert result["present"] is True
    assert result["veto"] is False
    assert "both lords in own signs" in result["satisfied"]

    # Aries lagna: 10th lord Saturn also owns the 11th -> veto.
    result = uk.special_raja_yoga(make_chart("Aries", ARIES_BASE))
    assert result["veto"] is True
    assert result["present"] is False


def test_adhi_yoga_no_malefic_clause():
    placements = dict(ARIES_BASE)
    placements["Mercury"] = "Sagittarius"  # 6th from Moon (Cancer)
    placements["Venus"] = "Capricorn"  # 7th from Moon
    placements["Jupiter"] = "Aquarius"  # 8th from Moon
    placements["Saturn"] = "Taurus"  # keep malefics out of 6/7/8 from Moon
    result = uk.adhi_yoga(make_chart("Aries", placements))
    assert result["present"] is True
    assert result["count"] == 3
    assert result["grade"] == "eminent"

    placements["Mars"] = "Capricorn"
    result = uk.adhi_yoga(make_chart("Aries", placements))
    assert result["malefics"] == ["Mars"]
    assert result["present"] is False


def test_yoga_destruction_flags_are_data_not_predictions():
    placements = dict(ARIES_BASE)
    placements["Sun"] = "Libra"  # Sun debilitated
    placements["Mercury"] = "Cancer"  # Moon is Mercury's enemy
    placements["Venus"] = "Libra"  # combustion with Sun
    placements["Mars"] = "Libra"
    placements["Jupiter"] = "Libra"  # Mars-Jupiter war + Jupiter-Rahu
    placements["Rahu"] = "Libra"
    placements["Saturn"] = "Capricorn"
    chart = make_chart(
        "Aries",
        placements,
        degrees={"Mars": 4.0, "Jupiter": 4.4},
        shadbala={"Mars": 4.2},
    )
    causes = uk.yoga_destruction_causes(chart)
    assert any(f["planet"] == "Sun" for f in causes["debilitation"])
    assert any(f["planet"] == "Mercury" for f in causes["enemy_house"])
    assert any(f["planet"] == "Mars" for f in causes["planetary_war"])
    assert any(f["planet"] == "Jupiter" for f in causes["malefic_association"])
    assert any(f["planet"] == "Venus" for f in causes["combustion"])
    assert any(
        f["planet"] == "Mars" and "4.2" in f["detail"] for f in causes["low_shadbala"]
    )
    assert "causes_present" in causes and causes["causes_present"] > 0
    assert "prediction" not in str(causes).lower()


def test_bhava_sandhi_and_dusthana_lord_flags():
    placements = dict(ARIES_BASE)
    placements["Mercury"] = "Capricorn"  # 6th lord in 10th with 10th lord
    placements["Saturn"] = "Capricorn"
    chart = make_chart(
        "Aries",
        placements,
        degrees={"Saturn": 29.5},
        shadbala={},
    )
    causes = uk.yoga_destruction_causes(chart)
    assert any(f["planet"] == "Saturn" for f in causes["bhava_sandhi"])
    assert any(
        f["planet"] == "Mercury" for f in causes["dusthana_lords_with_kendra_trikona"]
    )
    assert any(f["detail"] == "shadbala not supplied" for f in causes["low_shadbala"])


def test_conjunction_orb_grading_and_spoiled_direction():
    sun = {"name": "Sun", "sidereal_longitude": 100.0}
    moon = {"name": "Moon", "sidereal_longitude": 101.0}
    full = uk.conjunction_orb_grade(sun, moon)
    assert full["status"] == "full"
    assert full["grade"] == 1.0

    saturn = {"name": "Saturn", "sidereal_longitude": 100.0}
    mercury = {"name": "Mercury", "sidereal_longitude": 94.0}
    mid = uk.conjunction_orb_grade(saturn, mercury)
    assert mid["status"] == "applying"
    assert mid["faster"] == "Mercury"
    assert 0.5 < mid["grade"] < 0.6

    fast_ahead = uk.conjunction_orb_grade(
        {"name": "Mercury", "sidereal_longitude": 100.0},
        {"name": "Saturn", "sidereal_longitude": 87.0},
    )
    assert fast_ahead["status"] == "spoiled"
    assert fast_ahead["grade"] == 0.0


def test_moon_application_modifier_uses_orb_and_house():
    chart = make_chart(
        "Aries",
        {"Moon": "Cancer", "Sun": "Leo", "Jupiter": "Capricorn"},
        degrees={"Moon": 5.0, "Jupiter": 4.0},
    )
    by_name = {p["name"]: p for p in chart["planets"]}
    mod = uk.moon_application_modifier(chart, by_name["Sun"], by_name["Jupiter"])
    assert mod["applies"] is True
    assert mod["target"] == "Jupiter"
    assert mod["dignity"] == "own"
    assert mod["strength"] == "strong"
    assert mod["factor"] == pytest.approx(1.5)

    chart = make_chart(
        "Aries",
        {"Moon": "Scorpio", "Sun": "Leo", "Jupiter": "Taurus"},
        degrees={"Moon": 5.0, "Jupiter": 3.0},
    )
    by_name = {p["name"]: p for p in chart["planets"]}
    mod = uk.moon_application_modifier(chart, by_name["Sun"], by_name["Jupiter"])
    assert mod["applies"] is True
    assert mod["strength"] == "weak"
    assert mod["factor"] == 1.0
