"""Hayanaratna chapter 3: annual-chart configurations only.

Run:
    python3 -m pytest -q -p no:cacheprovider tests/test_jyotish_tajika_defects.py
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_tajika_defects as tj  # noqa: E402


def annual(lagna, placements, degrees=None, karya_house=10, **meta):
    degrees = degrees or {}
    houses = [
        {"number": n + 1, "sign": tj.SIGNS[(tj._idx(lagna) + n) % 12]}
        for n in range(12)
    ]
    planets = []
    for name, sign in placements.items():
        p = {
            "name": name,
            "sign": sign,
            "sidereal_longitude": tj.SIGNS.index(sign) * 30 + degrees.get(name, 5.0),
        }
        for key in (
            "retrograde",
            "heliacally_set",
            "heliacally_risen",
            "direct",
            "strong_by_time",
            "in_rahu_mouth_or_tail",
        ):
            if key in meta.get(name, {}):
                p[key] = meta[name][key]
        planets.append(p)
    chart = {
        "chart_type": "annual",
        "ascendant_sign": lagna,
        "houses": houses,
        "planets": planets,
        "karya_house": karya_house,
    }
    chart.update({k: v for k, v in meta.items() if k not in placements})
    return chart


def test_exact_light_orbs_and_direction():
    assert tj.LIGHT_ORBS["Sun"] == 15.0
    assert tj.LIGHT_ORBS["Moon"] == 12.0
    assert tj.LIGHT_ORBS["Mars"] == 8.0
    assert tj.LIGHT_ORBS["Mercury"] == tj.LIGHT_ORBS["Venus"] == 7.0
    assert tj.LIGHT_ORBS["Jupiter"] == tj.LIGHT_ORBS["Saturn"] == 9.0

    mercury = {"name": "Mercury", "sign": "Aries", "sidereal_longitude": 10.0}
    jupiter = {"name": "Jupiter", "sign": "Aries", "sidereal_longitude": 14.0}
    fast, slow = tj._ordered(mercury, jupiter)
    assert fast["name"] == "Mercury"
    app = tj.application(fast, slow)
    assert app["status"] == "ongoing"
    assert app["gap"] == 4.0 and app["orb"] == 7.0
    assert tj.application(jupiter, mercury)["status"] == "separating"


def test_itthasala_forms_and_rejects_separation():
    chart = annual(
        "Aries",
        {"Mercury": "Aries", "Jupiter": "Aries"},
        degrees={"Mercury": 10.0, "Jupiter": 14.0},
    )
    result = tj.itthasala(chart, "Mercury", "Jupiter")
    assert result["present"] is True
    assert result["application"]["status"] == "ongoing"

    chart["planets"][0]["sidereal_longitude"] = 20.0
    assert tj.itthasala(chart, "Mercury", "Jupiter")["present"] is False

    chart["planets"][0]["sidereal_longitude"] = 13.995
    perfected = tj.itthasala(chart, "Mercury", "Jupiter")
    assert perfected["application"]["status"] == "perfected"

    future = annual(
        "Aries",
        {"Mercury": "Aries", "Jupiter": "Taurus"},
        degrees={"Mercury": 29.0, "Jupiter": 1.0},
    )
    assert (
        tj.itthasala(future, "Mercury", "Jupiter")["application"]["status"] == "future"
    )


def test_isarapha_lead_thresholds_and_strength():
    chart = annual(
        "Aries",
        {"Mercury": "Aries", "Jupiter": "Aries"},
        degrees={"Mercury": 20.0, "Jupiter": 14.0},
    )
    result = tj.isarapha(chart, "Mercury", "Jupiter")
    assert result["present"] is True
    assert result["status"] == "isarapha"
    assert result["lead_degrees"] == 6.0
    assert result["twenty_point_strength"] == pytest.approx(6 * 20 / 7, abs=0.01)

    chart["planets"][0]["sidereal_longitude"] = 26.0  # 12 degrees ahead
    assert tj.isarapha(chart, "Mercury", "Jupiter")["status"].startswith("musaripha")

    chart["planets"][0]["sidereal_longitude"] = 16.0  # 2 degrees ahead
    assert tj.isarapha(chart, "Mercury", "Jupiter")["status"] == "isarapha"


def test_ikkavala_and_induvara_placement_bands():
    strong = annual(
        "Aries",
        {
            "Sun": "Aries",
            "Moon": "Taurus",
            "Mars": "Cancer",
            "Mercury": "Leo",
            "Jupiter": "Libra",
            "Venus": "Scorpio",
            "Saturn": "Capricorn",
            "Rahu": "Aquarius",
        },
    )
    assert tj.ikkavala(strong)["primary"] is True
    assert tj.induvara(strong)["present"] is False

    weak = annual(
        "Aries",
        {"Sun": "Gemini", "Moon": "Virgo", "Mars": "Sagittarius", "Mercury": "Pisces"},
    )
    assert tj.induvara(weak)["primary"] is True
    assert tj.ikkavala(weak)["present"] is False

    mixed = annual("Aries", {"Mars": "Aries", "Mercury": "Gemini"})
    assert tj.ikkavala(mixed)["present"] is False
    assert tj.induvara(mixed)["present"] is False


def test_nakta_and_yamaya_light_transfer():
    nakta_chart = annual(
        "Aries",
        {"Mars": "Aries", "Saturn": "Taurus", "Moon": "Cancer"},
        degrees={"Mars": 10.0, "Saturn": 5.0, "Moon": 5.0},
    )
    nakta = tj.nakta(nakta_chart)
    assert nakta["present"] is True
    assert "Moon" in nakta["light_carriers"]

    blocked = annual(
        "Aries",
        {"Mars": "Aries", "Saturn": "Libra", "Moon": "Cancer"},
        degrees={"Mars": 10.0, "Saturn": 10.0, "Moon": 5.0},
    )
    assert tj.nakta(blocked)["present"] is False

    yamaya_chart = annual(
        "Aries",
        {"Mars": "Aries", "Mercury": "Taurus", "Jupiter": "Cancer"},
        degrees={"Mars": 10.0, "Mercury": 10.0, "Jupiter": 5.0},
        karya_lord="Mercury",
    )
    yamaya = tj.yamaya(yamaya_chart)
    assert yamaya["present"] is True
    assert "Jupiter" in yamaya["light_collectors"]


def test_kambula_khallasara_and_gairikambula():
    chart = annual(
        "Aries",
        {"Mars": "Aries", "Mercury": "Aries", "Moon": "Aries"},
        degrees={"Mars": 14.0, "Mercury": 10.0, "Moon": 5.0},
        karya_lord="Mercury",
    )
    kambula = tj.kambula(chart)
    assert kambula["present"] is True
    assert "Mercury" in kambula["moon_applies_to"]

    khallasara = annual(
        "Aries",
        {"Mars": "Aries", "Saturn": "Libra", "Moon": "Scorpio"},
        degrees={"Mars": 10.0, "Saturn": 10.0, "Moon": 10.0},
    )
    result = tj.khallasara(khallasara)
    assert result["aspected"] is False and result["present"] is True

    gairi = annual(
        "Aries",
        {
            "Mars": "Gemini",
            "Saturn": "Sagittarius",
            "Moon": "Cancer",
            "Jupiter": "Cancer",
        },
        degrees={"Mars": 10.0, "Saturn": 10.0, "Moon": 0.0, "Jupiter": 10.0},
        lagna_lord="Mars",
        karya_lord="Saturn",
    )
    result = tj.gairikambula(gairi)
    assert result["present"] is True
    assert result["targets"][0]["planet"] == "Jupiter"


def test_radda_requires_spoiling_condition():
    clean = annual(
        "Aries",
        {"Mercury": "Aries", "Jupiter": "Aries", "Sun": "Taurus"},
        degrees={"Mercury": 10.0, "Jupiter": 14.0, "Sun": 10.0},
    )
    assert tj.radda(clean, "Mercury", "Jupiter")["present"] is False

    clean["planets"][0]["retrograde"] = True
    spoiled = tj.radda(clean, "Mercury", "Jupiter")
    assert spoiled["present"] is True
    assert "retrograde" in spoiled["reasons"]


def test_duhphalikuttha_dignity_gate():
    chart = annual(
        "Aries",
        {"Mercury": "Cancer", "Jupiter": "Pisces"},
        degrees={"Mercury": 5.0, "Jupiter": 10.0},
    )
    result = tj.duhphalikuttha(chart, "Mercury", "Jupiter")
    assert result["present"] is True
    assert result["slower_dignity"] == "own domicile"
    assert result["faster_dignity"] == "no dignity"

    chart["planets"][1]["sign"] = "Capricorn"
    chart["planets"][1]["sidereal_longitude"] = 285.0
    assert tj.duhphalikuttha(chart, "Mercury", "Jupiter")["present"] is False


def test_kuttha_and_duruhpha():
    good = annual(
        "Sagittarius",
        {"Jupiter": "Sagittarius", "Venus": "Gemini"},
        degrees={"Jupiter": 10.0, "Venus": 10.0},
        Jupiter={"heliacally_risen": True, "direct": True, "strong_by_time": True},
    )
    assert tj.kuttha(good, "Jupiter")["present"] is True

    good["planets"].append(
        {
            "name": "Mars",
            "sign": "Sagittarius",
            "sidereal_longitude": 12.0,
        }
    )
    blocked = tj.kuttha(good, "Jupiter")
    assert blocked["present"] is False
    assert any("Mars" in r for r in blocked["reasons"])

    bad_moon = annual(
        "Aries",
        {"Moon": "Scorpio", "Sun": "Aries"},
        degrees={"Moon": 10.0, "Sun": 10.0},
        Moon={"retrograde": True},
    )
    assert tj.duruhpha(bad_moon, "Moon")["present"] is True

    fine_moon = annual(
        "Aries",
        {"Moon": "Leo", "Sun": "Capricorn"},
        degrees={"Moon": 10.0, "Sun": 10.0},
    )
    assert tj.duruhpha(fine_moon, "Moon")["present"] is False


def test_annual_only_guard_and_provenance():
    chart = annual("Aries", {"Mars": "Aries", "Mercury": "Taurus", "Jupiter": "Cancer"})
    outcomes = tj.analyse(chart)
    assert outcomes["scope"] == "annual_only"
    for result in outcomes.values():
        if isinstance(result, dict) and "source" in result:
            assert result["source"].startswith("Hayanaratna ch.3.")
            assert "source:" in result["label"]

    chart["chart_type"] = "natal"
    with pytest.raises(ValueError, match="annual"):
        tj.analyse(chart)
