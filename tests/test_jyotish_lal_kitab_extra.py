"""Extra Lal Kitab defect rules: fixed houses, provenance, no predictions."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_lal_kitab_extra as lk  # noqa: E402


def make_chart(positions=None, lagna="Pisces"):
    """Lagna is deliberately unrelated: Lal Kitab counts Aries as house 1."""
    planets = []
    for name, sign in (positions or {}).items():
        planets.append(
            {
                "name": name,
                "sign": sign,
                "sidereal_longitude": lk.SIGNS.index(sign) * 30.0 + 5.0,
            }
        )
    return {
        "ascendant_sign": lagna,
        "houses": [{"house_number": i + 1, "sign": s} for i, s in enumerate(lk.SIGNS)],
        "planets": planets,
    }


def test_fixed_house_model_is_isolated_from_lagna():
    chart = make_chart({"Mars": "Aries"}, lagna="Pisces")
    line = lk.mangal_bad_classification(chart)[0]
    assert "Mars in house 1" in line
    assert "Aries" not in line.split(";")[0] or "house 1" in line


def test_kayam_positive_negative_and_cancellation():
    positive = make_chart({"Sun": "Aries", "Moon": "Aries"})
    assert lk.kayam_status(positive)["Sun"]["kayam"] is True
    assert lk.kayam_defects(positive) == []

    broken = make_chart({"Sun": "Aries", "Venus": "Aries"})
    assert lk.kayam_status(broken)["Sun"]["kayam"] is False
    assert any("Kayam broken for Sun" in x for x in lk.kayam_defects(broken))

    cancelled = make_chart({"Sun": "Aries", "Rahu": "Aries", "Ketu": "Aries"})
    assert cancelled["planets"]
    assert lk.kayam_status(cancelled)["Sun"]["cancellations"]
    assert not any("Kayam broken for Sun" in x for x in lk.kayam_defects(cancelled))
    assert any("cancelled:" in x for x in lk.enemy_table_defects(cancelled))


def test_enemy_table_directional_aspect():
    # Mercury in house 9; Jupiter (its enemy) sits in house 3, which sights 9.
    chart = make_chart({"Mercury": "Sagittarius", "Jupiter": "Gemini"})
    lines = lk.enemy_table_defects(chart)
    assert any("pressure on Mercury" in x and "aspect Jupiter" in x for x in lines)
    assert not any("pressure on Jupiter" in x for x in lines)


def test_manusia_full_pair_table_and_negatives():
    chart = make_chart({"Sun": "Taurus", "Mercury": "Taurus", "Saturn": "Taurus"})
    lines = lk.manusia_artificial_planets(chart)
    assert any("Mars (Nek)" in x and "Sun+Mercury" in x for x in lines)
    assert any("Mars (Bad)" in x and "Sun+Saturn" in x for x in lines)
    assert any("Rahu Neecha" in x and "Sun+Saturn" in x for x in lines)
    assert len(lk.MANUSIA_PAIRS) == 13
    assert lk.manusia_artificial_planets(make_chart({"Sun": "Taurus"})) == []


def test_sleeping_planet_and_sleeping_houses():
    chart = make_chart({"Mars": "Taurus"})  # house 2 sights empty house 6
    assert any("sleeping planet: Mars" in x for x in lk.sleeping_planets(chart))
    assert "sleeping house 1" in " ".join(lk.sleeping_houses(chart))
    assert any("sleeping teva" in x for x in lk.sleeping_houses(chart))
    awake = make_chart({"Mars": "Taurus", "Moon": "Virgo"})  # house 6 occupied
    assert not any("sleeping planet: Mars" in x for x in lk.sleeping_planets(awake))


def test_nabalig_strict_loose_and_age_caution():
    strict = make_chart({"Venus": "Taurus", "Rahu": "Virgo"})
    assert any("strict" in x for x in lk.nabalig_teva(strict))
    assert any("before 12" in x for x in lk.nabalig_teva(strict, age=8))
    assert not any("before 12" in x for x in lk.nabalig_teva(strict, age=28))
    loose = make_chart({"Mercury": "Aries"})
    assert any("variant" in x for x in lk.nabalig_teva(loose))
    blocked = make_chart({"Sun": "Aries"})
    assert lk.nabalig_teva(blocked) == []


def test_maturity_age_rules_only_at_or_after_due_age():
    chart = make_chart({"Mars": "Gemini", "Saturn": "Sagittarius"})
    assert lk.maturity_age_rules(chart, 25) == []
    assert any("maturity age: Mars 28" in x for x in lk.maturity_age_rules(chart, 28))


def test_mangal_badd_nek_and_mixed():
    badd = make_chart({"Mars": "Aries", "Saturn": "Aries"})
    assert "Mangal Badd" in lk.mangal_bad_classification(badd)[0]
    nek = make_chart({"Mars": "Aries", "Sun": "Aries"})
    assert "Mangal Nek" in lk.mangal_bad_classification(nek)[0]
    mixed = make_chart({"Mars": "Aries", "Sun": "Aries", "Mercury": "Aries"})
    line = lk.mangal_bad_classification(mixed)[0]
    assert "mixed" in line and "cancellations:" in line
    assert lk.mangal_bad_classification(make_chart({})) == []


def test_health_house_rules_are_themes_not_diagnoses():
    chart = make_chart(
        {
            "Jupiter": "Virgo",
            "Rahu": "Sagittarius",
            "Sun": "Pisces",
            "Mercury": "Pisces",
        }
    )
    lines = lk.health_house_rules(chart)
    text = " ".join(lines)
    assert "Jupiter health theme: Jupiter in house 6" in text
    assert "Rahu health theme: Rahu in 9 with empty house 1" in text
    assert "Sun-Mercury health theme: conjunction in house 12" in text
    assert all("not a medical diagnosis" in x for x in lines)
    assert lk.health_house_rules(make_chart({})) == []


def test_all_lines_carry_source_confidence_and_caveat():
    chart = make_chart(
        {
            "Sun": "Aries",
            "Venus": "Aries",
            "Mars": "Taurus",
            "Mercury": "Taurus",
            "Jupiter": "Virgo",
            "Rahu": "Sagittarius",
        }
    )
    lines = lk.detect_all_lal_kitab_extra(chart)
    assert lines
    for line in lines:
        assert "source: " + lk.SOURCE in line
        assert "confidence:" in line
        assert "not a prediction" in line or "not a medical diagnosis" in line
        assert "will die" not in line.lower()
        assert "will become blind" not in line.lower()
