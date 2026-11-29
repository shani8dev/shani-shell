"""Divisional and panchanga defect patterns are exact and provenance-tagged.

The detectors are data-only: they never assert death, widowhood or any other
outcome. Every emitted line names a source and a confidence level.
"""

import ast
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_varga_defects as vd  # noqa: E402


SIGNS = vd.SIGNS


def planet(name, sign, degree):
    lon = SIGNS.index(sign) * 30.0 + degree
    return {
        "name": name,
        "sign": sign,
        "sidereal_longitude": lon,
        "degree": int(degree),
        "minute": int(round((degree % 1) * 60)),
    }


def chart(planets, lagna="Aries", ascendant=None):
    data = {
        "planets": list(planets),
        "ascendant_sign": lagna,
        "houses": [{"sign": s} for s in SIGNS],
    }
    if ascendant is not None:
        data["ascendant"] = ascendant
    return data


def test_module_uses_only_stdlib():
    tree = ast.parse((ROOT / "bridge" / "jyotish_varga_defects.py").read_text())
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"__future__"}


def test_vargottama_degree_bands_are_exact():
    chara, fixed, dual = (
        vd.VARGOTTAMA_BANDS["chara"],
        vd.VARGOTTAMA_BANDS["fixed"],
        vd.VARGOTTAMA_BANDS["dual"],
    )
    assert chara == pytest.approx((0.0, 10.0 / 3.0))
    assert fixed == pytest.approx((40.0 / 3.0, 50.0 / 3.0))
    assert dual == pytest.approx((80.0 / 3.0, 30.0))


def test_necha_vargottama_is_flagged():
    c = chart(
        [planet("Saturn", "Aries", 1.0), planet("Sun", "Libra", 10.0)],
        lagna="Leo",
    )
    lines = vd.vargottama_failures(c)
    assert any("Neecha Vargottama: Saturn in Aries" in line for line in lines)
    assert any("confidence: high" in line for line in lines)


def test_weak_vargottama_in_enemy_sign():
    c = chart([planet("Jupiter", "Taurus", 14.0), planet("Sun", "Scorpio", 10.0)])
    lines = vd.vargottama_failures(c)
    assert any("Weak Vargottama: Jupiter in enemy sign Taurus" in x for x in lines)


def test_non_vargottama_rising_navamsa_is_flagged_not_interpreted():
    c = chart([], lagna="Aries", ascendant=100.0)
    c["vargas"] = {"Ascendant": {"D9 (Navamsha)": {"sign": "Cancer"}}}
    lines = vd.vargottama_failures(c)
    assert any(
        "Non-Vargottama rising Navamsa (Aries rasi, Cancer navamsa)" in x for x in lines
    )
    assert not any("thief" in x or "king" in x for x in lines)


def test_pushkara_table_follows_element_trines_and_exact_signs():
    assert vd._pushkara_numbers("Aries") == frozenset({7, 9})
    assert vd._pushkara_numbers("Taurus") == frozenset({3, 5})
    assert vd._pushkara_numbers("Gemini") == frozenset({6, 8})
    assert vd._pushkara_numbers("Cancer") == frozenset({1, 3})
    cases = (
        (21.5, "Aries", "Libra"),
        (7.5, "Taurus", "Pisces"),
        (18.0, "Gemini", "Pisces"),
        (1.5, "Cancer", "Cancer"),
    )
    for degree, sign, navamsa_sign in cases:
        lon = SIGNS.index(sign) * 30.0 + degree
        assert vd._navamsha_sign(lon) == navamsa_sign
    assert vd.PUSHKARA_DEGREES[:4] == (21.0, 14.0, 24.0, 7.0)


def test_pushkara_jupiter_in_dusthana_is_mixed_not_purely_benefic():
    # Libra lagna; Jupiter in Cancer (10th) with Kanya navamsa (12th).
    c = chart(
        [planet("Jupiter", "Cancer", 7.5), planet("Sun", "Aries", 5.0)], lagna="Libra"
    )
    lines = vd.pushkara_navamsa_defects(c)
    assert any("Pushkara-in-dusthana pattern" in x for x in lines)
    assert any("Deva Keralam 2 p.85 v.77" in x for x in lines)
    assert not any("bereavement" in x or "son" in x for x in lines)


def test_pushkaramsa_single_degree_detected():
    c = chart([planet("Moon", "Aries", 21.0), planet("Sun", "Libra", 10.0)])
    lines = vd.pushkara_navamsa_defects(c)
    assert any("Pushkaramsa degree: Moon at 21 deg Aries" in x for x in lines)


def test_d9_lagna_affliction_is_low_confidence():
    c = chart(
        [planet("Rahu", "Aries", 2.0), planet("Sun", "Libra", 10.0)],
        lagna="Aries",
        ascendant=1.0,
    )
    lines = vd.divisional_afflictions(c)
    assert any("D9 Lagna afflicted by Rahu" in x for x in lines)
    assert any("confidence: low" in x for x in lines)


def test_d10_affliction_of_tenth_lord():
    c = chart([planet("Saturn", "Aries", 1.0), planet("Sun", "Libra", 10.0)])
    lines = vd.divisional_afflictions(c)
    assert any("D10 affliction: 10th lord Saturn in Aries" in x for x in lines)


def test_lagna_gandanta_uses_half_ghati_equals_three_degrees():
    end = vd.gandanta_defects(chart([], lagna="Pisces", ascendant=359.0))
    start = vd.gandanta_defects(chart([], lagna="Aries", ascendant=2.0))
    safe = vd.gandanta_defects(chart([], lagna="Pisces", ascendant=350.0))
    assert any("Lagna Gandanta: ascendant at end of Pisces" in x for x in end)
    assert any("last 0.5 ghati = 3 deg" in x for x in end)
    assert any("Lagna Gandanta: ascendant at start of Aries" in x for x in start)
    assert not any("Lagna Gandanta" in x for x in safe)


def test_tithi_gandanta_uses_panchanga_ghatis_when_given():
    c = chart([planet("Sun", "Aries", 0.0), planet("Moon", "Taurus", 20.0)])
    poorna = vd.gandanta_defects(c, {"tithi_number": 5, "tithi_ghati_remaining": 1.5})
    nanda = vd.gandanta_defects(c, {"tithi_number": 6, "tithi_ghati_elapsed": 1.0})
    assert any("Tithi Gandanta: end of Poorna tithi 5" in x for x in poorna)
    assert any("1.50 ghati remaining" in x for x in poorna)
    assert any("Tithi Gandanta: start of Nanda tithi 6" in x for x in nanda)


def test_tithi_gandanta_degree_fallback_is_labelled():
    c = chart([planet("Sun", "Aries", 0.0), planet("Moon", "Aries", 11.7)])
    lines = vd.gandanta_defects(c, {"tithi_number": 5})
    assert any(
        "end of Poorna tithi 5" in x and "mean-degree fallback" in x for x in lines
    )


def test_nakshatra_gandanta_and_abhukta_mula_ghati_windows():
    c = chart([planet("Moon", "Scorpio", 25.0), planet("Sun", "Aries", 0.0)])
    jyeshtha = vd.gandanta_defects(
        c,
        {
            "nakshatra_index": 17,
            "nakshatra_ghati_remaining": 2.0,
            "nakshatra_ghati_elapsed": 40.0,
        },
    )
    mula = vd.gandanta_defects(
        c,
        {
            "nakshatra_index": 18,
            "nakshatra_ghati_remaining": 50.0,
            "nakshatra_ghati_elapsed": 1.0,  # inside both 2-ghati Gandanta and 8-ghati Abhukta
        },
    )
    assert any("Nakshatra Gandanta: end of Jyeshtha" in x for x in jyeshtha)
    assert any("Abhukta Mula: last 6 ghati of Jyeshtha" in x for x in jyeshtha)
    assert any("Nakshatra Gandanta: start of Mula" in x for x in mula)
    assert any("Abhukta Mula: first 8 ghati of Mula" in x for x in mula)


def test_abhukta_mula_degree_fallback_stays_at_jyeshtha_mula_junction():
    # 239.5 deg is inside the last 6 ghati of Jyeshtha but outside the
    # 2-ghati Nakshatra Gandanta window.
    c = chart([planet("Moon", "Scorpio", 29.5), planet("Sun", "Aries", 0.0)])
    lines = vd.gandanta_defects(c)
    assert any("Abhukta Mula: last 6 ghati of Jyeshtha" in x for x in lines)
    assert not any("Nakshatra Gandanta" in x for x in lines)


def test_amavasya_and_purnima_birth_patterns():
    c = chart([planet("Sun", "Aries", 0.0), planet("Moon", "Aries", 0.0)])
    assert any(
        "Amavasya birth pattern" in x
        for x in vd.amavasya_purnima_birth(c, {"tithi_number": 30})
    )
    purnima = vd.amavasya_purnima_birth(c, {"tithi_number": 15, "paksha": "Shukla"})
    assert any("Purnima birth pattern" in x for x in purnima)
    assert any("confidence: low" in x for x in purnima)


def test_adhika_masa_flag_is_low_confidence_and_not_a_sourced_defect():
    lines = vd.adhika_masa_birth({"adhika_masa": True})
    assert any("Adhika masa birth flag" in x for x in lines)
    assert any("no defect verse found" in x for x in lines)
    assert vd.adhika_masa_birth({"adhika_masa": False}) == []


def test_ganda_mula_table_and_excluded_phaladeepika_table():
    c = chart([planet("Moon", "Sagittarius", 0.5), planet("Sun", "Aries", 0.0)])
    lines = vd.nakshatra_defect_tables(c)
    assert any("Ganda Mula nakshatra: Moon in Mula" in x for x in lines)
    assert "Phaladeepika XII female-birth nakshatras" in vd.EXCLUDED_TABLES
    assert (
        "deterministic"
        in vd.EXCLUDED_TABLES["Phaladeepika XII female-birth nakshatras"]
    )


def test_every_line_has_provenance_and_no_outcome_claims():
    c = chart(
        [
            planet("Saturn", "Aries", 1.0),
            planet("Rahu", "Aries", 2.0),
            planet("Sun", "Libra", 10.0),
            planet("Moon", "Scorpio", 29.5),
        ],
        lagna="Aries",
        ascendant=359.0,
    )
    panchanga = {
        "tithi_number": 30,
        "nakshatra_index": 17,
        "nakshatra_ghati_remaining": 2.0,
        "nakshatra_ghati_elapsed": 40.0,
        "adhika_masa": True,
    }
    lines = vd.detect_all_varga_defects(c, panchanga)
    assert lines
    forbidden = ("death", "die", "widow", "blind", "bereavement", "cause the")
    for line in lines:
        assert "source:" in line and "confidence:" in line
        assert vd.CAVEAT in line
        assert not any(word in line.lower() for word in forbidden)


def test_detectors_do_not_mutate_the_chart():
    c = chart(
        [planet("Jupiter", "Cancer", 7.5), planet("Moon", "Scorpio", 29.5)],
        lagna="Libra",
    )
    snapshot = copy.deepcopy(c)
    vd.detect_all_varga_defects(c, {"adhika_masa": True})
    assert c == snapshot
