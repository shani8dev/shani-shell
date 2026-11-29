"""Focused tests for the standalone Phaladeepika / Jataka Parijata rules.

These are synthetic whole-sign D1 charts. No astronomy computation and no
other bridge module is involved: the detectors stay pure and source-tagged.
"""

import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import jyotish_phaladeepika as jp  # noqa: E402

BASE = {
    "Sun": "Leo",
    "Moon": "Capricorn",
    "Mars": "Aries",
    "Mercury": "Virgo",
    "Jupiter": "Sagittarius",
    "Venus": "Libra",
    "Saturn": "Aquarius",
    "Rahu": "Pisces",
    "Ketu": "Gemini",
}


def make_chart(asc="Aries", positions=None, longitudes=None):
    """Build a chart dict; unspecified planets keep BASE signs."""
    positions = dict(BASE, **(positions or {}))
    longitudes = longitudes or {}
    planets = []
    for name in jp.PLANET_NAMES:
        sign = positions[name]
        lon = jp.SIGNS.index(sign) * 30.0 + float(longitudes.get(name, 0.0))
        planets.append(
            {
                "name": name,
                "sign": sign,
                "sidereal_longitude": round(lon, 4),
                "degree": int(lon % 30),
            }
        )
    houses = [
        {"house_number": n + 1, "sign": jp.SIGNS[(jp.SIGNS.index(asc) + n) % 12]}
        for n in range(12)
    ]
    return {"ascendant_sign": asc, "planets": planets, "houses": houses}


def has(lines, prefix):
    return any(line.startswith(prefix) for line in lines)


# ---------------------------------------------------------------------------
# Yoga detectors
# ---------------------------------------------------------------------------


def test_vesi_vasi_subha_and_papa_variants():
    chart = make_chart(
        positions={
            "Sun": "Leo",
            "Mercury": "Virgo",
            "Venus": "Cancer",
            "Mars": "Aries",
            "Saturn": "Aquarius",
            "Moon": "Capricorn",
        }
    )
    lines = jp.detect_vesi_vasi(chart)
    assert has(lines, "SubhaVesi Yoga")
    assert has(lines, "SubhaVasi Yoga")
    assert has(lines, "Subhobhayachari Yoga")
    assert not any("Papa" in line for line in lines)

    chart = make_chart(
        positions={
            "Sun": "Leo",
            "Mars": "Virgo",
            "Saturn": "Cancer",
            "Mercury": "Gemini",
            "Venus": "Taurus",
            "Moon": "Capricorn",
        }
    )
    lines = jp.detect_vesi_vasi(chart)
    assert has(lines, "PapaVesi Yoga")
    assert has(lines, "PapaVasi Yoga")
    assert has(lines, "Papobhayachari Yoga")


def test_kartari_needs_both_sides_and_excludes_sun_moon():
    chart = make_chart(
        positions={
            "Jupiter": "Taurus",
            "Venus": "Pisces",
            "Rahu": "Cancer",
            "Mars": "Aries",
            "Sun": "Leo",
            "Moon": "Capricorn",
        }
    )
    assert has(jp.detect_kartari(chart), "Subhakartari Yoga")

    chart = make_chart(
        positions={
            "Mars": "Taurus",
            "Saturn": "Pisces",
            "Rahu": "Cancer",
            "Jupiter": "Sagittarius",
            "Sun": "Leo",
            "Moon": "Capricorn",
        }
    )
    assert has(jp.detect_kartari(chart), "Papakartari Yoga")

    chart = make_chart(positions={"Jupiter": "Taurus", "Venus": "Gemini"})
    assert jp.detect_kartari(chart) == []


def test_susubha_requires_unaspected_benefic_in_second():
    chart = make_chart(positions={"Mercury": "Taurus"})
    assert has(jp.detect_susubha(chart), "Susubha Yoga")

    chart = make_chart(positions={"Mercury": "Taurus", "Saturn": "Leo"})
    assert jp.detect_susubha(chart) == []


def test_vasumat_requires_all_benefics_in_upachaya():
    chart = make_chart(
        positions={
            "Mercury": "Gemini",
            "Jupiter": "Virgo",
            "Venus": "Capricorn",
        }
    )
    assert has(
        jp.detect_vasumat(chart), "Vasumat Yoga (benefics in upachaya from Lagna)"
    )

    chart = make_chart(
        positions={
            "Mercury": "Gemini",
            "Jupiter": "Virgo",
            "Venus": "Taurus",
        }
    )
    assert not any("from Lagna" in line for line in jp.detect_vasumat(chart))


def test_amala_from_lagna_or_moon():
    chart = make_chart(positions={"Jupiter": "Capricorn", "Venus": "Cancer"})
    lines = jp.detect_amala(chart)
    assert has(lines, "Amala Yoga")
    assert any("10th from Lagna" in line for line in lines)

    chart = make_chart(positions={"Jupiter": "Gemini", "Venus": "Cancer"})
    assert jp.detect_amala(chart) == []


def test_pushkala_needs_conjunction_and_benefic_aspect():
    chart = make_chart(
        positions={
            "Moon": "Gemini",
            "Mars": "Libra",
            "Mercury": "Libra",
            "Jupiter": "Sagittarius",
        }
    )
    assert has(jp.detect_pushkala(chart), "Pushkala Yoga")

    chart = make_chart(
        positions={
            "Moon": "Gemini",
            "Mars": "Virgo",
            "Mercury": "Libra",
            "Jupiter": "Sagittarius",
        }
    )
    assert jp.detect_pushkala(chart) == []


def test_subhamala_and_asubhamala():
    chart = make_chart(
        positions={
            "Mercury": "Virgo",
            "Jupiter": "Leo",
            "Venus": "Libra",
            "Moon": "Capricorn",
        }
    )
    assert has(jp.detect_subhamala(chart), "Subhamala Yoga")

    chart = make_chart(
        positions={
            "Mercury": "Virgo",
            "Jupiter": "Scorpio",
            "Venus": "Pisces",
            "Moon": "Capricorn",
        }
    )
    assert has(jp.detect_subhamala(chart), "Asubhamala Yoga")

    chart = make_chart(
        positions={
            "Mercury": "Virgo",
            "Jupiter": "Sagittarius",
            "Venus": "Libra",
        }
    )
    assert jp.detect_subhamala(chart) == []


def test_gauri_requires_dignified_moon_aspected_by_jupiter():
    chart = make_chart(positions={"Moon": "Cancer", "Jupiter": "Scorpio"})
    assert has(jp.detect_gauri(chart), "Gauri Yoga")

    chart = make_chart(positions={"Moon": "Cancer", "Jupiter": "Gemini"})
    assert jp.detect_gauri(chart) == []


def test_srikantha_srinatha_virinchi():
    chart = make_chart(
        positions={
            "Mars": "Aries",
            "Sun": "Leo",
            "Moon": "Cancer",
            "Venus": "Libra",
            "Jupiter": "Sagittarius",
            "Mercury": "Libra",
            "Saturn": "Capricorn",
        }
    )
    lines = jp.detect_trimurthi(chart)
    assert has(lines, "Srikantha Yoga")
    assert has(lines, "Srinatha Yoga")
    assert has(lines, "Virinchi Yoga")

    chart = make_chart(positions={"Mars": "Virgo"})
    assert jp.detect_trimurthi(chart) == []


def test_parivartana_class_counts_and_detector():
    counts = {}
    for a, b in combinations(range(1, 13), 2):
        key = jp._parivartana_class(a, b)
        counts[key] = counts.get(key, 0) + 1
    assert counts == {"Dainya": 30, "Khala": 8, "Maha": 28}
    assert jp._parivartana_class(6, 2) == "Dainya"
    assert jp._parivartana_class(3, 1) == "Khala"
    assert jp._parivartana_class(5, 2) == "Maha"

    chart = make_chart(positions={"Mercury": "Taurus", "Venus": "Virgo"})
    lines = jp.detect_parivartana_classes(chart)
    assert any(
        "Dainya Parivartana Yoga (lords of 2nd and 6th" in line for line in lines
    )


def test_adhiyoga_from_lagna_only_when_benefics_in_six_seven_eight():
    chart = make_chart(
        positions={
            "Mercury": "Virgo",
            "Venus": "Libra",
            "Jupiter": "Scorpio",
            "Moon": "Capricorn",
        }
    )
    lines = jp.detect_adhiyoga(chart)
    assert any("from Lagna" in line for line in lines)

    chart = make_chart(
        positions={
            "Moon": "Aries",
            "Mercury": "Gemini",
            "Venus": "Taurus",
            "Jupiter": "Sagittarius",
        }
    )
    assert jp.detect_adhiyoga(chart) == []


def test_bhava_yoga_parameterisation_good_and_bad():
    chart = make_chart(positions={"Mars": "Aries", "Jupiter": "Aries"})
    assert has(jp.detect_bhava_yogas(chart, kind="good"), "Chamara (")

    chart = make_chart(positions={"Mars": "Cancer", "Saturn": "Scorpio"})
    assert has(jp.detect_bhava_yogas(chart, kind="bad"), "Asubha 8th bhava yoga (")

    custom = (
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
    )
    lines = jp.detect_bhava_yogas(
        make_chart(positions={"Mars": "Aries", "Jupiter": "Aries"}), names=custom
    )
    assert has(lines, "One (")


def test_mahabhagya_uses_day_night_and_sign_parity():
    male_day = make_chart(asc="Aries", positions={"Sun": "Aries", "Moon": "Gemini"})
    assert has(jp.detect_mahabhagya(male_day, "day", "male"), "Mahabhagya Yoga")
    assert jp.detect_mahabhagya(male_day, "night", "male") == []

    female_night = make_chart(
        asc="Taurus", positions={"Sun": "Taurus", "Moon": "Cancer"}
    )
    assert has(jp.detect_mahabhagya(female_night, "night", "female"), "Mahabhagya Yoga")


def test_sakata_has_built_in_kendra_cancellation():
    chart = make_chart(asc="Aries", positions={"Jupiter": "Aries", "Moon": "Pisces"})
    assert has(jp.detect_sakata(chart), "Sakata Yoga")

    chart = make_chart(
        asc="Sagittarius", positions={"Jupiter": "Aries", "Moon": "Pisces"}
    )
    assert jp.detect_sakata(chart) == []


def test_adhama_sama_varishtha_from_sun():
    assert has(
        jp.detect_adhama_sama_varishtha(
            make_chart(positions={"Sun": "Aries", "Moon": "Cancer"})
        ),
        "Adhama Yoga",
    )
    assert has(
        jp.detect_adhama_sama_varishtha(
            make_chart(positions={"Sun": "Aries", "Moon": "Taurus"})
        ),
        "Sama Yoga",
    )
    assert has(
        jp.detect_adhama_sama_varishtha(
            make_chart(positions={"Sun": "Aries", "Moon": "Sagittarius"})
        ),
        "Varishtha Yoga",
    )


# ---------------------------------------------------------------------------
# Dosha cancellation resolver
# ---------------------------------------------------------------------------


def test_grahan_cancellations_and_effective_flag():
    chart = make_chart(
        positions={
            "Sun": "Leo",
            "Rahu": "Leo",
            "Jupiter": "Sagittarius",
        },
        longitudes={"Sun": 0.0, "Rahu": 1.0},
    )
    result = jp.resolve_dosha_cancellations(chart, "grahan")
    assert result["present"] and result["cancelled"]
    assert not result["effective"]
    assert any("Jupiter" in c["rule"] for c in result["cancellations"])
    assert all("(source:" in c["rule"] for c in result["cancellations"])

    chart = make_chart(
        positions={
            "Sun": "Libra",
            "Rahu": "Libra",
            "Jupiter": "Taurus",
            "Venus": "Gemini",
            "Moon": "Capricorn",
        },
        longitudes={"Sun": 0.0, "Rahu": 2.0},
    )
    result = jp.resolve_dosha_cancellations(chart, "grahan")
    assert result["present"] and not result["cancelled"] and result["effective"]


def test_pitru_cancellations_and_effective_flag():
    chart = make_chart(
        positions={
            "Sun": "Leo",
            "Moon": "Capricorn",
            "Jupiter": "Sagittarius",
        }
    )
    result = jp.resolve_dosha_cancellations(chart, "pitru")
    assert result["present"] and result["cancelled"] and not result["effective"]

    chart = make_chart(
        positions={
            "Sun": "Scorpio",
            "Moon": "Taurus",
            "Jupiter": "Virgo",
            "Venus": "Gemini",
            "Rahu": "Pisces",
            "Ketu": "Cancer",
        }
    )
    result = jp.resolve_dosha_cancellations(chart, "pitru")
    assert result["present"] and not result["cancelled"] and result["effective"]


def test_gandanta_window_and_cancellations():
    chart = make_chart(
        positions={"Moon": "Pisces", "Jupiter": "Virgo"},
        longitudes={"Moon": 29.5, "Jupiter": 15.0},
    )
    result = jp.resolve_dosha_cancellations(chart, "gandanta")
    assert result["present"] and result["cancelled"] and not result["effective"]
    assert any("Jupiter" in c["rule"] for c in result["cancellations"])

    chart = make_chart(positions={"Moon": "Pisces"}, longitudes={"Moon": 15.0})
    result = jp.resolve_dosha_cancellations(chart, "gandanta")
    assert not result["present"]


def test_kemadruma_cancellations():
    chart = make_chart(positions={"Moon": "Aries", "Rahu": "Cancer"})
    result = jp.resolve_dosha_cancellations(chart, "kemadruma")
    assert result["present"] and result["cancelled"] and not result["effective"]

    chart = make_chart(
        positions={"Moon": "Aries", "Mercury": "Taurus", "Rahu": "Cancer"}
    )
    result = jp.resolve_dosha_cancellations(chart, "kemadruma")
    assert not result["present"]


def test_grahan_and_pitru_do_not_double_count_sun_node():
    chart = make_chart(
        positions={
            "Sun": "Scorpio",
            "Moon": "Taurus",
            "Rahu": "Scorpio",
        }
    )
    resolved = jp.resolve_all_doshas(chart)
    assert resolved["grahan"]["present"]
    assert resolved["pitru"]["present"]
    assert not any("Sun with Rahu" in reason for reason in resolved["pitru"]["reasons"])
    assert resolved["pitru"]["overlap"] is not None
    assert "(source:" in resolved["pitru"]["overlap"]
    assert set(resolved) == {"grahan", "pitru", "gandanta", "kemadruma"}


def test_every_emitted_string_has_provenance_and_no_death_prediction():
    chart = make_chart()
    emitted = []
    for lines in jp.detect_all_yogas(chart, birth_period="day").values():
        emitted.extend(lines)
    for result in jp.resolve_all_doshas(chart).values():
        emitted.extend(result["reasons"])
        emitted.extend(c["rule"] for c in result["cancellations"])
        if result["overlap"]:
            emitted.append(result["overlap"])
    assert emitted
    assert all("(source:" in line for line in emitted)
    assert not any(
        word in line.lower()
        for line in emitted
        for word in ("death", "dies", "widow", "blind")
    )
