"""Classical yogas and house occupants are computed, never guessed.

Rules from BPHS / Phaladeepika as implemented in ``astronomy.classical_yogas``:
Neecha Bhanga, Harsha/Sarala/Vimala (Vipreet), kendra-trikona Raja Yoga and
Dhana Yoga. The old engine printed "check ..." placeholders; these tests refuse
to let them come back.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import astronomy as a  # noqa: E402

SHRINIVAS = ("1997-08-17T17:41:00Z", 17.04899, 75.21771)  # Aries lagna
VISHAL = ("1996-05-18T13:29:00Z", 16.91875, 74.06906)  # Scorpio lagna

PLACEHOLDERS = (
    "check kendra/trikona lords",
    "check 2nd/11th lords",
    "check 6th/8th/12th lords",
    "Neecha Bhanga possible for",
)


def test_planets_have_house_and_bhava_lists_occupants():
    chart = a.compute_full_chart_v2(*SHRINIVAS)
    assert all(1 <= p["house"] <= 12 for p in chart["planets"])
    # Aries lagna: Leo is the 5th house; natal Sun is in Leo.
    assert "Sun" in chart["bhava_analysis"]["House_5"]["planets"]
    assert "Moon" in chart["bhava_analysis"]["House_10"]["planets"]


def test_no_placeholder_yoga_strings_are_emitted():
    for birth in (SHRINIVAS, VISHAL):
        chart = a.compute_full_chart_v2(*birth)
        text = "\n".join(chart["vishesha_yogas"])
        for marker in PLACEHOLDERS:
            assert marker not in text


def test_neecha_bhanga_is_detected_for_shrinivas():
    chart = a.compute_full_chart_v2(*SHRINIVAS)
    yogas = chart["vishesha_yogas"]
    assert any(y.startswith("Neecha Bhanga Raja Yoga (Venus;") for y in yogas)
    assert any(y.startswith("Neecha Bhanga Raja Yoga (Jupiter;") for y in yogas)


def test_vipreet_raja_yogas_are_detected_for_vishal():
    chart = a.compute_full_chart_v2(*VISHAL)
    yogas = chart["vishesha_yogas"]
    assert any(y.startswith("Harsha Yoga (Mars,") for y in yogas)
    assert any(y.startswith("Sarala Yoga (Mercury,") for y in yogas)
    assert any(y.startswith("Vimala Yoga (Venus,") for y in yogas)


def test_raja_yoga_is_detected_for_shrinivas():
    chart = a.compute_full_chart_v2(*SHRINIVAS)
    assert any(y.startswith("Raja Yoga (") for y in chart["vishesha_yogas"])


def test_classical_yogas_need_houses():
    chart = a.compute_chart(*SHRINIVAS)
    assert a.classical_yogas(chart["planets"]) == []


def test_mahapurusha_yogas_use_their_classical_names():
    for birth in (SHRINIVAS, VISHAL, ("1990-01-01T06:30:00Z", 18.5204, 73.8567)):
        yogas = a.compute_full_chart_v2(*birth)["vishesha_yogas"]
        assert not any("Mahapurusha Yoga (" in y for y in yogas)
    assert set(a.MAHAPURUSHA_NAMES) == {"Mars", "Mercury", "Jupiter", "Venus", "Saturn"}


def test_chart_carries_classical_doshas():
    chart = a.compute_full_chart_v2(*SHRINIVAS)
    doshas = chart["doshas"]
    for key in ("grahan_dosha", "pitru_dosha", "gandanta", "kemadruma"):
        assert key in doshas and "present" in doshas[key]


def test_classicaldoshas_bridge_action():
    bridge = ROOT / "bridge" / "kundali.py"
    birth = ("1990-01-01T06:30:00Z", "18.5204", "73.8567")
    result = subprocess.run(
        [sys.executable, str(bridge), "run", "classicaldoshas", *birth],
        capture_output=True,
        text=True,
        timeout=60,
    )
    data = json.loads(result.stdout)
    assert result.returncode == 0
    assert "Classical Doshas:" in data["text"]
    assert "grahan_dosha" in data["text"]


def test_moon_yogas_exclude_sun_and_nodes():
    houses = [{"sign": s} for s in a.SIGNS[:12]]
    planets = [
        {"name": "Moon", "sign": "Aries", "sidereal_longitude": 0.0},
        {"name": "Sun", "sign": "Taurus", "sidereal_longitude": 35.0},
        {"name": "Rahu", "sign": "Pisces", "sidereal_longitude": 335.0},
    ]
    yogas = a.classical_yogas(planets, houses)
    assert not any(y.startswith(("Sunapha", "Anapha", "Durudhara")) for y in yogas)
    assert any(y.startswith("Kemadruma Yoga (no planet in 2nd/12th") for y in yogas)


def test_kemadruma_checks_aspects_and_names_the_check_honestly():
    houses = [{"sign": s} for s in a.SIGNS[:12]]
    planets = [
        {"name": "Moon", "sign": "Aries", "sidereal_longitude": 0.0},
        {"name": "Jupiter", "sign": "Libra", "sidereal_longitude": 185.0},
    ]
    assert not any(
        y.startswith("Kemadruma") for y in a.classical_yogas(planets, houses)
    )


def test_lakshmi_variants_are_named_and_provenanced():
    for birth in (SHRINIVAS, VISHAL):
        yogas = a.compute_full_chart_v2(*birth)["vishesha_yogas"]
        for y in yogas:
            if y.startswith("Lakshmi Yoga"):
                assert "9th lord rule" in y or "Venus rule" in y
                assert "source:" in y and "confidence:" in y
    assert not any("Lakshmi Yoga (9th lord exalted/own" in y for y in yogas)


def test_strict_vipreet_and_gaja_kesari_variants_carry_sources():
    for birth in (SHRINIVAS, VISHAL):
        yogas = a.compute_full_chart_v2(*birth)["vishesha_yogas"]
        for y in yogas:
            if "strict" in y:
                assert "source:" in y and "confidence:" in y


def test_mahapurusha_moolatrikona_is_tagged_as_a_variant():
    for birth in (SHRINIVAS, VISHAL, ("1990-01-01T06:30:00Z", 18.5204, 73.8567)):
        for y in a.compute_full_chart_v2(*birth)["vishesha_yogas"]:
            if "Moolatrikona" in y:
                assert "variant" in y and "source:" in y


def test_classical_doshas_carry_cancellations_and_effective():
    doshas = a.classical_doshas(a.compute_full_chart_v2(*SHRINIVAS))
    for item in doshas.values():
        assert {
            "present",
            "reasons",
            "cancellations",
            "cancelled",
            "effective",
        } <= item.keys()
        assert item["cancelled"] == bool(item["cancellations"])
        assert item["effective"] == (item["present"] and not item["cancellations"])
        for reason in item["cancellations"]:
            assert "source:" in reason and "confidence:" in reason
