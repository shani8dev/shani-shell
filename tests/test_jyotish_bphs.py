"""Focused tests for the pure BPHS-only yoga detectors.

Each rule gets a known-positive and a known-negative chart. Charts are built
by hand from whole-sign placements; nothing here computes ephemeris data.
"""

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_bphs as bphs  # noqa: E402

BASE = {
    "Sun": "Leo",
    "Moon": "Gemini",
    "Mars": "Scorpio",
    "Mercury": "Virgo",
    "Jupiter": "Sagittarius",
    "Venus": "Taurus",
    "Saturn": "Capricorn",
    "Rahu": "Aquarius",
    "Ketu": "Leo",
}


def chart(lagna="Aries", **placements):
    """Whole-sign chart. A placement is 'Sign' or ('Sign', degrees_in_sign)."""
    positions = dict(BASE)
    positions.update(placements)
    houses = [
        {
            "house_number": i + 1,
            "sign": bphs.SIGNS[(bphs.SIGN_INDEX[lagna] + i) % 12],
        }
        for i in range(12)
    ]
    planets = []
    for name, placement in positions.items():
        sign, degree = placement if isinstance(placement, tuple) else (placement, 5.0)
        planets.append(
            {
                "name": name,
                "sign": sign,
                "degree": int(degree),
                "minute": 0,
                "sidereal_longitude": bphs.SIGN_INDEX[sign] * 30 + degree,
            }
        )
    return {"ascendant_sign": lagna, "houses": houses, "planets": planets}


def lines(result):
    return "\n".join(result)


def test_amala_positive_and_negative():
    positive = chart(lagna="Aries", Jupiter="Capricorn", Saturn="Aquarius")
    assert any("Amala Yoga (BPHS 36.5-6" in line for line in bphs.amala_yoga(positive))
    negative = chart(lagna="Aries", Jupiter="Capricorn", Mars="Capricorn")
    assert bphs.amala_yoga(negative) == []


def test_parvatha_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Moon="Aries",
        Jupiter="Cancer",
        Venus="Libra",
        Mercury="Capricorn",
        Sun="Leo",
        Mars="Sagittarius",
        Saturn="Virgo",
        Rahu="Pisces",
        Ketu="Gemini",
    )
    assert bphs.parvatha_yoga(positive)
    negative = chart(
        **dict(
            [
                (key, value)
                for key, value in {
                    "Moon": "Aries",
                    "Jupiter": "Cancer",
                    "Venus": "Libra",
                    "Mercury": "Capricorn",
                    "Saturn": "Libra",
                    "Rahu": "Pisces",
                    "Ketu": "Gemini",
                }.items()
            ]
        )
    )
    assert bphs.parvatha_yoga(negative) == []


def test_strict_gaja_kesari_positive():
    chart_data = chart(
        lagna="Aries",
        Moon="Aries",
        Jupiter="Cancer",
        Venus="Cancer",
        Mercury="Virgo",
        Saturn="Capricorn",
    )
    result = bphs.gaja_kesari_yoga(chart_data)
    assert any("Gaja Kesari Yoga (BPHS 36.3-4" in line for line in result)
    assert "kendra from Lagna" in lines(result)


def test_strict_gaja_kesari_rejects_debilitation_and_enemy_sign():
    debilitated = chart(
        lagna="Libra", Moon="Libra", Jupiter="Capricorn", Venus="Capricorn"
    )
    assert bphs.gaja_kesari_yoga(debilitated) == []
    enemy = chart(
        lagna="Sagittarius", Moon="Sagittarius", Jupiter="Gemini", Venus="Gemini"
    )
    assert bphs.gaja_kesari_yoga(enemy) == []


def test_strict_gaja_kesari_rejects_missing_benefic_aspect():
    chart_data = chart(
        lagna="Aries",
        Moon="Aries",
        Jupiter="Cancer",
        Venus="Gemini",
        Mercury="Virgo",
        Saturn="Capricorn",
        Ketu="Sagittarius",
    )
    assert bphs.gaja_kesari_yoga(chart_data) == []


def test_kahala_positive_and_negative():
    positive = chart(lagna="Aries", Moon="Aries", Jupiter="Libra")
    assert any("Kahala Yoga (BPHS 36.9" in line for line in bphs.kahala_yoga(positive))
    negative = chart(lagna="Aries", Moon="Aries", Jupiter="Gemini")
    assert bphs.kahala_yoga(negative) == []


def test_chamara_positive_and_negative():
    positive = chart(lagna="Aries", Mars="Capricorn", Jupiter="Cancer")
    assert any(
        "Chamara Yoga (BPHS 36.11" in line for line in bphs.chamara_yoga(positive)
    )
    negative = chart(lagna="Aries", Mars="Capricorn", Jupiter="Leo")
    assert not any("36.11" in line for line in bphs.chamara_yoga(negative))


def test_sankha_positive_and_negative():
    positive = chart(lagna="Aries", Sun="Libra", Mercury="Libra")
    assert any("Sankha Yoga (BPHS 36.13" in line for line in bphs.sankha_yoga(positive))
    negative = chart(lagna="Aries", Sun="Leo", Mercury="Virgo")
    assert bphs.sankha_yoga(negative) == []


def test_bheri_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Sun="Pisces",
        Moon="Aries",
        Venus="Taurus",
        Mercury="Libra",
        Jupiter="Sagittarius",
    )
    assert any("Bheri Yoga (BPHS 36.15" in line for line in bphs.bheri_yoga(positive))
    negative = chart(
        lagna="Aries",
        Sun="Leo",
        Moon="Aries",
        Venus="Taurus",
        Mercury="Libra",
        Jupiter="Sagittarius",
    )
    assert bphs.bheri_yoga(negative) == []


def test_mridanga_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Mars="Scorpio",
        Sun="Leo",
        Moon="Aries",
        Mercury="Libra",
        Jupiter="Sagittarius",
        Venus="Taurus",
        Saturn="Capricorn",
    )
    assert bphs.mridanga_yoga(positive)
    negative = chart(
        lagna="Aries",
        Mars="Scorpio",
        Sun="Leo",
        Moon="Aries",
        Mercury="Libra",
        Jupiter="Sagittarius",
        Venus="Gemini",
        Saturn="Capricorn",
    )
    assert bphs.mridanga_yoga(negative) == []


def test_srinatha_positive_and_negative():
    positive = chart(lagna="Sagittarius", Mercury="Virgo", Sun="Virgo")
    assert any(
        "Srinatha Yoga (BPHS 36.18" in line for line in bphs.srinatha_yoga(positive)
    )
    negative = chart(lagna="Sagittarius", Mercury="Virgo", Sun="Leo")
    assert bphs.srinatha_yoga(negative) == []


def test_sarada_positive_and_negative():
    positive = chart(lagna="Aries", Saturn="Leo", Mercury="Libra", Sun="Leo")
    assert any("Sarada Yoga (BPHS 36.19" in line for line in bphs.sarada_yoga(positive))
    negative = chart(lagna="Aries", Saturn="Leo", Mercury="Virgo", Sun="Leo")
    assert not any("36.19" in line for line in bphs.sarada_yoga(negative))


def test_matsya_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Jupiter="Sagittarius",
        Moon="Aries",
        Venus="Leo",
        Sun="Leo",
        Saturn="Cancer",
        Mars="Scorpio",
        Mercury="Virgo",
        Rahu="Aquarius",
        Ketu="Pisces",
    )
    assert bphs.matsya_yoga(positive)
    negative = chart(
        lagna="Aries",
        Jupiter="Sagittarius",
        Moon="Aries",
        Venus="Cancer",
        Sun="Leo",
        Saturn="Cancer",
        Mars="Scorpio",
        Mercury="Virgo",
        Rahu="Aquarius",
        Ketu="Pisces",
    )
    assert bphs.matsya_yoga(negative) == []


def test_koorma_positive_and_negative():
    # Leo lagna: 5th Libra, 6th Scorpio, 7th Sagittarius; 3rd Libra is not
    # available for a malefic, so use Aries lagna with its 3rd Gemini.
    positive = chart(
        lagna="Aries",
        Moon="Leo",
        Mercury="Virgo",
        Venus="Libra",
        Sun="Gemini",
        Saturn="Aquarius",
        Mars="Aries",
        Jupiter="Sagittarius",
        Rahu="Pisces",
        Ketu="Virgo",
    )
    assert bphs.koorma_yoga(positive)
    negative = chart(
        lagna="Aries",
        Moon="Leo",
        Mercury="Virgo",
        Venus="Libra",
        Sun="Gemini",
        Saturn="Aquarius",
        Mars="Virgo",
        Jupiter="Sagittarius",
        Rahu="Pisces",
        Ketu="Pisces",
    )
    assert bphs.koorma_yoga(negative) == []


def test_khadga_positive_and_negative():
    positive = chart(lagna="Aries", Mars="Aries", Venus="Sagittarius", Jupiter="Taurus")
    assert any(
        "Khadga Yoga (BPHS 36.25-26" in line for line in bphs.khadga_yoga(positive)
    )
    negative = chart(lagna="Aries", Mars="Aries", Venus="Sagittarius", Jupiter="Gemini")
    assert bphs.khadga_yoga(negative) == []


def test_kusuma_positive_and_negative():
    positive = chart(
        lagna="Taurus",
        Venus="Scorpio",
        Moon=("Virgo", 5.0),
        Mercury="Virgo",
        Saturn="Aquarius",
    )
    assert bphs.kusuma_yoga(positive)
    negative = chart(
        lagna="Gemini",
        Venus="Scorpio",
        Moon="Virgo",
        Mercury="Virgo",
        Saturn="Aquarius",
    )
    assert bphs.kusuma_yoga(negative) == []


def test_kalanidhi_positive_and_negative():
    positive = chart(
        lagna="Aries", Jupiter="Taurus", Mercury="Scorpio", Venus="Scorpio"
    )
    assert bphs.kalanidhi_yoga(positive)
    negative = chart(lagna="Aries", Jupiter="Taurus", Mercury="Scorpio", Venus="Libra")
    assert bphs.kalanidhi_yoga(negative) == []


def test_kalpadroma_positive_and_negative():
    positive = chart(
        lagna="Aries", Mars="Leo", Sun="Sagittarius", Jupiter=("Cancer", 5.0)
    )
    assert any(
        "Kalpadroma Yoga (BPHS 36.33-34" in line
        for line in bphs.kalpadroma_yoga(positive)
    )
    negative = chart(lagna="Aries", Mars="Leo", Sun="Virgo", Jupiter=("Cancer", 5.0))
    assert bphs.kalpadroma_yoga(negative) == []


def test_trimurthi_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Venus="Sagittarius",
        Jupiter="Capricorn",
        Mercury="Scorpio",
        Moon="Cancer",
        Mars="Leo",
        Saturn="Aquarius",
    )
    assert any(
        "Hari Yoga (BPHS 36.35" in line for line in bphs.trimurthi_yogas(positive)
    )
    negative = chart(
        lagna="Aries",
        Venus="Sagittarius",
        Jupiter="Capricorn",
        Mercury="Virgo",
        Moon="Cancer",
        Mars="Leo",
        Saturn="Aquarius",
    )
    assert not any("Hari Yoga" in line for line in bphs.trimurthi_yogas(negative))


def test_lagnadhi_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Jupiter="Libra",
        Venus="Scorpio",
        Sun="Leo",
        Mars="Sagittarius",
        Saturn="Gemini",
        Rahu="Aquarius",
        Ketu="Cancer",
    )
    assert any(
        "Lagnadhi Yoga (BPHS 36.37" in line for line in bphs.lagnadhi_yoga(positive)
    )
    negative = chart(
        lagna="Aries",
        Jupiter="Libra",
        Venus="Scorpio",
        Mars="Libra",
        Sun="Leo",
        Saturn="Virgo",
        Rahu="Aquarius",
        Ketu="Pisces",
    )
    assert bphs.lagnadhi_yoga(negative) == []


def test_upachaya_dhana_positive_and_negative():
    positive = chart(
        lagna="Aries",
        Moon="Aries",
        Jupiter="Gemini",
        Mercury="Capricorn",
        Venus="Aquarius",
    )
    result = bphs.upachaya_dhana_yoga(positive)
    assert any("Dhana Yoga (BPHS 37.6" in line for line in result)
    assert "very affluent" in lines(result)
    negative = chart(
        lagna="Aries", Moon="Aries", Jupiter="Leo", Mercury="Leo", Venus="Taurus"
    )
    assert bphs.upachaya_dhana_yoga(negative) == []


def test_vesi_vosi_ubhayachari_positive_and_negative():
    positive = chart(lagna="Aries", Sun="Leo", Mercury="Virgo", Venus="Cancer")
    result = bphs.vesi_vosi_ubhayachari_yoga(positive)
    assert any("Vesi Yoga (BPHS 38.1" in line for line in result)
    assert any("Vosi Yoga (BPHS 38.1" in line for line in result)
    assert any("Ubhayachari Yoga (BPHS 38.1" in line for line in result)
    negative = chart(lagna="Aries", Sun="Leo", Mercury="Libra", Venus="Taurus")
    assert bphs.vesi_vosi_ubhayachari_yoga(negative) == []


def test_subha_and_asubha_positive_and_negative():
    subha = chart(lagna="Aries", Jupiter="Aries", Mars="Scorpio")
    assert any(
        "Subha Yoga (BPHS 36.1-2" in line for line in bphs.subha_asubha_yoga(subha)
    )
    asubha = chart(lagna="Aries", Mars="Aries", Jupiter="Sagittarius")
    assert any(
        "Asubha Yoga (BPHS 36.1-2" in line for line in bphs.subha_asubha_yoga(asubha)
    )
    neutral = chart(lagna="Aries", Jupiter="Sagittarius", Mars="Scorpio")
    assert bphs.subha_asubha_yoga(neutral) == []


def test_chapter39_maha_raja_positive_and_negative():
    positive = chart(lagna="Aries", Mars="Leo", Sun="Aries")
    assert any(
        "Maha Raja Yoga (BPHS 39.6-7" in line
        for line in bphs.raja_yoga_chapter39(positive)
    )
    negative = chart(lagna="Aries", Mars="Sagittarius", Sun="Leo")
    assert not any(
        "Maha Raja Yoga" in line for line in bphs.raja_yoga_chapter39(negative)
    )


def test_chapter39_fifth_and_ninth_lord_positive_and_negative():
    positive = chart(lagna="Taurus", Mercury="Sagittarius", Saturn="Sagittarius")
    assert any(
        "Raja Yoga (BPHS 39.33-34" in line
        for line in bphs.raja_yoga_chapter39(positive)
    )
    negative = chart(lagna="Taurus", Mercury="Virgo", Saturn="Capricorn")
    assert not any("39.33-34" in line for line in bphs.raja_yoga_chapter39(negative))


def test_same_lord_yogakaraka_positive_and_negative():
    positives = bphs.same_lord_yogakaraka(chart(lagna="Leo"))
    assert any(
        "Yogakaraka (BPHS 34.13" in line and "Mars owns 4th, 9th" in line
        for line in positives
    )
    aries = lines(bphs.same_lord_yogakaraka(chart(lagna="Aries")))
    assert "Mars owns 4th, 9th" not in aries


def test_dusthana_lordship_blocker_positive_and_negative():
    positive = bphs.dusthana_lordship_blocker(chart(lagna="Libra"))
    assert any("Raja Yoga blocker (BPHS 34.15" in line for line in positive)
    negative = lines(bphs.dusthana_lordship_blocker(chart(lagna="Gemini")))
    assert "Saturn owns good 9th and evil 8th" not in negative


def test_debilitated_lagna_raja_variant_positive_and_negative():
    positive = chart(lagna="Gemini", Saturn="Aries")
    result = bphs.debilitated_lagna_raja_yoga(positive)
    assert any(
        "Raja Yoga (BPHS 22.26-27 variant" in line and "debilitated Saturn" in line
        for line in result
    )
    negative = chart(lagna="Aries", Mars="Cancer")
    assert bphs.debilitated_lagna_raja_yoga(negative) == []


def test_all_output_carries_provenance_and_no_death_prediction():
    charts = [
        chart(),
        chart(lagna="Libra", Mars="Cancer"),
        chart(lagna="Sagittarius", Mercury="Virgo", Sun="Virgo"),
    ]
    for data in charts:
        for line in bphs.detect_all(data):
            assert "(BPHS " in line
            assert "death" not in line.lower()


def test_detect_all_is_pure():
    data = chart(lagna="Aries", Jupiter="Cancer", Moon="Aries", Venus="Cancer")
    original = copy.deepcopy(data)
    first = bphs.detect_all(data)
    second = bphs.detect_all(data)
    assert first == second
    assert data == original
