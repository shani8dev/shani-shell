"""Functional benefic/malefic nature by lagna, and gemstone guidance.

Pure standard-library data and functions. Nothing here computes a chart: the
caller supplies the lagna sign and, for a recommendation, the dasha lord.

Sources and provenance
    Raman ch.XVII  B. V. Raman, Hindu Predictive Astrology, ch. XVII
                   "Key-Planets for Each Sign" (1938; 8th ed. 1963).
    VedicPlanet    "Functional Benefics and Malefics for All Ascendants",
                   Parashara-based house-lordship grading.
    BPHS 34.13     Same lord owning a kendra and a trikona is a yogakaraka.

Two variants are kept apart on purpose. ``strict`` uses the kendra+trikona
definition: only Taurus, Cancer, Leo, Libra, Capricorn and Aquarius have a
strict yogakaraka. ``raman`` is Raman's "key planet" / most-auspicious-planet
variant, which he applies to all twelve lagnas. Aries and Scorpio have no
strict yogakaraka; Saturn is a functional malefic for Aries (10th/11th lord),
never its yogakaraka.
"""

from __future__ import annotations

SOURCE_RAMAN = "Raman ch.XVII"
SOURCE_STRICT = "BPHS 34.13; VedicPlanet"
SOURCE_TABLE = "Raman ch.XVII; VedicPlanet"
SOURCE_GEMS = "Raman ch.XVII; VedicPlanet; classical ratna pairings"

NATURE_CAVEAT = (
    "Caveat: functional nature is lagna-specific. Raman's key planet is a "
    "most-auspicious-planet variant, not the strict kendra+trikona yogakaraka; "
    "Aries and Scorpio have no strict yogakaraka. Saturn owns the 10th and "
    "11th for Aries, so it is a functional malefic there, not a yogakaraka."
)

GEMSTONE_CAVEAT = (
    "Caveat: gemstones are a traditional Jyotish remedy, not medical, legal "
    "or financial advice. Confirm the lagna, the running dasha and the "
    "planet's strength with a qualified astrologer before wearing any stone. "
    "Use mantra and charity, never a gemstone, for a functional malefic."
)

GEMSTONES = {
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

# Each row: lagna, strict yogakaraka, Raman key planet, Raman benefics,
# Raman malefics, VedicPlanet additions to each side, note, source.
_ROWS = (
    (
        "Aries",
        None,
        "Jupiter",
        ("Jupiter", "Sun"),
        ("Saturn", "Mercury", "Venus"),
        ("Mars",),
        (),
        "Saturn owns 10th/11th: functional malefic, not YK. No strict YK.",
    ),
    (
        "Taurus",
        "Saturn",
        "Saturn",
        ("Saturn",),
        ("Jupiter", "Venus", "Moon"),
        ("Mercury", "Sun"),
        ("Mars",),
        "Venus is lagna lord but also 6th lord; VedicPlanet calls it malefic.",
    ),
    (
        "Gemini",
        None,
        "Venus",
        ("Venus",),
        ("Mars", "Jupiter", "Sun"),
        ("Mercury", "Saturn"),
        (),
        "Venus rules 5th/12th: Raman's best planet, not a strict YK.",
    ),
    (
        "Cancer",
        "Mars",
        "Mars",
        ("Mars", "Jupiter"),
        ("Venus", "Mercury"),
        ("Moon",),
        ("Saturn",),
        "Jupiter is benefic here by 9th lordship; some sources call its 6th "
        "lordship malefic.",
    ),
    (
        "Leo",
        "Mars",
        "Mars",
        ("Mars",),
        ("Saturn", "Venus", "Mercury"),
        ("Jupiter", "Sun"),
        (),
        "Jupiter rules 5th/8th: mixed, but a Rajayoga partner with Mars.",
    ),
    (
        "Virgo",
        None,
        "Venus",
        ("Venus",),
        ("Mars", "Moon"),
        ("Mercury",),
        ("Jupiter",),
        "Venus rules 2nd/9th: Raman's most powerful planet, not a strict YK.",
    ),
    (
        "Libra",
        "Saturn",
        "Saturn",
        ("Saturn", "Mercury"),
        ("Jupiter", "Sun", "Mars"),
        (),
        (),
        "Venus rules 1st/8th and is treated as neutral by VedicPlanet.",
    ),
    (
        "Scorpio",
        None,
        "Jupiter",
        ("Jupiter",),
        ("Mercury", "Venus"),
        ("Moon", "Sun"),
        ("Saturn",),
        "Jupiter is the key planet by 5th lordship. No strict YK.",
    ),
    (
        "Sagittarius",
        None,
        "Mars",
        ("Mars", "Sun"),
        ("Venus",),
        ("Mercury",),
        ("Saturn",),
        "Mars rules 5th/12th: Raman's best planet, not a strict YK.",
    ),
    (
        "Capricorn",
        "Venus",
        "Venus",
        ("Venus",),
        ("Mars", "Jupiter", "Moon"),
        ("Mercury",),
        (),
        "Saturn is lagna lord but also 2nd lord; VedicPlanet calls it neutral.",
    ),
    (
        "Aquarius",
        "Venus",
        "Venus",
        ("Venus",),
        ("Jupiter", "Moon"),
        ("Saturn",),
        ("Mars", "Sun"),
        "Venus rules 4th/9th: the only kendra+trikona lord here.",
    ),
    (
        "Pisces",
        None,
        "Mars",
        ("Moon", "Mars"),
        ("Saturn", "Venus", "Sun", "Mercury"),
        ("Jupiter",),
        (),
        "Mars rules 9th/3rd: Raman's most powerful planet, not a strict YK.",
    ),
)

LAGNA_NATURE = {
    name: {
        "lagna": name,
        "strict_yogakaraka": strict_yk,
        "raman_key_planet": raman_yk,
        "functional_benefics": tuple(benefics),
        "functional_malefics": tuple(malefics),
        "strict_benefics": tuple(benefics) + tuple(extra_benefics),
        "strict_malefics": tuple(malefics) + tuple(extra_malefics),
        "additional_benefics": tuple(extra_benefics),
        "additional_malefics": tuple(extra_malefics),
        "source": SOURCE_TABLE,
        "strict_source": SOURCE_STRICT,
        "raman_source": SOURCE_RAMAN,
        "note": note,
    }
    for (
        name,
        strict_yk,
        raman_yk,
        benefics,
        malefics,
        extra_benefics,
        extra_malefics,
        note,
    ) in _ROWS
}

_SIGN_ALIASES = {name.casefold(): name for name in LAGNA_NATURE}
_SIGN_ALIASES.update(
    {
        "ar": "Aries",
        "ta": "Taurus",
        "ge": "Gemini",
        "cn": "Cancer",
        "le": "Leo",
        "vi": "Virgo",
        "li": "Libra",
        "sc": "Scorpio",
        "sco": "Scorpio",
        "sg": "Sagittarius",
        "sag": "Sagittarius",
        "cp": "Capricorn",
        "aq": "Aquarius",
        "pi": "Pisces",
    }
)

_PLANET_ALIASES = {name.casefold(): name for name in GEMSTONES}
_PLANET_ALIASES.update(
    {
        "su": "Sun",
        "mo": "Moon",
        "ma": "Mars",
        "me": "Mercury",
        "ju": "Jupiter",
        "ve": "Venus",
        "sa": "Saturn",
        "ra": "Rahu",
        "ke": "Ketu",
    }
)


def _canonical(value, aliases, label):
    """Return the canonical name for a case-insensitive sign or planet."""
    key = " ".join(str(value).split()).casefold()
    if key not in aliases:
        raise ValueError(f"Unknown {label}: {value!r}")
    return aliases[key]


def _lagna(lagna_sign):
    return _canonical(lagna_sign, _SIGN_ALIASES, "lagna sign")


def _planet(planet):
    return _canonical(planet, _PLANET_ALIASES, "planet")


def functional_nature(lagna_sign):
    """Return strict and Raman functional classifications for one lagna.

    Both variants carry their own source tag plus the combined table tag.
    ``strict`` follows kendra+trikona lordship (VedicPlanet/BPHS 34.13);
    ``raman`` follows Raman's key-planet chapter.
    """
    name = _lagna(lagna_sign)
    row = LAGNA_NATURE[name]
    strict = {
        "yogakaraka": row["strict_yogakaraka"],
        "functional_benefics": list(row["strict_benefics"]),
        "functional_malefics": list(row["strict_malefics"]),
        "source": row["strict_source"],
    }
    raman = {
        "yogakaraka": row["raman_key_planet"],
        "key_planet": row["raman_key_planet"],
        "functional_benefics": list(row["functional_benefics"]),
        "functional_malefics": list(row["functional_malefics"]),
        "source": row["raman_source"],
    }
    return {
        "lagna": name,
        "strict": strict,
        "raman": raman,
        "strict_yogakaraka": row["strict_yogakaraka"],
        "raman_key_planet": row["raman_key_planet"],
        "raman_yogakaraka": row["raman_key_planet"],
        "functional_benefics": list(row["functional_benefics"]),
        "functional_malefics": list(row["functional_malefics"]),
        "source": row["source"],
        "source_tags": [SOURCE_RAMAN, "VedicPlanet"],
        "sources": {
            "strict": row["strict_source"],
            "raman": row["raman_source"],
            "table": row["source"],
        },
        "note": row["note"],
        "caveat": NATURE_CAVEAT,
    }


def yogakaraka(lagna_sign, strict=True):
    """Yogakaraka for the lagna.

    ``strict=True`` uses kendra+trikona lordship and returns ``None`` for
    Aries, Gemini, Virgo, Scorpio, Sagittarius and Pisces. ``strict=False``
    returns Raman's key planet (most auspicious planet) for every lagna.
    """
    name = _lagna(lagna_sign)
    row = LAGNA_NATURE[name]
    return row["strict_yogakaraka"] if strict else row["raman_key_planet"]


def is_functional_benefic(lagna_sign, planet, scheme="raman"):
    """Is ``planet`` a functional benefic for ``lagna_sign`` under ``scheme``?

    ``scheme`` is ``"raman"`` (Raman's own good/evil lists) or ``"strict"``
    (VedicPlanet's house-lordship grading, with Raman's additions). Any planet
    not listed as a benefic -- including nodes, which own no house -- returns
    ``False``.
    """
    name = _lagna(lagna_sign)
    graha = _planet(planet)
    key = " ".join(str(scheme).split()).casefold()
    if key in ("strict", "vedicplanet", "parashara"):
        field = "strict_benefics"
    elif key in ("raman", "keyplanet", "key_planet"):
        field = "functional_benefics"
    else:
        raise ValueError(f"Unknown scheme: {scheme!r}")
    return graha in LAGNA_NATURE[name][field]


def gem_for(planet, lagna_sign):
    """Gemstone for a functional benefic, else ``None``.

    Strengthen only a functional benefic. A functional malefic gets no stone:
    use mantra and charity instead. Rahu and Ketu own no houses, so they are
    never functional benefics even though the traditional pairings exist in
    ``GEMSTONES``.
    """
    graha = _planet(planet)
    name = _lagna(lagna_sign)
    row = LAGNA_NATURE[name]
    if graha not in row["strict_benefics"] and graha not in row["functional_benefics"]:
        return None
    return GEMSTONES[graha]


def gem_recommendation(lagna_sign, dasha_lord):
    """Gemstone recommendation for the running dasha lord and its lagna.

    Returns a dict with ``gem``, ``action``, ``remedy``, the caveat and source
    tags. Benefic lords are strengthened with their stone; malefic lords are
    appeased with mantra and charity, never a gemstone.
    """
    name = _lagna(lagna_sign)
    graha = _planet(dasha_lord)
    gem = gem_for(graha, name)
    if gem:
        action = "strengthen"
        remedy = f"Wear {gem} for the {graha} dasha."
    else:
        action = "appease"
        remedy = f"Do not wear a gemstone for {graha}; use mantra and charity."
    return {
        "lagna": name,
        "dasha_lord": graha,
        "functional_benefic": gem is not None,
        "gem": gem,
        "action": action,
        "remedy": remedy,
        "source": SOURCE_GEMS,
        "source_tags": [SOURCE_RAMAN, "VedicPlanet", "classical ratna pairings"],
        "caveat": GEMSTONE_CAVEAT,
    }
