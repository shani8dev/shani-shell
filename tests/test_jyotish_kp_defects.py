"""KP/modern defect screens: provenance, adverse sets, no predictions."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_kp_defects as k  # noqa: E402


def make_chart(lagna="Aries", positions=None, cusps=None, significators=None, **extra):
    houses = [
        {"house_number": i + 1, "sign": s}
        for i, s in enumerate(
            k.SIGNS[k.SIGNS.index(lagna) :] + k.SIGNS[: k.SIGNS.index(lagna)]
        )
    ]
    planets = []
    for name, value in (positions or {}).items():
        if isinstance(value, tuple):
            sign, degree = value
        else:
            sign, degree = value, 5.0
        planets.append(
            {
                "name": name,
                "sign": sign,
                "sidereal_longitude": k.SIGNS.index(sign) * 30.0 + float(degree),
            }
        )
    chart = {
        "ascendant_sign": lagna,
        "houses": houses,
        "planets": planets,
    }
    if cusps is not None:
        chart["cusps"] = cusps
    if significators is not None:
        chart["significators"] = significators
    chart.update(extra)
    return chart


def test_cusp_adverse_marriage_uses_three_levels_and_adverse_set():
    chart = make_chart(
        cusps={
            7: {
                "sub_lord": "Mars",
                "sub_lord_star_lord": "Saturn",
                "sub_lord_sub_lord": "Rahu",
            }
        },
        significators={
            "Mars": [1, 6, 10, 12],
            "Saturn": [2, 7, 11],
            "Rahu": [6, 8],
        },
    )
    row = k.cusp_adverse_significators(chart, "marriage")
    assert row["levels"] == ["Mars", "Saturn", "Rahu"]
    assert row["adverse_present"] is True
    assert row["adverse_hits"] == [1, 6, 10, 12]
    assert row["required_hits"] == [2, 7, 11]
    assert row["status"] == "mixed"
    assert row["source"] == k.SOURCE_KP
    assert "not a prediction" in row["caveat"]


def test_cusp_adverse_job_and_health_sets():
    job = make_chart(
        cusps={10: {"sub_lord": "Mercury"}},
        significators={"Mercury": [1, 5, 9, 12]},
    )
    row = k.cusp_adverse_significators(job, "job")
    assert row["adverse_hits"] == [1, 5, 9, 12]
    assert row["status"] == "adverse_only"
    health = make_chart(
        cusps={6: {"sub_lord": "Saturn"}},
        significators={"Saturn": [6, 8, 12]},
    )
    assert k.cusp_adverse_significators(health, "health")["adverse_hits"] == [6, 8, 12]


def test_cusp_chain_can_come_from_chart_level_table():
    chart = make_chart(
        cusps={7: {"sub_lord": "Venus"}},
        sub_lord_chains={"Venus": {"star_lord": "Jupiter", "sub_lord": "Moon"}},
        significators={"Venus": [12], "Jupiter": [7], "Moon": [2]},
    )
    row = k.cusp_adverse_significators(chart, "marriage")
    assert row["levels"] == ["Venus", "Jupiter", "Moon"]
    assert row["required_hits"] == [2, 7]
    assert row["adverse_hits"] == [12]


def test_no_cusp_data_is_empty_not_an_error():
    assert k.detect_cusp_adverse_patterns(make_chart()) == []
    assert k.cusp_adverse_significators(make_chart())["status"] == "no_cusp_data"


def test_node_signification_chain_has_no_node_aspects():
    chart = make_chart(
        positions={
            "Rahu": ("Taurus", 5),
            "Sun": ("Taurus", 10),
            "Jupiter": ("Scorpio", 5),
        }
    )
    row = k.node_signification(chart, "Rahu")
    assert row["conjoined"] == ["Sun"]
    assert row["star_lord"] == "Sun"
    assert row["aspecting_planets"] == ["Jupiter"]
    assert row["sign_lord"] == "Venus"
    assert row["node_aspects"] == []
    assert "no node aspects" in row["rule"]


def test_ketu_signification_does_not_use_rahu_as_conjunct():
    chart = make_chart(positions={"Ketu": ("Scorpio", 5), "Rahu": ("Taurus", 5)})
    row = k.node_signification(chart, "Ketu")
    assert row["conjoined"] == []
    assert row["sign_lord"] == "Mars"


def test_ruling_planet_mismatch_reports_missing_and_extra():
    chart = make_chart(
        positions={"Moon": ("Libra", 10)},
        day_lord="Thursday",
        moon_star_lord="Rahu",
        ascendant_star_lord="Mars",
        ruling_planets=["Jupiter", "Rahu", "Venus", "Ketu"],
    )
    row = k.ruling_planet_mismatch(chart)
    assert row["status"] == "mismatch"
    assert row["missing"] == ["Mars"]
    assert row["extra"] == ["Ketu"]
    assert "Ruling planets corroborate timing only" in row["caveat"]


def test_modern_ruling_planet_scheme_adds_sub_lords():
    chart = make_chart(
        positions={"Moon": ("Libra", 10)},
        day_lord="Thursday",
        moon_star_lord="Rahu",
        ascendant_star_lord="Mars",
        moon_sub_lord="Ketu",
        ascendant_sub_lord="Mercury",
        ruling_planets=["Jupiter", "Rahu", "Venus", "Mars", "Ketu", "Mercury"],
    )
    assert k.ruling_planet_mismatch(chart, "modern")["status"] == "ok"


def test_shadbala_thresholds_are_planet_specific_and_exclude_nodes():
    chart = make_chart(
        positions={
            "Mercury": ("Virgo", 20),
            "Mars": ("Aries", 10),
            "Rahu": ("Taurus", 5),
        },
        shadbala={"Mercury": 6.8, "Mars": 5.5, "Rahu": 2.0},
        shadbala_components={
            "Mercury": {
                "sthana": 150,
                "dig": 20,
                "kala": 60,
                "cheshta": 120,
                "ayana": 35,
            }
        },
    )
    row = k.shadbala_defects(chart)
    by_name = {p["planet"]: p for p in row["planets"]}
    assert by_name["Mercury"]["below_minimum"] is True
    assert by_name["Mercury"]["minimum_rupas"] == 7.0
    assert by_name["Mars"]["below_minimum"] is False
    assert "Rahu" not in by_name
    assert row["nodes_excluded"] == ["Rahu", "Ketu"]
    short = {s["component"] for s in by_name["Mercury"]["component_shortfalls"]}
    assert short == {"sthana", "dig"}


def test_arudha_lagna_exception_rule_and_drain_flag():
    chart = make_chart(
        positions={"Mars": ("Cancer", 10), "Saturn": ("Gemini", 10)},
    )
    assert k.arudha_lagna_sign(chart) == "Cancer"
    row = k.arudha_defects(chart)
    assert row["house_from_lagna"] == 4
    assert "malefic_conjunct_al" in row["flags"]
    assert "malefic_in_12th_from_al" in row["flags"]
    assert row["malefics_in_12th_from_al"] == ["Saturn"]
    assert "Jaimini, not KP" in row["caveat"]


def test_arudha_lord_in_lagna_moves_to_tenth():
    chart = make_chart(positions={"Mars": ("Aries", 12)})
    assert k.arudha_lagna_sign(chart) == "Capricorn"


def test_arudha_rejects_impossible_house_from_explicit_input():
    chart = make_chart(arudha_lagna="Aries")
    assert "impossible_al_house" in k.arudha_defects(chart)["flags"]


def test_chara_karakas_eight_scheme_ranks_rahu_backward():
    chart = make_chart(
        positions={
            "Saturn": ("Capricorn", 28),
            "Mercury": ("Virgo", 25),
            "Mars": ("Scorpio", 22),
            "Venus": ("Libra", 19),
            "Moon": ("Cancer", 16),
            "Jupiter": ("Sagittarius", 11),
            "Sun": ("Aries", 6),
            "Rahu": ("Gemini", 7),
        }
    )
    ranking = k.chara_karakas(chart, "8")
    assert [(r["role"], r["planet"]) for r in ranking[:3]] == [
        ("Atmakaraka", "Saturn"),
        ("Amatyakaraka", "Mercury"),
        ("Bhratrikaraka", "Rahu"),
    ]
    assert ranking[-1] == {"role": "Darakaraka", "planet": "Sun", "degree": 6.0}


def test_chara_karakas_seven_scheme_excludes_both_nodes():
    chart = make_chart(
        positions={
            "Saturn": ("Capricorn", 28),
            "Mercury": ("Virgo", 25),
            "Mars": ("Scorpio", 22),
            "Venus": ("Libra", 19),
            "Moon": ("Cancer", 16),
            "Jupiter": ("Sagittarius", 11),
            "Sun": ("Aries", 6),
            "Rahu": ("Gemini", 7),
            "Ketu": ("Sagittarius", 25),
        }
    )
    ranking = k.chara_karakas(chart, "7")
    assert len(ranking) == 7
    assert all(r["planet"] not in ("Rahu", "Ketu") for r in ranking)


def test_debilitated_atmakaraka_is_flagged_without_prediction():
    chart = make_chart(
        positions={
            "Sun": ("Libra", 29),
            "Moon": ("Cancer", 10),
            "Mars": ("Aries", 5),
            "Mercury": ("Virgo", 4),
            "Jupiter": ("Sagittarius", 3),
            "Venus": ("Taurus", 2),
            "Saturn": ("Capricorn", 1),
        }
    )
    row = k.chara_karaka_defects(chart)
    assert row["ranked"][0]["role"] == "Atmakaraka"
    assert "debilitated" in row["defects"][0]["flags"]
    assert "Jaimini, not KP" in row["caveat"]


def test_all_detectors_carry_provenance_and_no_event_claims():
    chart = make_chart(
        positions={
            "Rahu": ("Taurus", 5),
            "Ketu": ("Scorpio", 5),
            "Mars": ("Cancer", 10),
            "Sun": ("Leo", 12),
            "Mercury": ("Virgo", 20),
            "Moon": ("Libra", 10),
        },
        cusps={7: {"sub_lord": "Mars"}},
        significators={"Mars": [1, 6, 10, 12]},
        day_lord="Thursday",
        moon_star_lord="Rahu",
        ascendant_star_lord="Mars",
        ruling_planets=["Jupiter", "Rahu", "Venus", "Mars"],
        shadbala={"Mercury": 6.8},
    )
    result = k.detect_all_kp_modern_defects(chart)
    assert result["system"] == "KP / modern"
    for key in (
        "cusp_adverse",
        "node_signification",
        "node_defects",
        "ruling_planets",
        "shadbala",
        "arudha",
        "chara_karaka",
    ):
        assert key in result
    assert result["node_signification"]
    assert result["cusp_adverse"]
    text = str(result)
    for word in ("will die", "death", "will become blind"):
        assert word not in text.lower()
    for section in (
        result["shadbala"],
        result["arudha"],
        result["chara_karaka"],
        result["ruling_planets"],
    ):
        assert "source" in section and "confidence" in section and "caveat" in section
