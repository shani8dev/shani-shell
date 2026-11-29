"""The `kundali` command returns one self-contained report, not pointers.

These tests cover the render pipeline, not the individual rule modules; the
rule modules have their own suites.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))

import astronomy  # noqa: E402
import kundali  # noqa: E402

BIRTH = ("1997-08-17T17:41:00Z", 17.04899, 75.21771)
NEW_KEYS = (
    "yogacatalog",
    "defectcatalog",
    "dosharesolution",
    "functional_nature",
    "tajika_note",
)


def _leaf_strings(value):
    """Every string leaf in a nested dict/list result."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _leaf_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _leaf_strings(item)


def test_compute_full_chart_v2_carries_every_new_catalog():
    chart = astronomy.compute_full_chart_v2(*BIRTH)
    for key in NEW_KEYS:
        assert key in chart
    assert set(chart["yogacatalog"]) == {"bphs", "phaladeepika", "uttara"}
    assert set(chart["defectcatalog"]) == {
        "defects",
        "arishta",
        "varga",
        "lal_kitab",
        "kp_modern",
    }
    assert set(chart["dosharesolution"]) == {"grahan", "pitru", "gandanta", "kemadruma"}
    assert chart["yogacatalog"]["bphs"]
    assert chart["yogacatalog"]["phaladeepika"]
    assert chart["defectcatalog"]["defects"]
    assert chart["defectcatalog"]["arishta"]


def test_kundali_text_is_one_report_with_catalog_headings():
    report = kundali.kundali(*BIRTH)
    text = report["text"]
    for key in NEW_KEYS:
        assert key in report
    assert "Ascendant:" in text  # the old text is kept
    assert "Planets:" in text
    assert "Navamsha (D9):" in text
    for heading in (
        "Kundali Report - all calculations",
        "Yoga Catalog (source-tagged, patterns only):",
        "Defect Catalog (source-tagged, patterns only",
        "Dosha Resolution (source-tagged):",
        "Functional Nature (source-tagged):",
        "Annual Defects:",
    ):
        assert heading in text


def test_combined_text_embeds_full_catalogs_not_pointers():
    report = kundali.kundali(*BIRTH)
    text = report["text"]
    for key in (
        "yogacatalog",
        "defectcatalog",
        "dosharesolution",
        "functional_nature",
        "tajika_note",
    ):
        for leaf in _leaf_strings(report[key]):
            if len(leaf) > 3:
                assert leaf in text, (key, leaf[:100])
    # The old action names are not stand-ins for the content.
    assert "use the `yogacatalog` action" not in text
    assert "use `defectcatalog`" not in text


def test_detectors_actually_emit_results_for_known_chart():
    report = kundali.kundali(*BIRTH)
    assert report["yogacatalog"]["bphs"]
    assert report["yogacatalog"]["phaladeepika"]
    assert report["yogacatalog"]["uttara"]
    assert report["defectcatalog"]["defects"]
    assert report["defectcatalog"]["lal_kitab"]
    assert report["functional_nature"]["strict"]
    assert any(
        "BPHS " in entry or "Phaladeepika" in entry
        for entry in report["yogacatalog"]["bphs"]
        + _flatten_lists(report["yogacatalog"]["phaladeepika"])
    )


def _flatten_lists(value):
    out = []
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            out.extend(_flatten_lists(item))
    elif isinstance(value, (list, tuple)):
        for item in value:
            out.extend(_flatten_lists(item))
    return out


def test_annual_detectors_are_noted_but_not_run_for_natal():
    report = kundali.kundali(*BIRTH)
    text = report["text"]
    assert "tajikadefects" in report["tajika_note"]
    assert "annual chart" in report["tajika_note"]
    assert "Tajika Defects (annual chart only" not in text


def test_cli_kundali_returns_the_combined_report():
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "bridge" / "kundali.py"),
            "kundali",
            BIRTH[0],
            str(BIRTH[1]),
            str(BIRTH[2]),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    for key in NEW_KEYS:
        assert key in payload
    assert "Yoga Catalog (source-tagged" in payload["text"]
    assert "Defect Catalog (source-tagged" in payload["text"]
