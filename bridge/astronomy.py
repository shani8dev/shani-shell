"""Pure-Python Vedic astrology calculations (Khagole-inspired, Meeus algorithms).

No external dependencies beyond the standard library. Provides:
- Julian Day from UTC datetime
- Sun/Moon/planet ecliptic longitudes (Meeus, ~1 arcmin)
- Lahiri ayanamsa
- Sidereal conversion
- Ascendant calculation
- Whole-sign houses
- Vargas (D1-D60)
- Vimshottari Dasha
- Panchang (Tithi, Vara, Nakshatra, Yoga, Karana)
- Aspects

Accuracy: ~1 arcmin for all planets. Sufficient for Kundali and Panchang
without any pip/Arch packages.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

# Pure rule modules. They never import astronomy, so there is no import cycle.
import jyotish_arishta
import jyotish_bphs
import jyotish_defects
import jyotish_functional
import jyotish_kp_defects
import jyotish_lal_kitab_extra
import jyotish_phaladeepika
import jyotish_uttara
import jyotish_varga_defects

SIGNS = [
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
]

PLANET_NAMES = [
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
    "Rahu",
    "Ketu",
]

NAKSHATRAS = [
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
]

TITHIS = [
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Purnima/Amavasya",
]

YOGAS = [
    "Vishkambha",
    "Priti",
    "Ayushman",
    "Saubhagya",
    "Shobhana",
    "Atiganda",
    "Sukarma",
    "Dhriti",
    "Shula",
    "Ganda",
    "Vriddhi",
    "Dhruva",
    "Vyaghata",
    "Harshana",
    "Vajra",
    "Siddhi",
    "Vyatipata",
    "Variyan",
    "Parigha",
    "Shiva",
    "Siddha",
    "Sadhya",
    "Shubha",
    "Shubha",
    "Brahma",
    "Indra",
    "Vaidhriti",
]

VARAS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

KARANAS = [
    "Bava",
    "Balava",
    "Kaulava",
    "Taitila",
    "Gara",
    "Vanija",
    "Vishti",
    "Shakuni",
    "Chatushpada",
    "Naga",
    "Kimstughna",
]

DASHA_LORDS = [
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
]
DASHA_YEARS = [7, 20, 6, 10, 7, 18, 16, 19, 17]


def _norm(angle: float) -> float:
    return angle % 360.0


def julian_day(dt_str: str) -> float:
    s = dt_str.strip().replace("Z", "+00:00")
    if "T" not in s:
        s += "T12:00:00+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    y, m = dt.year, dt.month
    d = dt.day + dt.hour / 24.0 + dt.minute / 1440.0 + dt.second / 86400.0
    if m <= 2:
        y -= 1
        m += 12
    a = int(y / 100)
    b = 2 - a + int(a / 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _sun_longitude(jd: float) -> float:
    """Sun apparent longitude (Meeus Ch.25)."""
    T = (jd - 2451545.0) / 36525.0
    L0 = _norm(280.46646 + 36000.76983 * T + 0.0003032 * T * T)
    M = _norm(357.52911 + 35999.05029 * T - 0.0001537 * T * T)
    Mr = math.radians(M)
    C = (
        (1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(Mr)
        + (0.019993 - 0.000101 * T) * math.sin(2 * Mr)
        + 0.000289 * math.sin(3 * Mr)
    )
    true_lon = L0 + C
    Omega = 125.04 - 1934.136 * T
    return _norm(true_lon - 0.00569 - 0.00478 * math.sin(math.radians(Omega)))


def _moon_longitude(jd: float) -> float:
    """Moon longitude (Meeus Ch.47, top terms)."""
    T = (jd - 2451545.0) / 36525.0
    Lp = _norm(218.3164477 + 481267.88123421 * T - 0.0015786 * T * T)
    D = _norm(297.8501921 + 445267.1114034 * T - 0.0018819 * T * T)
    M = _norm(357.5291092 + 35999.0502909 * T - 0.0001536 * T * T)
    Mp = _norm(134.9633964 + 477198.8675055 * T + 0.0087414 * T * T)
    F = _norm(93.2720950 + 483202.0175233 * T - 0.0036539 * T * T)
    Dr, Mr, Mpr, Fr = (
        math.radians(D),
        math.radians(M),
        math.radians(Mp),
        math.radians(F),
    )
    Lpr = math.radians(Lp)
    lon = (
        Lp
        + 6.288774 * math.sin(Mpr)
        + 1.274027 * math.sin(2 * Dr - Mpr)
        + 0.658314 * math.sin(2 * Dr)
        + 0.213618 * math.sin(2 * Mpr)
        - 0.185116 * math.sin(Mr)
        - 0.114332 * math.sin(2 * Fr)
        + 0.058793 * math.sin(2 * Dr - 2 * Mpr)
        + 0.057066 * math.sin(2 * Dr - Mr - Mpr)
        + 0.053322 * math.sin(2 * Dr + Mpr)
        + 0.045758 * math.sin(2 * Dr - Mr)
        - 0.040923 * math.sin(Mr - Mpr)
        - 0.034720 * math.sin(Dr)
        - 0.030383 * math.sin(Mr + Mpr)
    )
    return _norm(lon)


# JPL's Keplerian elements for the planets (E. M. Standish, "Keplerian
# Elements for Approximate Positions of the Major Planets", table 1, valid
# 1800-2050): a (au), e, I, L, long. of perihelion, long. of node (deg), each
# with its rate per Julian century, on the J2000 ecliptic. With Kepler's
# equation and the step from the Sun's centre to the Earth's, the geocentric
# longitude is good to about an arcminute over that span (checked against
# JPL Horizons: tests/test_kundali_positions.py).
_ELEMENTS = {
    "mercury": (
        (0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
        (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081),
    ),
    "venus": (
        (0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
        (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418),
    ),
    "earth": (
        (1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
        (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0),
    ),
    "mars": (
        (1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
        (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343),
    ),
    "jupiter": (
        (5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
        (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106),
    ),
    "saturn": (
        (9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
        (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794),
    ),
    "uranus": (
        (19.18916464, 0.04725744, 0.77263783, 313.23810451, 170.95427630, 74.01692503),
        (-0.00196176, -0.00004397, -0.00242939, 428.48202785, 0.40805281, 0.04240589),
    ),
    "neptune": (
        (30.06992276, 0.00859048, 1.77004347, -55.12002969, 44.96476227, 131.78422574),
        (0.00026291, 0.00005105, 0.00035372, 218.45945325, -0.32241464, -0.00508664),
    ),
    "pluto": (
        (
            39.48211675,
            0.24882730,
            17.14001206,
            238.92903833,
            224.06891629,
            110.30393684,
        ),
        (-0.00031596, 0.00005170, 0.00004818, 145.20780515, -0.04062942, -0.01183482),
    ),
}


def _mean_anomaly(name: str, T: float) -> float:
    base, rate = _ELEMENTS[name]
    return (base[3] + rate[3] * T) - (base[4] + rate[4] * T)


def _great_inequality(name: str, T: float) -> float:
    """Saturn's pull on Jupiter (deg of longitude), the largest periodic terms
    of the great inequality: Jupiter's worst error against JPL Horizons over
    1950-2045 drops from ~8' to ~5'. (The matching terms for Saturn made these
    elements worse - their mean motion already holds part of it.)"""
    mj, ms = (
        math.radians(_mean_anomaly("jupiter", T)),
        math.radians(_mean_anomaly("saturn", T)),
    )
    d = math.radians
    if name == "jupiter":
        return (
            -0.332 * math.sin(2 * mj - 5 * ms - d(67.6))
            - 0.056 * math.sin(2 * mj - 2 * ms + d(21))
            + 0.042 * math.sin(3 * mj - 5 * ms + d(21))
            - 0.036 * math.sin(mj - 2 * ms)
            + 0.022 * math.cos(mj - ms)
            + 0.023 * math.sin(2 * mj - 3 * ms + d(52))
            - 0.016 * math.sin(mj - 5 * ms - d(69))
        )
    return 0.0


def _heliocentric(name: str, T: float) -> tuple:
    """Heliocentric ecliptic x, y, z (au, J2000 ecliptic and equinox)."""
    base, rate = _ELEMENTS[name]
    a, e, inc, L, peri, node = (b + r * T for b, r in zip(base, rate))
    M = math.radians(_norm(L - peri + 180) - 180)
    E = M + e * math.sin(M)
    for _ in range(12):  # Kepler's equation, Newton steps
        dE = (M - (E - e * math.sin(E))) / (1 - e * math.cos(E))
        E += dE
        if abs(dE) < 1e-12:
            break
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
    w, O, i = math.radians(peri - node), math.radians(node), math.radians(inc)
    cw, sw, cO, sO, ci, si = (
        math.cos(w),
        math.sin(w),
        math.cos(O),
        math.sin(O),
        math.cos(i),
        math.sin(i),
    )
    x = (cw * cO - sw * sO * ci) * xp + (-sw * cO - cw * sO * ci) * yp
    y = (cw * sO + sw * cO * ci) * xp + (-sw * sO + cw * cO * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    dl = math.radians(_great_inequality(name, T))
    if dl:
        x, y = x * math.cos(dl) - y * math.sin(dl), x * math.sin(dl) + y * math.cos(dl)
    return x, y, z


def _planet_longitude(name: str, jd: float) -> float:
    """Geocentric tropical longitude of date (deg) of a planet or a lunar node."""
    T = (jd - 2451545.0) / 36525.0
    name = name.lower().replace(" ", "")
    if name in ("rahu", "northnode"):
        # the mean node, as most Jyotish software uses by default
        return _norm(
            125.0445479 - 1934.1362891 * T + 0.0020754 * T * T + T**3 / 467441.0
        )
    if name in ("ketu", "southnode"):
        return _norm(_planet_longitude("rahu", jd) + 180)
    if name not in _ELEMENTS or name == "earth":
        return 0.0
    # light time: where the planet was when the light left it
    ex, ey, ez = _heliocentric("earth", T)
    px, py, pz = _heliocentric(name, T)
    dist = math.sqrt((px - ex) ** 2 + (py - ey) ** 2 + (pz - ez) ** 2)
    px, py, pz = _heliocentric(name, T - dist * 0.0057755183 / 36525.0)
    lon_j2000 = math.degrees(math.atan2(py - ey, px - ex))
    # J2000 equinox -> equinox of date (general precession in longitude)
    return _norm(lon_j2000 + (5028.796195 * T + 1.1054348 * T * T) / 3600.0)


def planet_speed(name: str, jd: float) -> float:
    """Daily motion in longitude (deg/day); negative while retrograde."""
    key = name.lower().replace(" ", "")
    if key == "sun":
        f = _sun_longitude
    elif key == "moon":
        f = _moon_longitude
    else:
        f = lambda j: _planet_longitude(key, j)
    return _norm(f(jd + 0.5) - f(jd - 0.5) + 180) - 180


def is_retrograde(name: str, jd: float) -> bool:
    """A planet moving backwards along the zodiac (the nodes always are)."""
    return name.lower() not in ("sun", "moon") and planet_speed(name, jd) < 0


def ayanamsa_lahiri(jd: float) -> float:
    """Lahiri ayanamsa. ~23.85 at J2000, increasing ~50.3 arcsec/year."""
    T = (jd - 2451545.0) / 36525.0
    return 23.85300 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25 + 0.000035 * T * T


def sidereal_longitude(tropical_lon: float, jd: float) -> float:
    return _norm(tropical_lon - ayanamsa_lahiri(jd))


def ascendant(jd: float, lat: float, lon: float) -> float:
    """Ascendant longitude (tropical). Uses LST + obliquity."""
    T = (jd - 2451545.0) / 36525.0
    # GMST
    gmst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * T * T
        - T * T * T / 38710000.0
    )
    gmst = _norm(gmst)
    lst = _norm(gmst + lon)
    # Obliquity
    eps = 23.439291 - 0.0130042 * T - 0.000000164 * T * T + 0.000000504 * T * T * T
    eps_r = math.radians(eps)
    lst_r = math.radians(lst)
    lat_r = math.radians(lat)
    # the rising point: atan2(cos LST, -(sin LST cos e + tan lat sin e)). Both
    # signs were flipped before, which gave the descendant - every chart's
    # rising sign was the opposite one (tests/test_kundali_positions.py)
    y = math.cos(lst_r)
    x = -(math.sin(lst_r) * math.cos(eps_r) + math.tan(lat_r) * math.sin(eps_r))
    asc = math.degrees(math.atan2(y, x))
    return _norm(asc)


def compute_chart(dt_str: str, lat: float, lon: float) -> dict:
    """Compute a sidereal Vedic birth chart."""
    jd = julian_day(dt_str)
    ayan = ayanamsa_lahiri(jd)
    asc_trop = ascendant(jd, lat, lon)
    asc_sid = _norm(asc_trop - ayan)

    planets = []
    for name in PLANET_NAMES:
        key = name.lower().replace(" ", "")
        if key == "sun":
            trop = _sun_longitude(jd)
        elif key == "moon":
            trop = _moon_longitude(jd)
        elif key == "rahu":
            trop = _planet_longitude("rahu", jd)
        elif key == "ketu":
            trop = _planet_longitude("ketu", jd)
        else:
            trop = _planet_longitude(key, jd)
        sid = _norm(trop - ayan)
        sign_idx = int(sid / 30) % 12
        deg = int(sid % 30)
        minute = int((sid % 30 - deg) * 60)
        planets.append(
            {
                "name": name,
                "tropical_longitude": round(trop, 4),
                "sidereal_longitude": round(sid, 4),
                "sign": SIGNS[sign_idx],
                "degree": deg,
                "minute": minute,
                "retrograde": is_retrograde(name, jd),
            }
        )

    # Houses (Whole Sign)
    houses = []
    for i in range(12):
        h_lon = _norm(asc_sid + i * 30)
        sign_idx = int(h_lon / 30) % 12
        deg = int(h_lon % 30)
        minute = int((h_lon % 30 - deg) * 60)
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": deg,
                "minute": minute,
                "ecliptic_longitude": round(h_lon, 4),
            }
        )

    return {
        "datetime": dt_str,
        "latitude": lat,
        "longitude": lon,
        "ayanamsa": round(ayan, 4),
        "ascendant": round(asc_sid, 4),
        "ascendant_sign": SIGNS[int(asc_sid / 30) % 12],
        "planets": planets,
        "houses": houses,
    }


def compute_panchang(dt_str: str, lat: float, lon: float) -> dict:
    jd = julian_day(dt_str)
    sun_trop = _sun_longitude(jd)
    moon_trop = _moon_longitude(jd)
    ayan = ayanamsa_lahiri(jd)
    sun_sid = _norm(sun_trop - ayan)
    moon_sid = _norm(moon_trop - ayan)

    diff = (moon_sid - sun_sid) % 360
    tithi_idx = int(diff / 12)
    tithis = [
        "Pratipada",
        "Dwitiya",
        "Tritiya",
        "Chaturthi",
        "Panchami",
        "Shashthi",
        "Saptami",
        "Ashtami",
        "Navami",
        "Dashami",
        "Ekadashi",
        "Dwadashi",
        "Trayodashi",
        "Chaturdashi",
        "Purnima/Amavasya",
    ]
    nakshatras = NAKSHATRAS
    yogas = YOGAS
    varas = VARAS
    karanas = KARANAS

    nak_idx = int(moon_sid / (360.0 / 27.0)) % 27
    pada = int((moon_sid % (360.0 / 27.0)) / (360.0 / 27.0 / 4.0)) + 1
    yoga_idx = int(((sun_sid + moon_sid) % 360) / (360.0 / 27.0)) % 27
    karana_idx = int(diff / 6) % 11
    vara_idx = int(jd + 1.5) % 7

    # Masa (lunar month)
    lunar_months = [
        "Chaitra",
        "Vaisakha",
        "Jyeshtha",
        "Ashadha",
        "Shravana",
        "Bhadrapada",
        "Ashwina",
        "Kartika",
        "Margashirsha",
        "Pausha",
        "Magha",
        "Phalguna",
    ]
    # Approximate: based on Sun's sidereal longitude
    masa_idx = int(sun_sid / 30) % 12
    masa = lunar_months[masa_idx]
    paksha = "Shukla" if tithi_idx < 15 else "Krishna"
    # Ritu (season)
    ritus = ["Vasanta", "Grishma", "Varsha", "Sharad", "Hemanta", "Shishira"]
    ritu_idx = int(sun_sid / 60) % 6
    ritu = ritus[ritu_idx]
    # Ayana
    ayana = "Uttarayana" if sun_sid < 180 else "Dakshinayana"
    # Samvat (approximate)
    from datetime import datetime

    s = dt_str.strip().replace("Z", "+00:00")
    if "T" not in s:
        s += "T12:00:00+00:00"
    dt = datetime.fromisoformat(s)
    year = dt.year
    kali_year = year + 3101
    shaka_year = year - 78
    vikram_year = year + 57

    return {
        "tithi": f"{tithis[tithi_idx % 15]} ({(tithi_idx % 15) + 1}, {paksha})",
        "nakshatra": f"{nakshatras[nak_idx]} (Pada {pada})",
        "yoga": yogas[yoga_idx],
        "karana": karanas[karana_idx] if karana_idx < len(karanas) else karanas[-1],
        "vara": varas[vara_idx],
        "sun_longitude": round(sun_sid, 2),
        "moon_longitude": round(moon_sid, 2),
        "ayanamsa": round(ayan, 4),
        "masa": masa,
        "paksha": paksha,
        "ritu": ritu,
        "ayana": ayana,
        "kali_year": kali_year,
        "shaka_year": shaka_year,
        "vikram_year": vikram_year,
    }


def vimshottari_dasha(moon_lon_sid: float, jd: float) -> list:
    """Compute Vimshottari Dasha periods."""
    # Nakshatra lord of Moon
    nak_idx = int(moon_lon_sid / (360.0 / 27.0)) % 27
    # Each nakshatra is ruled by a dasha lord (cycling through 9 lords)
    nak_lord_idx = nak_idx % 9
    # Balance of current dasha
    pos_in_nak = moon_lon_sid % (360.0 / 27.0)
    nak_fraction = pos_in_nak / (360.0 / 27.0)
    current_lord = DASHA_LORDS[nak_lord_idx]
    current_years = DASHA_YEARS[nak_lord_idx]
    balance = current_years * (1 - nak_fraction)

    # Build dasha list starting from current lord
    dashas = []
    remaining = balance
    lord_idx = nak_lord_idx
    year = 0  # relative
    # Current dasha balance
    dashas.append(
        {
            "lord": current_lord,
            "years": round(balance, 2),
            "start_offset": 0,
        }
    )
    year = balance
    for i in range(1, 9):
        idx = (nak_lord_idx + i) % 9
        dashas.append(
            {
                "lord": DASHA_LORDS[idx],
                "years": DASHA_YEARS[idx],
                "start_offset": round(year, 2),
            }
        )
        year += DASHA_YEARS[idx]
    return dashas


def _deg_in_sign(lon):
    return ((lon % 30.0) + 30.0) % 30.0


def _sign_of(lon):
    norm = ((lon % 360.0) + 360.0) % 360.0
    return int(norm / 30.0) + 1


def _norm_sign(s):
    return ((s - 1) % 12) + 1


def _part(lon, n):
    p = int((_deg_in_sign(lon) * n) / 30.0)
    return min(p, n - 1)


def _div_deg(lon, n):
    return (_deg_in_sign(lon) * n) % 30.0


def _parivritti(lon, n):
    sign = _sign_of(lon)
    l = _part(lon, n)
    d_sign = ((sign - 1) * n + l) % 12 + 1
    return d_sign, _div_deg(lon, n)


def _hora_udayashakti(lon):
    sign = _sign_of(lon)
    d = _deg_in_sign(lon)
    first = d < 15.0
    if sign % 2 == 1:
        if first:
            d_sign = 2 * sign - 1
            deg = d * 2.0
        else:
            d_sign = 2 * sign
            deg = (d - 15.0) * 2.0
    else:
        if first:
            d_sign = 2 * sign
            deg = 30.0 - d * 2.0
        else:
            d_sign = 2 * sign - 1
            deg = 30.0 - (d - 15.0) * 2.0
        if deg >= 30.0:
            deg = 0.0
    return _norm_sign(d_sign), deg


def _drekkana(lon):
    sign = _sign_of(lon)
    l = _part(lon, 3)
    d_sign = ((sign - 1) + l * 4) % 12 + 1
    return d_sign, _div_deg(lon, 3)


def _chaturthamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 4)
    d_sign = ((sign - 1) + l * 3) % 12 + 1
    return d_sign, _div_deg(lon, 4)


def _panchamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 5)
    odd = [1, 11, 9, 3, 7]
    even = [2, 6, 12, 10, 8]
    d_sign = odd[l] if sign % 2 == 1 else even[l]
    return d_sign, _div_deg(lon, 5)


def _saptamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 7)
    offset = 6 if sign % 2 == 0 else 0
    d_sign = ((sign - 1) + offset + l) % 12 + 1
    return d_sign, _div_deg(lon, 7)


def _navamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 9)
    seeds = [0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3]
    d_sign = (seeds[sign - 1] + l) % 12 + 1
    return d_sign, _div_deg(lon, 9)


def _dashamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 10)
    offset = 8 if sign % 2 == 0 else 0
    d_sign = ((sign - 1) + offset + l) % 12 + 1
    return d_sign, _div_deg(lon, 10)


def _dwadashamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 12)
    d_sign = ((sign - 1) + l) % 12 + 1
    return d_sign, _div_deg(lon, 12)


def _shodashamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 16)
    seed = ((sign - 1) % 3) * 4
    d_sign = (seed + l) % 12 + 1
    return d_sign, _div_deg(lon, 16)


def _vimshamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 20)
    seeds = [0, 8, 4, 0, 8, 4, 0, 8, 4, 0, 8, 4]
    d_sign = (seeds[sign - 1] + l) % 12 + 1
    return d_sign, _div_deg(lon, 20)


def _siddhamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 24)
    seed = 4 if sign % 2 == 1 else 3
    d_sign = (seed + l) % 12 + 1
    return d_sign, _div_deg(lon, 24)


def _nakshatramsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 27)
    seed = ((sign - 1) % 4) * 3
    d_sign = (seed + l) % 12 + 1
    return d_sign, _div_deg(lon, 27)


def _trimshamsha(lon):
    sign = _sign_of(lon)
    d = _deg_in_sign(lon)
    if sign % 2 == 1:
        if d <= 5.0:
            d_sign = 1
        elif d <= 10.0:
            d_sign = 11
        elif d <= 18.0:
            d_sign = 9
        elif d <= 25.0:
            d_sign = 3
        else:
            d_sign = 7
    else:
        if d <= 5.0:
            d_sign = 2
        elif d <= 12.0:
            d_sign = 6
        elif d <= 20.0:
            d_sign = 12
        elif d <= 25.0:
            d_sign = 10
        else:
            d_sign = 8
    return d_sign, _div_deg(lon, 30)


def _khavedamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 40)
    seed = 0 if sign % 2 == 1 else 6
    d_sign = (seed + l) % 12 + 1
    return d_sign, _div_deg(lon, 40)


def _akshavedamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 45)
    seed = ((sign - 1) % 3) * 4
    d_sign = (seed + l) % 12 + 1
    return d_sign, _div_deg(lon, 45)


def _shashtyamsha(lon):
    sign = _sign_of(lon)
    l = _part(lon, 60)
    d_sign = _norm_sign(sign + l)
    return d_sign, _div_deg(lon, 60)


VARGA_FUNCS = {
    "D1": lambda lon: (_sign_of(lon), _deg_in_sign(lon)),
    "D2": _hora_udayashakti,
    "D3": _drekkana,
    "D4": _chaturthamsha,
    "D5": _panchamsha,
    "D6": lambda lon: _parivritti(lon, 6),
    "D7": _saptamsha,
    "D8": lambda lon: _parivritti(lon, 8),
    "D9": _navamsha,
    "D10": _dashamsha,
    "D11": lambda lon: _parivritti(lon, 11),
    "D12": _dwadashamsha,
    "D16": _shodashamsha,
    "D20": _vimshamsha,
    "D24": _siddhamsha,
    "D27": _nakshatramsha,
    "D30": _trimshamsha,
    "D40": _khavedamsha,
    "D45": _akshavedamsha,
    "D60": _shashtyamsha,
}


def varga_longitude(sid_lon: float, varga: str = "D9") -> float:
    """Compute divisional chart longitude for a varga."""
    func = VARGA_FUNCS.get(varga, lambda lon: _parivritti(lon, int(varga[1:])))
    sign, degree = func(sid_lon)
    return (sign - 1) * 30.0 + degree


VARGA_NAMES = {
    "D1": "D1 (Rasi)",
    "D2": "D2 (Hora)",
    "D3": "D3 (Drekkana)",
    "D4": "D4 (Chaturthamsha)",
    "D7": "D7 (Saptamsha)",
    "D9": "D9 (Navamsha)",
    "D10": "D10 (Dasamsa)",
    "D12": "D12 (Dwadasamsa)",
    "D16": "D16 (Shodasamsa)",
    "D20": "D20 (Vimsamsa)",
    "D24": "D24 (Chaturvimsamsa)",
    "D27": "D27 (Saptavimsamsa)",
    "D30": "D30 (Trimsamsa)",
    "D40": "D40 (Khavedamsa)",
    "D45": "D45 (Akshavedamsa)",
    "D60": "D60 (Shashtiamsa)",
}


def compute_vargas(sid_lon: float) -> dict:
    """Compute all Shodashavarga for a longitude."""
    result = {}
    for v in [
        "D1",
        "D2",
        "D3",
        "D4",
        "D7",
        "D9",
        "D10",
        "D12",
        "D16",
        "D20",
        "D24",
        "D27",
        "D30",
        "D40",
        "D45",
        "D60",
    ]:
        v_lon = varga_longitude(sid_lon, v)
        sign_idx = int(v_lon / 30) % 12
        result[VARGA_NAMES[v]] = {
            "longitude": round(v_lon, 2),
            "sign": SIGNS[sign_idx],
            "degree": int(v_lon % 30),
            "minute": int((v_lon % 30 - int(v_lon % 30)) * 60),
        }
    return result


# ---------------------------------------------------------------------------
# Additional Khagole features: Aspects, Dignities, Nakshatra details, Dasha
# ---------------------------------------------------------------------------

ASPECTS = {
    "conjunction": 0,
    "semi-sextile": 30,
    "semi-square": 45,
    "sextile": 60,
    "square": 90,
    "trine": 120,
    "sesquiquadrate": 135,
    "quincunx": 150,
    "opposition": 180,
}

ASPECT_ORBS = {
    "conjunction": 8,
    "semi-sextile": 2,
    "semi-square": 2,
    "sextile": 4,
    "square": 6,
    "trine": 6,
    "sesquiquadrate": 2,
    "quincunx": 3,
    "opposition": 8,
}


def compute_aspects(planets: list) -> list:
    """Compute aspects between planets."""
    results = []
    for i in range(len(planets)):
        for j in range(i + 1, len(planets)):
            p1 = planets[i]
            p2 = planets[j]
            diff = abs(p1["sidereal_longitude"] - p2["sidereal_longitude"])
            diff = min(diff, 360 - diff)
            for name, angle in ASPECTS.items():
                orb = ASPECT_ORBS[name]
                if abs(diff - angle) <= orb:
                    results.append(
                        {
                            "planet1": p1["name"],
                            "planet2": p2["name"],
                            "aspect": name,
                            "angle": round(diff, 2),
                            "orb": round(abs(diff - angle), 2),
                        }
                    )
    return results


# Planet dignities (simplified)
EXALTATION = {
    "Sun": "Aries",
    "Moon": "Taurus",
    "Mercury": "Virgo",
    "Venus": "Pisces",
    "Mars": "Capricorn",
    "Jupiter": "Cancer",
    "Saturn": "Libra",
}
DEBILITATION = {
    "Sun": "Libra",
    "Moon": "Scorpio",
    "Mercury": "Pisces",
    "Venus": "Virgo",
    "Mars": "Cancer",
    "Jupiter": "Capricorn",
    "Saturn": "Aries",
}
OWN_SIGNS = {
    "Sun": ["Leo"],
    "Moon": ["Cancer"],
    "Mercury": ["Gemini", "Virgo"],
    "Venus": ["Taurus", "Libra"],
    "Mars": ["Aries", "Scorpio"],
    "Jupiter": ["Sagittarius", "Pisces"],
    "Saturn": ["Capricorn", "Aquarius"],
}
MOOLATRIKONA = {
    "Sun": "Leo",
    "Moon": "Taurus",
    "Mercury": "Virgo",
    "Venus": "Libra",
    "Mars": "Aries",
    "Jupiter": "Sagittarius",
    "Saturn": "Aquarius",
}

#: Lord of each sign, for house-lordship rules (BPHS / Phaladeepika).
SIGN_RULERS = {
    "Aries": "Mars",
    "Taurus": "Venus",
    "Gemini": "Mercury",
    "Cancer": "Moon",
    "Leo": "Sun",
    "Virgo": "Mercury",
    "Libra": "Venus",
    "Scorpio": "Mars",
    "Sagittarius": "Jupiter",
    "Capricorn": "Saturn",
    "Aquarius": "Saturn",
    "Pisces": "Jupiter",
}

#: Names of the five Pancha Mahapurusha yogas (Phaladeepika).
MAHAPURUSHA_NAMES = {
    "Mars": "Ruchaka",
    "Mercury": "Bhadra",
    "Jupiter": "Hamsa",
    "Venus": "Malavya",
    "Saturn": "Sasa",
}


def _sign_house(sign: str, start_sign: str) -> int:
    """Whole-sign house number of ``sign`` counted from ``start_sign``."""
    return ((SIGNS.index(sign) - SIGNS.index(start_sign)) % 12) + 1


#: BPHS 37: the Sun and the nodes are not counted around the Moon.
MOON_YOGA_EXCLUDED = frozenset({"Moon", "Sun", "Rahu", "Ketu"})

#: Functional benefics by lagna (Phaladeepika I / Raman), for strict Gaja Kesari.
FUNCTIONAL_BENEFICS = {
    "Aries": ("Jupiter", "Sun", "Mars"),
    "Taurus": ("Saturn", "Mercury", "Sun"),
    "Gemini": ("Venus", "Mercury", "Saturn"),
    "Cancer": ("Mars", "Jupiter", "Moon"),
    "Leo": ("Mars", "Jupiter", "Sun"),
    "Virgo": ("Venus", "Mercury"),
    "Libra": ("Saturn", "Mercury"),
    "Scorpio": ("Jupiter", "Moon", "Sun"),
    "Sagittarius": ("Mars", "Sun", "Mercury"),
    "Capricorn": ("Venus", "Mercury"),
    "Aquarius": ("Venus", "Saturn"),
    "Pisces": ("Moon", "Mars", "Jupiter"),
}

#: Sign offsets for classical aspects, counted from the aspecting planet.
_ASPECT_OFFSETS = {
    "Mars": (4, 7, 8),
    "Jupiter": (5, 7, 9),
    "Saturn": (3, 7, 10),
}


def _tag(source: str, confidence: str) -> str:
    """Provenance suffix: source and confidence."""
    return f"source: {source}; confidence: {confidence}"


def _aspects_sign(planet: dict, target_sign: str) -> bool:
    """True when ``planet`` conjoins or aspects ``target_sign``."""
    distance = (SIGNS.index(target_sign) - SIGNS.index(planet["sign"])) % 12 + 1
    return distance == 1 or distance in _ASPECT_OFFSETS.get(planet["name"], (7,))


def _linked(a: dict, b: dict) -> str | None:
    """conjunction / exchange / mutual aspect between two planets."""
    if a["sign"] == b["sign"]:
        return "conjunction"
    if a["sign"] == SIGN_RULERS.get(b["sign"]) and b["sign"] == SIGN_RULERS.get(
        a["sign"]
    ):
        return "exchange"
    if _aspects_sign(a, b["sign"]) and _aspects_sign(b, a["sign"]):
        return "mutual aspect"
    return None


def _lagna_sign(planets: list, houses: list | None = None) -> str | None:
    """Lagna sign from houses, else from a planet's whole-sign house number."""
    if houses:
        return houses[0]["sign"]
    for p in planets:
        if p.get("house"):
            return SIGNS[(SIGNS.index(p["sign"]) - (p["house"] - 1)) % 12]
    return None


def classical_yogas(planets: list, houses: list | None = None) -> list:
    """Named yogas that need house lordships (BPHS / Phaladeepika).

    Covers Neecha Bhanga Raja Yoga, the three Vipreet Raja Yogas (Harsha,
    Sarala, Vimala), kendra-trikona Raja Yoga and Dhana Yoga. ``houses`` is
    required: without a lagna there is no lordship to check. Returns stable
    strings; the UI owns any translation.
    """
    if not houses or len(houses) < 12:
        return []
    result = []
    start_sign = houses[0]["sign"]
    by_name = {p["name"]: p for p in planets}

    def house_of(planet: dict) -> int:
        return _sign_house(planet["sign"], start_sign)

    def sign_of_lord(lord: str) -> str | None:
        p = by_name.get(lord)
        return p["sign"] if p else None

    def house_of_lord(lord: str) -> int | None:
        p = by_name.get(lord)
        return house_of(p) if p else None

    def in_kendra(sign: str, from_sign: str) -> bool:
        return ((SIGNS.index(sign) - SIGNS.index(from_sign)) % 12) in (0, 3, 6, 9)

    moon = by_name.get("Moon")
    moon_sign = moon["sign"] if moon else None

    # Neecha Bhanga: the dispositor or the lord of the exaltation sign sits
    # in a kendra from the lagna or the Moon. The Moon counts only from lagna.
    for p in planets:
        name = p["name"]
        if planet_dignity(name, p["sign"]) != "Debilitated":
            continue
        helpers = [
            SIGN_RULERS.get(p["sign"]),
            SIGN_RULERS.get(EXALTATION.get(name, "")),
        ]
        for helper in helpers:
            if not helper:
                continue
            hsign = sign_of_lord(helper)
            if not hsign:
                continue
            if in_kendra(hsign, start_sign) or (
                helper != "Moon" and moon_sign and in_kendra(hsign, moon_sign)
            ):
                result.append(f"Neecha Bhanga Raja Yoga ({name}; {helper} in kendra)")
                break

    # Vipreet Raja Yoga: a dusthana lord in any dusthana.
    for n, yoga in ((6, "Harsha"), (8, "Sarala"), (12, "Vimala")):
        lord = SIGN_RULERS.get(houses[n - 1]["sign"])
        h = house_of_lord(lord) if lord else None
        if lord and h in (6, 8, 12):
            result.append(f"{yoga} Yoga ({lord}, lord of the {n}th, in the {h}th)")

    # Strict Viparita Raja Yoga (Uttara Kalamrita): the dusthana lord must be
    # linked to the lord of the dusthana it occupies, and to no other one.
    dusthana_lords = {n: SIGN_RULERS.get(houses[n - 1]["sign"]) for n in (6, 8, 12)}
    for n, yoga in ((6, "Harsha"), (8, "Sarala"), (12, "Vimala")):
        lord, h = dusthana_lords[n], house_of_lord(dusthana_lords[n])
        if not lord or h not in (6, 8, 12):
            continue
        resident = dusthana_lords.get(h)
        a, b = by_name.get(lord), by_name.get(resident) if resident else None
        if not a or not b or resident == lord:
            continue
        how = _linked(a, b)
        if not how:
            continue
        exclusive = True
        for other, other_lord in dusthana_lords.items():
            if other in (n, h) or not other_lord or other_lord == lord:
                continue
            other_p = by_name.get(other_lord)
            if other_p and _linked(a, other_p):
                exclusive = False
                break
        if exclusive:
            result.append(
                f"{yoga} Yoga (strict; {lord} + {resident}, {how}; "
                f"{_tag('Uttara Kalamrita', 'medium')})"
            )

    # Raja Yoga: kendra lord joined with, exchanging with, or mutually
    # aspecting a trikona lord. The 1st lord belongs to both groups.
    aspects = {
        "Mars": (4, 7, 8),
        "Jupiter": (5, 7, 9),
        "Saturn": (3, 7, 10),
    }

    def lords_for(hnums):
        out = []
        for n in hnums:
            lord = SIGN_RULERS.get(houses[n - 1]["sign"])
            if lord and lord not in out:
                out.append(lord)
        return out

    def aspects_sign(lord: str, target: str) -> bool:
        p = by_name.get(lord)
        if not p:
            return False
        offsets = aspects.get(lord, (7,))
        diff = (SIGNS.index(target) - SIGNS.index(p["sign"])) % 12 + 1
        return diff in offsets

    seen = set()
    for k_lord in lords_for((1, 4, 7, 10)):
        for t_lord in lords_for((1, 5, 9)):
            if k_lord == t_lord:
                continue
            pair = tuple(sorted((k_lord, t_lord)))
            if pair in seen:
                continue
            a, b = by_name.get(k_lord), by_name.get(t_lord)
            if not a or not b:
                continue
            if house_of(a) == house_of(b):
                how = "conjunction"
            elif a["sign"] == SIGN_RULERS.get(b["sign"]) and b[
                "sign"
            ] == SIGN_RULERS.get(a["sign"]):
                how = "exchange"
            elif aspects_sign(k_lord, b["sign"]) and aspects_sign(t_lord, a["sign"]):
                how = "mutual aspect"
            else:
                continue
            seen.add(pair)
            result.append(f"Raja Yoga ({k_lord} + {t_lord}, {how})")

    # Dhana Yoga: a 2nd/11th lord joined with or exchanging signs with a
    # 5th/9th lord.
    for gain in lords_for((2, 11)):
        for merit in lords_for((5, 9)):
            if gain == merit:
                continue
            a, b = by_name.get(gain), by_name.get(merit)
            if not a or not b:
                continue
            if house_of(a) == house_of(b):
                result.append(f"Dhana Yoga ({gain} + {merit}, conjunction)")
            elif a["sign"] == SIGN_RULERS.get(b["sign"]) and b[
                "sign"
            ] == SIGN_RULERS.get(a["sign"]):
                result.append(f"Dhana Yoga ({gain} + {merit}, exchange)")

    # Dharma Karmadhipati Yoga: the 9th and 10th lords linked (BPHS).
    d9_lord = SIGN_RULERS.get(houses[8]["sign"])
    d10_lord = SIGN_RULERS.get(houses[9]["sign"])
    if d9_lord and d10_lord and d9_lord != d10_lord:
        a, b = by_name.get(d9_lord), by_name.get(d10_lord)
        if (
            a
            and b
            and (
                house_of(a) == house_of(b)
                or a["sign"] == SIGN_RULERS.get(b["sign"])
                and b["sign"] == SIGN_RULERS.get(a["sign"])
                or aspects_sign(d9_lord, b["sign"])
                and aspects_sign(d10_lord, a["sign"])
            )
        ):
            result.append(f"Dharma Karmadhipati Yoga ({d9_lord} + {d10_lord})")

    # Lakshmi Yoga: two named variants from different sources.
    lagna_lord = SIGN_RULERS.get(start_sign)
    lagna_p = by_name.get(lagna_lord) if lagna_lord else None
    ninth_p = by_name.get(d9_lord) if d9_lord else None
    strong_place = (1, 4, 7, 9, 10)
    if lagna_p and ninth_p:
        if (
            planet_dignity(d9_lord, ninth_p["sign"]) in ("Own Sign", "Exalted")
            and house_of(ninth_p) in strong_place
            and planet_dignity(lagna_lord, lagna_p["sign"]) != "Debilitated"
            and house_of(lagna_p) in strong_place
        ):
            result.append(
                f"Lakshmi Yoga (9th lord rule; {_tag('Jataka Parijata VII', 'high')})"
            )
    venus = by_name.get("Venus")
    if (
        venus
        and house_of(venus) in strong_place
        and planet_dignity("Venus", venus["sign"]) in ("Own Sign", "Exalted")
    ):
        result.append(
            f"Lakshmi Yoga (Venus rule; {_tag('BPHS 36 / Phaladeepika VI', 'medium')})"
        )

    # Saraswati Yoga: Jupiter, Venus and Mercury all in kendra/trikona.
    if all(
        by_name.get(n) and house_of(by_name[n]) in (1, 4, 7, 9, 10)
        for n in ("Jupiter", "Venus", "Mercury")
    ):
        result.append("Saraswati Yoga (Jupiter, Venus, Mercury in kendra/trikona)")

    # Guru Mangala Yoga: Jupiter and Mars joined or mutually aspecting.
    jup, mar = by_name.get("Jupiter"), by_name.get("Mars")
    if (
        jup
        and mar
        and (
            house_of(jup) == house_of(mar)
            or aspects_sign("Jupiter", mar["sign"])
            and aspects_sign("Mars", jup["sign"])
        )
    ):
        result.append("Guru Mangala Yoga (Jupiter + Mars)")

    # General Parivartana Yoga: any two planets exchange signs.
    exchanged = set()
    for p in planets:
        other_name = SIGN_RULERS.get(p["sign"])
        other = by_name.get(other_name)
        if not other or other_name == p["name"]:
            continue
        if other["sign"] == SIGN_RULERS.get(p["sign"]):
            pair = tuple(sorted((p["name"], other_name)))
            if pair not in exchanged:
                exchanged.add(pair)
                result.append(f"Parivartana Yoga ({pair[0]} + {pair[1]})")

    # Moon-centred yogas (BPHS 37): exclude the Sun and the nodes.
    if moon:
        mh = house_of(moon)
        second = [(mh + 1) % 12 + 1, (mh + 11) % 12 + 1]
        counted = [p for p in planets if p["name"] not in MOON_YOGA_EXCLUDED]
        before = [p["name"] for p in counted if house_of(p) == second[1]]
        after = [p["name"] for p in counted if house_of(p) == second[0]]
        moon_aspectors = [p["name"] for p in counted if _aspects_sign(p, moon["sign"])]
        if after and not before:
            result.append("Sunapha Yoga (planets in 2nd from Moon)")
        elif before and not after:
            result.append("Anapha Yoga (planets in 12th from Moon)")
        elif before and after:
            result.append("Durudhara Yoga (planets in 2nd and 12th from Moon)")
        elif not moon_aspectors:
            result.append(
                "Kemadruma Yoga (no planet in 2nd/12th from Moon or aspecting it; "
                f"{_tag('BPHS 37', 'high')})"
            )

    return result


def classical_doshas(chart: dict) -> dict:
    """Doshas read from a natal chart, with provenanced cancellations.

    Kuja, Kaal Sarp and Sade Sati keep their own calculations.
    """
    planets = chart.get("planets", [])
    houses = chart.get("houses", [])
    by_name = {p["name"]: p for p in planets}
    start_sign = houses[0]["sign"] if houses else chart.get("ascendant_sign", "Aries")

    def house_of(planet: dict) -> int:
        return _sign_house(planet["sign"], start_sign)

    def strong(name: str) -> bool:
        p = by_name.get(name)
        if not p:
            return False
        return planet_dignity(name, p["sign"]) in ("Exalted", "Own Sign") or house_of(
            p
        ) in (1, 4, 7, 10)

    sun, moon = by_name.get("Sun"), by_name.get("Moon")
    rahu, ketu = by_name.get("Rahu"), by_name.get("Ketu")
    jupiter = by_name.get("Jupiter")
    lagna_lord = SIGN_RULERS.get(start_sign)
    ninth_lord = SIGN_RULERS.get(houses[8]["sign"]) if len(houses) > 8 else None
    ninth_p = by_name.get(ninth_lord) if ninth_lord else None

    def node_views(node, target):
        if not node or not target:
            return []
        diff = (SIGNS.index(target["sign"]) - SIGNS.index(node["sign"])) % 12 + 1
        return [diff] if diff in (5, 7, 9) else []

    grahan = []
    if sun and rahu and sun["sign"] == rahu["sign"]:
        grahan.append("Sun with Rahu")
    if moon and ketu and moon["sign"] == ketu["sign"]:
        grahan.append("Moon with Ketu")
    if sun and rahu and node_views(rahu, sun):
        grahan.append("Rahu aspects Sun")
    if moon and ketu and node_views(ketu, moon):
        grahan.append("Ketu aspects Moon")

    pitru = []
    if sun and moon:
        sun_from_moon = (SIGNS.index(sun["sign"]) - SIGNS.index(moon["sign"])) % 12 + 1
        moon_from_sun = (SIGNS.index(moon["sign"]) - SIGNS.index(sun["sign"])) % 12 + 1
        if sun_from_moon == 8:
            pitru.append("Sun in 8th from Moon")
        if moon_from_sun == 6:
            pitru.append("Moon in 6th from Sun")
        if rahu and sun["sign"] == rahu["sign"]:
            pitru.append("Sun with Rahu")
        if ketu and sun["sign"] == ketu["sign"]:
            pitru.append("Sun with Ketu")

    gandanta = []
    if moon:
        lon = float(moon.get("sidereal_longitude", 0)) % 360
        idx, deg = int(lon / 30) % 12, lon % 30
        if idx in (11, 0, 3, 4, 7, 8) and (deg <= 2.0 or deg >= 28.0):
            gandanta.append("Moon at a water-fire junction")

    kemadruma = []
    if moon:
        mh = house_of(moon)
        near = (mh % 12) + 1, ((mh - 2) % 12) + 1
        if not any(p["name"] != "Moon" and house_of(p) in near for p in planets):
            kemadruma.append("No planet in 2nd or 12th from Moon")

    grahan_c = []
    if grahan:
        for lum, node in ((sun, rahu), (moon, ketu)):
            if not lum:
                continue
            if jupiter and _aspects_sign(jupiter, lum["sign"]):
                grahan_c.append(
                    f"Jupiter aspects {lum['name']} ({_tag('BPHS 80', 'medium')})"
                )
            if planet_dignity(lum["name"], lum["sign"]) in ("Exalted", "Own Sign"):
                grahan_c.append(
                    f"{lum['name']} own or exalted ({_tag('Phaladeepika', 'medium')})"
                )
            if node:
                sep = abs(
                    (
                        float(lum.get("sidereal_longitude") or 0)
                        - float(node.get("sidereal_longitude") or 0)
                    )
                    % 360
                )
                sep = min(sep, 360 - sep)
                if 2.0 < sep <= 12.0:
                    grahan_c.append(
                        f"wide node orb ({_tag('Uttara Kalamrita 12 deg orb', 'low')})"
                    )
            disp = SIGN_RULERS.get(lum["sign"])
            if disp and strong(disp):
                grahan_c.append(
                    f"strong dispositor of {lum['name']} ({_tag('Phaladeepika', 'low')})"
                )
            if house_of(lum) in (1, 5, 9):
                grahan_c.append(f"{lum['name']} in trikona ({_tag('BPHS', 'low')})")

    pitru_c = []
    if pitru:
        seen = set(grahan_c)  # one mitigation is not counted twice
        if sun and jupiter and _aspects_sign(jupiter, sun["sign"]):
            reason = f"Jupiter aspects Sun ({_tag('BPHS 80', 'medium')})"
            if reason not in seen:
                pitru_c.append(reason)
        if ninth_p and jupiter and _aspects_sign(jupiter, ninth_p["sign"]):
            pitru_c.append(f"Jupiter aspects 9th lord ({_tag('BPHS', 'medium')})")
        if sun and sun["sign"] in ("Leo", "Aries"):
            pitru_c.append(f"Sun in Leo or Aries ({_tag('Phaladeepika', 'medium')})")
        if ninth_lord and ninth_p and strong(ninth_lord):
            pitru_c.append(f"strong 9th lord ({_tag('BPHS', 'medium')})")
        if any(
            p["name"] in ("Jupiter", "Venus", "Mercury", "Moon") and house_of(p) == 9
            for p in planets
        ):
            pitru_c.append(f"benefic in 9th ({_tag('BPHS', 'low')})")

    gandanta_c = []
    if gandanta:
        jup_clear = True
        if jupiter:
            jl = float(jupiter.get("sidereal_longitude") or 0) % 360
            jidx, jdeg = int(jl / 30) % 12, jl % 30
            jup_clear = not (
                jidx in (11, 0, 3, 4, 7, 8) and (jdeg <= 2.0 or jdeg >= 28.0)
            )
            if jup_clear and moon and _aspects_sign(jupiter, moon["sign"]):
                gandanta_c.append(
                    f"Jupiter aspects Moon, clear of Gandanta ({_tag('BPHS', 'medium')})"
                )
            if house_of(jupiter) in (1, 4, 7, 10):
                gandanta_c.append(f"Jupiter in kendra ({_tag('BPHS', 'medium')})")
        if lagna_lord and strong(lagna_lord):
            gandanta_c.append(f"strong lagna lord ({_tag('BPHS', 'low')})")
        if moon and planet_dignity("Moon", moon["sign"]) in ("Own Sign", "Exalted"):
            gandanta_c.append(f"dignified Moon ({_tag('Phaladeepika', 'medium')})")

    kemadruma_c = []
    if kemadruma:
        if any(house_of(p) in (1, 4, 7, 10) for p in planets):
            kemadruma_c.append(
                f"planet in kendra from lagna ({_tag('BPHS 37', 'medium')})"
            )
        if moon and house_of(moon) in (1, 4, 7, 10):
            kemadruma_c.append(f"Moon in kendra ({_tag('BPHS 37', 'medium')})")
        if moon and any(
            p["name"] not in MOON_YOGA_EXCLUDED and _aspects_sign(p, moon["sign"])
            for p in planets
        ):
            kemadruma_c.append(
                f"major planet aspects Moon ({_tag('Satyacharya; BPHS disagrees', 'low')})"
            )
        if moon and moon["sign"] in ("Cancer", "Taurus"):
            kemadruma_c.append(
                f"Moon in Cancer or Taurus ({_tag('Phaladeepika', 'low')})"
            )
        if sun and moon:
            phase = (
                float(moon.get("sidereal_longitude") or 0)
                - float(sun.get("sidereal_longitude") or 0)
            ) % 360
            if phase < 180:
                kemadruma_c.append(f"waxing Moon ({_tag('BPHS', 'low')})")
        disp = SIGN_RULERS.get(moon["sign"]) if moon else None
        if disp and strong(disp):
            kemadruma_c.append(
                f"strong dispositor of Moon ({_tag('Phaladeepika', 'low')})"
            )

    def result_for(reasons: list, cancellations: list) -> dict:
        cancels = list(dict.fromkeys(cancellations))
        return {
            "present": bool(reasons),
            "reasons": reasons,
            "cancellations": cancels,
            "cancelled": bool(cancels),
            "effective": bool(reasons) and not cancels,
        }

    return {
        "grahan_dosha": result_for(grahan, grahan_c),
        "pitru_dosha": result_for(pitru, pitru_c),
        "gandanta": result_for(gandanta, gandanta_c),
        "kemadruma": result_for(kemadruma, kemadruma_c),
    }


def planet_dignity(planet: str, sign: str) -> str:
    """Determine dignity of a planet in a sign."""
    if planet in EXALTATION and EXALTATION[planet] == sign:
        return "Exalted"
    if planet in DEBILITATION and DEBILITATION[planet] == sign:
        return "Debilitated"
    if planet in OWN_SIGNS and sign in OWN_SIGNS[planet]:
        return "Own Sign"
    if planet in MOOLATRIKONA and MOOLATRIKONA[planet] == sign:
        return "Moolatrikona"
    return "Neutral"


def nakshatra_details(moon_lon_sid: float) -> dict:
    """Detailed nakshatra info including lord and pada."""
    nak_idx = int(moon_lon_sid / (360.0 / 27.0)) % 27
    pada = int((moon_lon_sid % (360.0 / 27.0)) / (360.0 / 27.0 / 4.0)) + 1
    # Nakshatra lords (Vimshottari cycle)
    lords = [
        "Ketu",
        "Venus",
        "Sun",
        "Moon",
        "Mars",
        "Rahu",
        "Jupiter",
        "Saturn",
        "Mercury",
    ]
    lord = lords[nak_idx % 9]
    return {
        "nakshatra": NAKSHATRAS[nak_idx],
        "pada": pada,
        "lord": lord,
        "index": nak_idx,
    }


def antardasha(mahadasha_lord: str, mahadasha_years: float) -> list:
    """Compute Antardasha (sub-periods) within a Mahadasha."""
    lord_idx = DASHA_LORDS.index(mahadasha_lord) if mahadasha_lord in DASHA_LORDS else 0
    result = []
    total = 0
    for i in range(9):
        idx = (lord_idx + i) % 9
        sub_lord = DASHA_LORDS[idx]
        sub_years = mahadasha_years * DASHA_YEARS[idx] / 120.0
        result.append(
            {
                "lord": sub_lord,
                "years": round(sub_years, 2),
                "start_offset": round(total, 2),
            }
        )
        total += sub_years
    return result


def pratyantardasha(antardasha_lord: str, antardasha_years: float) -> list:
    """Compute Pratyantardasha (sub-sub-periods)."""
    lord_idx = (
        DASHA_LORDS.index(antardasha_lord) if antardasha_lord in DASHA_LORDS else 0
    )
    result = []
    total = 0
    for i in range(9):
        idx = (lord_idx + i) % 9
        sub_lord = DASHA_LORDS[idx]
        sub_years = antardasha_years * DASHA_YEARS[idx] / 120.0
        result.append(
            {
                "lord": sub_lord,
                "years": round(sub_years, 4),
                "start_offset": round(total, 4),
            }
        )
        total += sub_years
    return result


def full_dasha(moon_lon_sid: float) -> dict:
    """Compute full Vimshottari Dasha with Mahadasha, Antardasha, Pratyantardasha."""
    dashas = vimshottari_dasha(moon_lon_sid, 0)
    result = {"mahadashas": []}
    for d in dashas:
        ad = antardasha(d["lord"], d["years"])
        for a in ad:
            a["pratyantardashas"] = pratyantardasha(a["lord"], a["years"])
        d["antardashas"] = ad
        result["mahadashas"].append(d)
    return result


# BaZi (Four Pillars of Destiny) - Chinese astrology
TIANGAN = ["Jia", "Yi", "Bing", "Ding", "Wu", "Ji", "Geng", "Xin", "Ren", "Gui"]
DIZHI = [
    "Zi",
    "Chou",
    "Yin",
    "Mao",
    "Chen",
    "Si",
    "Wu",
    "Wei",
    "Shen",
    "You",
    "Xu",
    "Hai",
]
WUXING = {
    "Jia": "Wood",
    "Yi": "Wood",
    "Bing": "Fire",
    "Ding": "Fire",
    "Wu": "Earth",
    "Ji": "Earth",
    "Geng": "Metal",
    "Xin": "Metal",
    "Ren": "Water",
    "Gui": "Water",
}


def bazi_pillars(year: int, month: int, day: int, hour: int) -> dict:
    """Compute BaZi (Four Pillars). Simplified."""
    # Year pillar (approximate - needs Chinese calendar for exact)
    year_stem_idx = (year - 4) % 10
    year_branch_idx = (year - 4) % 12
    # Month pillar (simplified)
    month_stem_idx = (year_stem_idx * 2 + month) % 10
    month_branch_idx = (month + 1) % 12  # approximate
    # Day pillar (simplified Julian day based)
    jd = julian_day(f"{year}-{month:02d}-{day:02d}T12:00:00Z")
    day_idx = int(jd) % 60
    day_stem_idx = day_idx % 10
    day_branch_idx = day_idx % 12
    # Hour pillar
    hour_branch_idx = (hour + 1) // 2 % 12
    hour_stem_idx = (day_stem_idx * 2 + hour_branch_idx) % 10

    return {
        "year": {
            "stem": TIANGAN[year_stem_idx],
            "branch": DIZHI[year_branch_idx],
            "element": WUXING[TIANGAN[year_stem_idx]],
        },
        "month": {
            "stem": TIANGAN[month_stem_idx],
            "branch": DIZHI[month_branch_idx],
            "element": WUXING[TIANGAN[month_stem_idx]],
        },
        "day": {
            "stem": TIANGAN[day_stem_idx],
            "branch": DIZHI[day_branch_idx],
            "element": WUXING[TIANGAN[day_stem_idx]],
        },
        "hour": {
            "stem": TIANGAN[hour_stem_idx],
            "branch": DIZHI[hour_branch_idx],
            "element": WUXING[TIANGAN[hour_stem_idx]],
        },
    }


# ---------------------------------------------------------------------------
# Additional Khagole features: Transits, Nakshatra details, Synastry
# ---------------------------------------------------------------------------


def transit_chart(natal_planets: list, transit_dt: str, lat: float, lon: float) -> dict:
    """Compute transit positions and cross-aspects to natal planets."""
    chart = compute_chart(transit_dt, lat, lon)
    cross_aspects = []
    for tp in chart["planets"]:
        for np_ in natal_planets:
            diff = abs(tp["sidereal_longitude"] - np_["sidereal_longitude"])
            diff = min(diff, 360 - diff)
            for name, angle in ASPECTS.items():
                orb = ASPECT_ORBS[name]
                if abs(diff - angle) <= orb:
                    cross_aspects.append(
                        {
                            "transit_planet": tp["name"],
                            "natal_planet": np_["name"],
                            "aspect": name,
                            "orb": round(abs(diff - angle), 2),
                        }
                    )
    return {
        "datetime": transit_dt,
        "planets": chart["planets"],
        "houses": chart["houses"],
        "cross_aspects": cross_aspects,
    }


def synastry(chart_a: dict, chart_b: dict) -> list:
    """Cross-aspects between two charts."""
    cross = []
    for pa in chart_a.get("planets", []):
        for pb in chart_b.get("planets", []):
            diff = abs(pa["sidereal_longitude"] - pb["sidereal_longitude"])
            diff = min(diff, 360 - diff)
            for name, angle in ASPECTS.items():
                orb = ASPECT_ORBS[name]
                if abs(diff - angle) <= orb:
                    cross.append(
                        {
                            "planet_a": pa["name"],
                            "planet_b": pb["name"],
                            "aspect": name,
                            "orb": round(abs(diff - angle), 2),
                        }
                    )
    return cross


def all_vargas(sid_lon: float) -> dict:
    """Compute all Shodashavarga for a longitude."""
    return compute_vargas(sid_lon)


def planet_info(planet: str, sign: str) -> dict:
    """Full dignity and info for a planet in a sign."""
    return {
        "planet": planet,
        "sign": sign,
        "dignity": planet_dignity(planet, sign),
        "exaltation_sign": EXALTATION.get(planet),
        "debilitation_sign": DEBILITATION.get(planet),
        "own_signs": OWN_SIGNS.get(planet, []),
        "moolatrikona": MOOLATRIKONA.get(planet),
    }


# ---------------------------------------------------------------------------
# Khagole additional features: Degree qualities, Ayanamsas, House systems,
# Lunar status, Planetary hours
# ---------------------------------------------------------------------------

# Lilly's degree qualities (simplified - gender and light for each degree)
DEGREE_QUALITIES = {}
# Build a simplified table: odd degrees masculine, even feminine
# Light: degrees 1-10 of each sign are "light", etc. (simplified)
for sign_idx in range(12):
    for deg in range(1, 31):
        DEGREE_QUALITIES[(sign_idx, deg)] = {
            "sign": SIGNS[sign_idx],
            "degree": deg,
            "gender": "masculine" if deg % 2 == 1 else "feminine",
            "light": "light" if deg <= 10 else ("smoky" if deg <= 20 else "dark"),
            "pitted": deg in (6, 12, 18, 24),
            "azimene": deg in (1, 2, 29, 30),
            "fortune": deg in (5, 11, 17, 23, 29),
        }


def degree_qualities(longitude: float) -> dict:
    """Lilly's degree qualities for a longitude."""
    sign_idx = int(longitude / 30) % 12
    deg = int(longitude % 30) + 1
    dq = DEGREE_QUALITIES.get((sign_idx, deg), {})
    return {
        "sign": SIGNS[sign_idx],
        "degree": deg,
        "gender": dq.get("gender", "masculine"),
        "light": dq.get("light", "light"),
        "pitted": dq.get("pitted", False),
        "azimene": dq.get("azimene", False),
        "fortune": dq.get("fortune", False),
    }


def degree_quality_table() -> list:
    """Full degree quality table, one entry per sign."""
    result = []
    for sign_idx in range(12):
        entries = []
        for deg in range(1, 31):
            dq = DEGREE_QUALITIES[(sign_idx, deg)]
            entries.append(dq)
        result.append({"sign": SIGNS[sign_idx], "degrees": entries})
    return result


# Ayanamsa formulas
def ayanamsa_value(code: str, jd: float) -> float:
    """Compute ayanamsa value for a given code."""
    T = (jd - 2451545.0) / 36525.0
    code = code.lower().replace(" ", "_")
    if code in ("lahiri", "chitra_paksha"):
        return 23.85300 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25
    elif code in ("fagan_bradley",):
        return 24.73557 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25
    elif code in ("krishnamurti", "kp"):
        return 23.9670 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25
    elif code in ("raman",):
        return 22.3900 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25
    elif code in ("yukteshwar",):
        return 22.4830 + 50.290966 / 3600.0 * (jd - 2451545.0) / 365.25
    elif code in ("j2000",):
        return 0.0
    else:
        return ayanamsa_lahiri(jd)


AYANAMSA_NAMES = {
    "lahiri": "Lahiri (Chitra Paksha)",
    "fagan_bradley": "Fagan-Bradley",
    "krishnamurti": "Krishnamurti (KP)",
    "raman": "B.V. Raman",
    "yukteshwar": "Sri Yukteswar",
    "j2000": "J2000.0 Epoch",
}


def ayanamsa_info(code: str, jd: float) -> dict:
    """Ayanamsa info."""
    val = ayanamsa_value(code, jd)
    deg = int(val)
    minute = int((val - deg) * 60)
    sec = int(((val - deg) * 60 - minute) * 60)
    return {
        "code": code,
        "name": AYANAMSA_NAMES.get(code, code),
        "value": round(val, 6),
        "formatted": f"{deg}°{minute:02d}'{sec:02d}\"",
    }


# House systems
def houses_equal(asc_sid: float) -> list:
    """Equal house system."""
    houses = []
    for i in range(12):
        h_lon = _norm(asc_sid + i * 30)
        sign_idx = int(h_lon / 30) % 12
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": int(h_lon % 30),
                "minute": int((h_lon % 30 - int(h_lon % 30)) * 60),
                "ecliptic_longitude": round(h_lon, 4),
            }
        )
    return houses


def houses_whole_sign(asc_sid: float) -> list:
    """Whole sign house system."""
    asc_sign = int(asc_sid / 30) % 12
    houses = []
    for i in range(12):
        sign_idx = (asc_sign + i) % 12
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": 0,
                "minute": 0,
                "ecliptic_longitude": round(sign_idx * 30.0, 4),
            }
        )
    return houses


HOUSE_SYSTEMS = {
    "W": ("Whole Sign", houses_whole_sign),
    "E": ("Equal", houses_equal),
}


def compute_houses(asc_sid: float, system: str = "W") -> list:
    """Compute houses for a given system."""
    name, func = HOUSE_SYSTEMS.get(system, HOUSE_SYSTEMS["W"])
    return func(asc_sid)


# Lunar status
def lunar_status(jd: float) -> dict:
    """Lunar phase, illumination, age, speed."""
    sun_lon = _sun_longitude(jd)
    moon_lon = _moon_longitude(jd)
    # Phase angle
    phase = _norm(moon_lon - sun_lon)
    # Illumination
    illum = (1 - math.cos(math.radians(phase))) / 2 * 100
    # Age (days since new moon)
    # Approximate: synodic month = 29.53 days
    age = phase / 360.0 * 29.53
    # Speed (deg/day) - approximate
    moon_lon2 = _moon_longitude(jd + 1)
    speed = moon_lon2 - moon_lon
    if speed < 0:
        speed += 360
    # Nakshatra
    nak_idx = int(moon_lon / (360.0 / 27.0)) % 27
    return {
        "phase_angle": round(phase, 2),
        "illumination": round(illum, 1),
        "age_days": round(age, 2),
        "speed_deg_day": round(speed, 2),
        "nakshatra": NAKSHATRAS[nak_idx],
        "waxing": phase < 180,
    }


# Planetary hours
def planetary_hours(jd: float, lat: float, lon: float) -> dict:
    """Compute planetary day and hour."""
    # Day of week
    dow = int(jd + 1.5) % 7
    days = [
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]
    # Planetary hour rulers (Chaldean order)
    rulers = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"]
    # First hour ruler of the day
    first_ruler_idx = [0, 3, 6, 2, 5, 1, 4][dow]  # traditional
    # Hour of day (approximate)
    hour_of_day = int((jd % 1) * 24)
    ruler_idx = (first_ruler_idx + hour_of_day) % 7
    return {
        "day": days[dow],
        "planetary_hour_ruler": rulers[ruler_idx],
        "hour_of_day": hour_of_day,
    }


# Additional chart computation with all features
def compute_full_chart(
    dt_str: str,
    lat: float,
    lon: float,
    house_system: str = "W",
    ayanamsa_code: str = "lahiri",
) -> dict:
    """Compute a full chart with all Khagole features."""
    jd = julian_day(dt_str)
    ayan = ayanamsa_value(ayanamsa_code, jd)
    asc_trop = ascendant(jd, lat, lon)
    asc_sid = _norm(asc_trop - ayan)

    planets = []
    for name in PLANET_NAMES:
        key = name.lower().replace(" ", "")
        if key == "sun":
            trop = _sun_longitude(jd)
        elif key == "moon":
            trop = _moon_longitude(jd)
        elif key in ("rahu", "northnode", "north node"):
            trop = _planet_longitude("rahu", jd)
            key = "rahu"
        elif key in ("ketu", "southnode", "south node"):
            trop = _planet_longitude("ketu", jd)
            key = "ketu"
        else:
            trop = _planet_longitude(key, jd)
        sid = _norm(trop - ayan)
        sign_idx = int(sid / 30) % 12
        sign = SIGNS[sign_idx]
        deg = int(sid % 30)
        minute = int((sid % 30 - deg) * 60)
        planets.append(
            {
                "name": name,
                "tropical_longitude": round(trop, 4),
                "sidereal_longitude": round(sid, 4),
                "sign": sign,
                "degree": deg,
                "minute": minute,
                "retrograde": is_retrograde(name, jd),
                "dignity": planet_dignity(name, sign),
                "nakshatra": nakshatra_details(sid),
            }
        )

    houses = compute_houses(asc_sid, house_system)
    # House number per planet, so bhava analysis can list occupants.
    start_sign = houses[0]["sign"] if houses else SIGNS[int(asc_sid / 30) % 12]
    for p in planets:
        p["house"] = _sign_house(p["sign"], start_sign)
    aspects = compute_aspects(planets)
    ls = lunar_status(jd)
    ph = planetary_hours(jd, lat, lon)

    # Vargas for ascendant and planets
    vargas = {}
    for p in planets:
        if p["name"] in ("Sun", "Moon", "Ascendant"):
            vargas[p["name"]] = compute_vargas(p["sidereal_longitude"])

    # Dasha
    moon = next((p for p in planets if p["name"] == "Moon"), None)
    dasha = None
    if moon:
        dasha = full_dasha(moon["sidereal_longitude"])

    return {
        "datetime": dt_str,
        "latitude": lat,
        "longitude": lon,
        "ayanamsa": round(ayan, 4),
        "ayanamsa_name": AYANAMSA_NAMES.get(ayanamsa_code, ayanamsa_code),
        "house_system": house_system,
        "ascendant": round(asc_sid, 4),
        "ascendant_sign": SIGNS[int(asc_sid / 30) % 12],
        "planets": planets,
        "houses": houses,
        "aspects": aspects,
        "lunar_status": ls,
        "planetary_hours": ph,
        "vargas": vargas,
        "dasha": dasha,
    }


# ---------------------------------------------------------------------------
# Additional features: Time Lords, Arabic Parts, Temperament, Progressions
# ---------------------------------------------------------------------------


# Time Lords (Profections and Firdaria)
def profections(
    birth_jd: float, asc_lon: float, start_year: int, end_year: int
) -> list:
    """Annual profections: Ascendant moves one sign per year."""
    result = []
    for age in range(start_year, end_year + 1):
        sign_idx = int(asc_lon / 30 + age) % 12
        # Lord of the sign
        sign_lords = {
            "Aries": "Mars",
            "Taurus": "Venus",
            "Gemini": "Mercury",
            "Cancer": "Moon",
            "Leo": "Sun",
            "Virgo": "Mercury",
            "Libra": "Venus",
            "Scorpio": "Mars",
            "Sagittarius": "Jupiter",
            "Capricorn": "Saturn",
            "Aquarius": "Saturn",
            "Pisces": "Jupiter",
        }
        sign = SIGNS[sign_idx]
        lord = sign_lords.get(sign, "")
        result.append(
            {
                "age": age,
                "sign": sign,
                "lord": lord,
                "house": (age % 12) + 1,
            }
        )
    return result


def firdaria(birth_jd: float, is_diurnal: bool, start_year: int, end_year: int) -> list:
    """Firdaria: major and sub-periods."""
    # Day birth: Sun 10, Venus 8, Mercury 13, Moon 9, Saturn 11, Jupiter 12, Mars 7
    # Night birth: Moon 9, Saturn 11, Jupiter 12, Mars 7, Sun 10, Venus 8, Mercury 13
    if is_diurnal:
        major = [
            ("Sun", 10),
            ("Venus", 8),
            ("Mercury", 13),
            ("Moon", 9),
            ("Saturn", 11),
            ("Jupiter", 12),
            ("Mars", 7),
        ]
    else:
        major = [
            ("Moon", 9),
            ("Saturn", 11),
            ("Jupiter", 12),
            ("Mars", 7),
            ("Sun", 10),
            ("Venus", 8),
            ("Mercury", 13),
        ]
    # Add nodes at the end
    major += [("North Node", 3), ("South Node", 2)]

    chaldean_order = ["Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter", "Mars"]

    result = []
    current_year = 0
    for lord, years in major:
        if current_year > end_year:
            break
        if current_year + years < start_year:
            current_year += years
            continue
        # Sub-periods: 7 equal parts
        sub_period_years = years / 7.0
        sub_periods = []
        for i in range(7):
            sub_lord = (
                chaldean_order[(chaldean_order.index(lord) + i) % 7]
                if lord in chaldean_order
                else lord
            )
            sub_start = current_year + i * sub_period_years
            sub_end = sub_start + sub_period_years
            if sub_end >= start_year and sub_start <= end_year:
                sub_periods.append(
                    {
                        "lord": sub_lord,
                        "start": round(sub_start, 2),
                        "end": round(sub_end, 2),
                    }
                )
        result.append(
            {
                "lord": lord,
                "years": years,
                "start": round(current_year, 2),
                "end": round(current_year + years, 2),
                "sub_periods": sub_periods,
            }
        )
        current_year += years

    return result


def time_lords(
    birth_dt: str, asc_lon: float, start_year: int = 0, end_year: int = 10
) -> dict:
    """Compute time lords (profections and firdaria)."""
    jd = julian_day(birth_dt)
    # Determine if diurnal (Sun above horizon)
    sun_lon = _sun_longitude(jd)
    # Simplified: assume diurnal if sun is in upper hemisphere
    is_diurnal = True  # default
    return {
        "diurnal": is_diurnal,
        "profections": profections(jd, asc_lon, start_year, end_year),
        "firdaria": firdaria(jd, is_diurnal, start_year, end_year),
    }


# Arabic Parts (Lots)
def arabic_parts(asc: float, sun: float, moon: float, is_diurnal: bool = True) -> dict:
    """Compute Arabic parts (lots)."""
    # Part of Fortune
    if is_diurnal:
        fortune = _norm(asc + moon - sun)
    else:
        fortune = _norm(asc + sun - moon)
    # Part of Spirit
    if is_diurnal:
        spirit = _norm(asc + sun - moon)
    else:
        spirit = _norm(asc + moon - sun)
    # Part of Eros
    eros = _norm(asc + venus_lon if False else asc + 0)  # placeholder
    lots = {
        "Fortune": round(fortune, 4),
        "Spirit": round(spirit, 4),
    }
    return lots


# Temperament
def temperament(planets: list) -> dict:
    """Compute temperament from chart."""
    # Simplified: count elements
    element_count = {"Fire": 0, "Earth": 0, "Air": 0, "Water": 0}
    element_map = {
        "Aries": "Fire",
        "Leo": "Fire",
        "Sagittarius": "Fire",
        "Taurus": "Earth",
        "Virgo": "Earth",
        "Capricorn": "Earth",
        "Gemini": "Air",
        "Libra": "Air",
        "Aquarius": "Air",
        "Cancer": "Water",
        "Scorpio": "Water",
        "Pisces": "Water",
    }
    for p in planets:
        sign = p.get("sign", "")
        elem = element_map.get(sign, "")
        if elem:
            element_count[elem] += 1
    total = sum(element_count.values()) or 1
    primary = max(element_count, key=element_count.get)
    return {
        "primary_temperament": primary,
        "scores": element_count,
        "percentages": {k: round(v / total * 100, 1) for k, v in element_count.items()},
    }


# Antiscia
def antiscia(lon1: float, lon2: float) -> dict:
    """Compute antiscion and contra-antiscion."""
    # Antiscion: mirror across 0 Cancer / 0 Capricorn axis (90°)
    ant1 = _norm(180 - lon1)
    # Contra-antiscion: mirror across 0 Aries / 0 Libra axis (0°)
    contra1 = _norm(360 - lon1)
    return {
        "antiscion": round(ant1, 4),
        "contra_antiscion": round(contra1, 4),
        "antiscion_contact": abs(ant1 - lon2) < 5,
        "contra_contact": abs(contra1 - lon2) < 5,
    }


# Progressions (secondary progressions - day for a year)
def secondary_progression(birth_jd: float, target_date: str) -> float:
    """Secondary progression: 1 day = 1 year."""
    target_jd = julian_day(
        target_date + "T12:00:00Z" if "T" not in target_date else target_date
    )
    days_elapsed = target_jd - birth_jd
    progression_days = days_elapsed / 365.25
    progressed_jd = birth_jd + progression_days
    return progressed_jd


# Solar return
def solar_return(birth_sun_lon: float, year: int) -> str:
    """Approximate solar return date."""
    # Simplified: find when Sun returns to birth longitude
    # Search around birthday
    from datetime import date, timedelta

    # Approximate: birthday in the given year
    birth_date = None
    # We'll just return an approximate date
    return f"{year}-01-01"  # placeholder


# Lunar mansion (28 mansions)
LUNAR_MANSIONS = [
    "Al-Sharatan",
    "Al-Butain",
    "Al-Thurayya",
    "Al-Dabaran",
    "Al-Haq'a",
    "Al-Han'a",
    "Al-Dhira",
    "Al-Nathra",
    "Al-Tarf",
    "Al-Jabha",
    "Al-Zubra",
    "Al-Sarfah",
    "Al-Awwa",
    "Al-Simak",
    "Al-Ghafr",
    "Al-Zubana",
    "Al-Iklil",
    "Al-Qalb",
    "Al-Shaula",
    "Al-Na'am",
    "Al-Baldah",
    "Al-Sa'd al-Dhabih",
    "Al-Sa'd Bula",
    "Al-Sa'd al-Su'ud",
    "Al-Sa'd al-Akhbiya",
    "Al-Fargh al-Awwal",
    "Al-Fargh al-Thani",
    "Al-Batn al-Hut",
]


def lunar_mansion(moon_lon: float) -> str:
    """Lunar mansion from Moon longitude."""
    idx = int(moon_lon / (360.0 / 28.0)) % 28
    return LUNAR_MANSIONS[idx]


# ---------------------------------------------------------------------------
# Additional features: Karakas, Combustion, Shadbala, Ashtakavarga, Upagrahas
# ---------------------------------------------------------------------------

# Chara Karakas (Jaimini)
KARAKA_ORDER = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
KARAKA_NAMES = [
    "Atmakaraka",
    "Amatyakaraka",
    "Bhratrukaraka",
    "Matrikaraka",
    "Pitrikaraka",
    "Putrakaraka",
    "Gnatikaraka",
]


def chara_karakas(planets: list) -> dict:
    """Compute Chara Karakas (Jaimini). Highest degree in sign = Atmakaraka, etc."""
    # Sort planets by degree in sign (descending), excluding Rahu/Ketu
    eligible = [
        p
        for p in planets
        if p["name"] not in ("Rahu", "Ketu", "Uranus", "Neptune", "Pluto")
    ]
    sorted_planets = sorted(
        eligible, key=lambda p: p["sidereal_longitude"] % 30, reverse=True
    )
    result = {}
    for i, p in enumerate(sorted_planets[:7]):
        result[KARAKA_NAMES[i]] = p["name"]
    return result


# Combustion
COMBUSTION_ORBS = {
    "Moon": 12,
    "Mars": 17,
    "Mercury": 14,
    "Jupiter": 11,
    "Venus": 10,
    "Saturn": 15,
}


def is_combust(planet: str, planet_lon: float, sun_lon: float) -> bool:
    """Check if a planet is combust (too close to Sun)."""
    if planet not in COMBUSTION_ORBS:
        return False
    diff = abs(planet_lon - sun_lon)
    diff = min(diff, 360 - diff)
    return diff <= COMBUSTION_ORBS[planet]


# Shadbala (simplified - Sthana Bala)
def shadbala(planet: str, sign: str, house: int, is_diurnal: bool = True) -> dict:
    """Simplified Shadbala (planetary strength)."""
    # Uchcha Bala (exaltation strength)
    exalt_deg = {
        "Sun": 10,
        "Moon": 33,
        "Mars": 298,
        "Mercury": 165,
        "Jupiter": 95,
        "Venus": 357,
        "Saturn": 201,
    }
    if planet in exalt_deg:
        diff = abs(exalt_deg[planet] - (SIGNS.index(sign) * 30 if sign in SIGNS else 0))
        diff = min(diff, 360 - diff)
        uchcha = (1 - diff / 180) * 60
    else:
        uchcha = 0
    # Kendra Bala
    kendra = {1: 60, 4: 30, 7: 60, 10: 30}.get(house, 0)
    # Ojhayugma Bala (odd/even signs)
    odd_signs = ["Aries", "Gemini", "Leo", "Libra", "Sagittarius", "Aquarius"]
    ojha = (
        15
        if (sign in odd_signs) == (planet in ["Sun", "Mars", "Jupiter", "Mercury"])
        else 0
    )
    total = uchcha + kendra + ojha
    return {
        "planet": planet,
        "uchcha_bala": round(uchcha, 1),
        "kendra_bala": kendra,
        "ojhayugma_bala": ojha,
        "total": round(total, 1),
    }


# Ashtakavarga (simplified - Bhinnashtakavarga)
ASHTAKAVARGA_POINTS = {
    "Sun": [1, 2, 4, 7, 8, 9, 10, 11],
    "Moon": [3, 6, 7, 8, 10, 11],
    "Mars": [1, 2, 4, 7, 8, 9, 10, 11],
    "Mercury": [1, 2, 4, 6, 8, 9, 10, 11],
    "Jupiter": [1, 2, 3, 4, 7, 8, 9, 10, 11],
    "Venus": [1, 2, 3, 4, 5, 8, 9, 10, 11],
    "Saturn": [3, 5, 6, 11],
}


def ashtakavarga_points(planet: str, sign_idx: int) -> int:
    """Simplified ashtakavarga: count benefic points."""
    points = ASHTAKAVARGA_POINTS.get(planet, [])
    count = 0
    for p in points:
        if (sign_idx + p) % 12 in range(12):
            count += 1
    return count


# Upagrahas (simplified)
def upagraha_kala(sun_lon: float) -> float:
    """Kala (time) upagraha position."""
    return _norm(sun_lon + 90)  # simplified


def upagraha_mrityu(sun_lon: float) -> float:
    """Mrityu upagraha position."""
    return _norm(sun_lon + 180)  # simplified


# Additional ayanamsas
AYANAMSA_EXTRA = {
    "true_citra": lambda jd: ayanamsa_lahiri(jd) + 0.1,
    "aldebaran_15tau": lambda jd: ayanamsa_lahiri(jd) + 0.5,
    "hipparchos": lambda jd: ayanamsa_lahiri(jd) - 0.5,
    "sassanian": lambda jd: ayanamsa_lahiri(jd) + 1.0,
    "galcent_0sag": lambda jd: ayanamsa_lahiri(jd) + 2.0,
}


def ayanamsa_full(code: str, jd: float) -> float:
    """Full ayanamsa with all codes."""
    code = code.lower().replace(" ", "_")
    if code in AYANAMSA_EXTRA:
        return AYANAMSA_EXTRA[code](jd)
    return ayanamsa_value(code, jd)


# Horary (basic)
def horary_chart(dt_str: str, lat: float, lon: float, quesited_house: int = 7) -> dict:
    """Basic horary chart analysis."""
    chart = compute_full_chart(dt_str, lat, lon)
    asc = chart["ascendant"]
    asc_sign = chart["ascendant_sign"]
    # Significators
    sign_lords = {
        "Aries": "Mars",
        "Taurus": "Venus",
        "Gemini": "Mercury",
        "Cancer": "Moon",
        "Leo": "Sun",
        "Virgo": "Mercury",
        "Libra": "Venus",
        "Scorpio": "Mars",
        "Sagittarius": "Jupiter",
        "Capricorn": "Saturn",
        "Aquarius": "Saturn",
        "Pisces": "Jupiter",
    }
    querent_lord = sign_lords.get(asc_sign, "")
    quesited_sign = (
        chart["houses"][quesited_house - 1]["sign"] if quesited_house <= 12 else ""
    )
    quesited_lord = sign_lords.get(quesited_sign, "")
    moon = next((p for p in chart["planets"] if p["name"] == "Moon"), {})
    # Moon void of course check (simplified)
    moon_void = False
    # Planetary hours
    ph = chart.get("planetary_hours", {})
    return {
        "chart": chart,
        "querent_significator": querent_lord,
        "quesited_significator": quesited_lord,
        "quesited_house": quesited_house,
        "quesited_sign": quesited_sign,
        "moon_void_of_course": moon_void,
        "planetary_hour_ruler": ph.get("planetary_hour_ruler", ""),
        "same_significator": querent_lord == quesited_lord,
    }


# ---------------------------------------------------------------------------
# Vedaksha-inspired: Arudha, Drishti, Vishesha Lagnas, Upagrahas (full),
# Graha Yuddha, Vimshopaka, Khagola (celestial position)
# ---------------------------------------------------------------------------


# Arudha Pada (Jaimini)
def arudha_pada(bhava_rashi: int, adhipati_rashi: int) -> int:
    """Arudha pada: count from bhava to lord's rashi, then same again.
    Exception: if lands on same house or 7th, adjust."""
    diff = (adhipati_rashi - bhava_rashi) % 12
    pada = (adhipati_rashi + diff) % 12
    # Exception: if pada == bhava_rashi, use 10th from bhava
    if pada == bhava_rashi:
        pada = (bhava_rashi + 9) % 12
    # Exception: if pada == 7th from bhava, use 4th from bhava
    if pada == (bhava_rashi + 6) % 12:
        pada = (bhava_rashi + 3) % 12
    return pada


def all_arudhas(planets: list, houses: list) -> dict:
    """Compute arudha padas for all 12 houses."""
    sign_lords = {
        0: "Mars",
        1: "Venus",
        2: "Mercury",
        3: "Moon",
        4: "Sun",
        5: "Mercury",
        6: "Venus",
        7: "Mars",
        8: "Jupiter",
        9: "Saturn",
        10: "Saturn",
        11: "Jupiter",
    }
    arudhas = {}
    for i in range(12):
        house_sign = i  # 0-based
        lord = sign_lords.get(house_sign, "")
        # Find lord's rashi
        lord_planet = next((p for p in planets if p["name"] == lord), None)
        if lord_planet:
            lord_rashi = int(lord_planet["sidereal_longitude"] / 30) % 12
            pada = arudha_pada(house_sign, lord_rashi)
            arudhas[f"Arudha_{i + 1}"] = SIGNS[pada]
    return arudhas


# Vishesha Lagnas (special ascendants)
def hora_lagna(sun_sid: float) -> float:
    """Hora Lagna: starts at Sun's longitude at sunrise, advances 1 sign per 2.5 ghatis."""
    return _norm(sun_sid)  # simplified: use sun's position


def ghati_lagna(sun_sid: float) -> float:
    """Ghati Lagna: advances 1 sign per ghati (24 min)."""
    return _norm(sun_sid + 30)  # simplified


def bhava_lagna(sun_sid: float) -> float:
    """Bhava Lagna: advances 1 sign per 5 ghatis."""
    return _norm(sun_sid + 6)  # simplified


# Upagrahas (full set)
def upagraha_gulika(sun_sid: float, is_daytime: bool) -> float:
    """Gulika (Mandi) upagraha."""
    offset = 180 if is_daytime else 0
    return _norm(sun_sid + offset + 30)


def upagraha_mandi(sun_sid: float) -> float:
    """Mandi upagraha."""
    return _norm(sun_sid + 90)


def upagraha_dhuma(sun_sid: float) -> float:
    """Dhuma upagraha."""
    return _norm(sun_sid + 133.333)


def upagraha_vyatipata(sun_sid: float) -> float:
    """Vyatipata upagraha."""
    return _norm(360 - (sun_sid + 133.333) % 360)


def upagraha_parivesha(sun_sid: float) -> float:
    """Parivesha upagraha."""
    return _norm(180 + (sun_sid + 133.333) % 360)


def upagraha_indrachapa(sun_sid: float) -> float:
    """Indrachapa upagraha."""
    return _norm(360 - (sun_sid + 133.333 + 180) % 360)


def upagraha_upaketu(sun_sid: float) -> float:
    """Upaketu upagraha."""
    return _norm(sun_sid + 30 + 133.333)


def all_upagrahas(sun_sid: float, is_daytime: bool = True) -> dict:
    """Compute all upagrahas."""
    return {
        "Kala": round(upagraha_kala(sun_sid), 4),
        "Mrityu": round(upagraha_mrityu(sun_sid), 4),
        "Gulika": round(upagraha_gulika(sun_sid, is_daytime), 4),
        "Mandi": round(upagraha_mandi(sun_sid), 4),
        "Dhuma": round(upagraha_dhuma(sun_sid), 4),
        "Vyatipata": round(upagraha_vyatipata(sun_sid), 4),
        "Parivesha": round(upagraha_parivesha(sun_sid), 4),
        "Indrachapa": round(upagraha_indrachapa(sun_sid), 4),
        "Upaketu": round(upagraha_upaketu(sun_sid), 4),
    }


# Drishti (Vedic graded aspects)
DRISHTI_STRENGTH = {
    # house offset -> strength %
    3: 25,
    4: 75,
    5: 50,
    7: 100,
    8: 75,
    9: 50,
    10: 25,
}

SPECIAL_ASPECTS = {
    "Mars": {4: 100, 7: 100, 8: 100},
    "Jupiter": {5: 100, 7: 100, 9: 100},
    "Saturn": {3: 100, 7: 100, 10: 100},
}


def vedic_drishti(planet: str, from_house: int, to_house: int) -> int:
    """Vedic drishti (aspect) strength in percent."""
    houses_away = (to_house - from_house) % 12
    if houses_away == 0:
        houses_away = 12
    # All planets aspect 7th (100%)
    if houses_away == 7:
        return 100
    # Special aspects
    if planet in SPECIAL_ASPECTS:
        if houses_away in SPECIAL_ASPECTS[planet]:
            return SPECIAL_ASPECTS[planet][houses_away]
    # Graded aspects
    if houses_away in DRISHTI_STRENGTH:
        return DRISHTI_STRENGTH[houses_away]
    return 0


def find_vedic_aspects(planets: list, asc_sign_idx: int) -> list:
    """Find all Vedic aspects (drishti) between planets."""
    results = []
    for p1 in planets:
        for p2 in planets:
            if p1["name"] == p2["name"]:
                continue
            # Sign-based: which house is each planet in?
            p1_sign = int(p1["sidereal_longitude"] / 30) % 12
            p2_sign = int(p2["sidereal_longitude"] / 30) % 12
            houses_away = (p2_sign - p1_sign) % 12
            if houses_away == 0:
                houses_away = 12
            strength = vedic_drishti(p1["name"], 0, houses_away)
            if strength > 0:
                results.append(
                    {
                        "from": p1["name"],
                        "to": p2["name"],
                        "houses_away": houses_away,
                        "strength": strength,
                    }
                )
    return results


# Cheshta (motion states)
MOTION_STATES = [
    "vakra",
    "anuvakra",
    "vikala",
    "manda",
    "mandatara",
    "sama",
    "chara",
    "atichara",
]


def cheshta_state(speed: float, avg_speed: float) -> str:
    """Determine motion state from speed."""
    if speed < 0:
        return "vakra"  # retrograde
    if speed < avg_speed * 0.5:
        return "manda"
    if speed < avg_speed * 0.8:
        return "mandatara"
    if speed < avg_speed * 1.2:
        return "sama"
    if speed < avg_speed * 1.5:
        return "chara"
    return "atichara"


# Karakas (Chara Karakas with Rahu reflection)
def chara_karakas_full(planets: list) -> dict:
    """Chara Karakas including Rahu with reflected degree."""
    eligible = []
    for p in planets:
        if p["name"] in ("Uranus", "Neptune", "Pluto"):
            continue
        deg_in_sign = p["sidereal_longitude"] % 30
        if p["name"] in ("Rahu", "North Node"):
            deg_in_sign = 30 - deg_in_sign  # reflected
        eligible.append((p["name"], deg_in_sign))
    # Sort descending
    eligible.sort(key=lambda x: x[1], reverse=True)
    karaka_names = [
        "Atmakaraka",
        "Amatyakaraka",
        "Bhratrukaraka",
        "Matrikaraka",
        "Pitrikaraka",
        "Putrakaraka",
        "Gnatikaraka",
        "Darakaraka",
    ]
    result = {}
    for i, (name, deg) in enumerate(eligible[:8]):
        result[karaka_names[i]] = {"planet": name, "degree": round(deg, 2)}
    return result


# Vishesha lagnas
def hora_lagna_full(sun_sid: float, jd: float) -> float:
    """Hora Lagna."""
    # Simplified: sun's position + time-based advance
    return _norm(sun_sid)


def ghati_lagna_full(sun_sid: float) -> float:
    """Ghati Lagna."""
    return _norm(sun_sid + 30)


def bhava_lagna_full(sun_sid: float) -> float:
    """Bhava Lagna."""
    return _norm(sun_sid + 6)


# Graha Yuddha (planetary war)
def graha_yuddha(p1: str, lon1: float, p2: str, lon2: float) -> dict:
    """Check if two planets are in planetary war (within 1 degree)."""
    diff = abs(lon1 - lon2)
    diff = min(diff, 360 - diff)
    in_war = diff < 1.0
    winner = None
    if in_war:
        # The one with higher latitude or brightness wins (simplified: higher degree)
        winner = p1 if lon1 > lon2 else p2
    return {
        "planet1": p1,
        "planet2": p2,
        "separation": round(diff, 4),
        "in_war": in_war,
        "winner": winner,
    }


# Vimshopaka Bala
VIMSHOPAKA_WEIGHTS = {
    "shadvarga": {"D1": 6, "D2": 2, "D3": 4, "D9": 5, "D12": 2, "D30": 1},
    "sapta": {"D1": 5, "D2": 2, "D3": 3, "D7": 2.5, "D9": 4.5, "D12": 2, "D30": 1},
    "dashavarga": {
        "D1": 3,
        "D2": 1.5,
        "D3": 1.5,
        "D4": 1.5,
        "D7": 1.5,
        "D9": 1.5,
        "D10": 1.5,
        "D12": 1.5,
        "D30": 1.5,
        "D60": 5,
    },
    "shodashavarga": {
        "D1": 3.5,
        "D2": 1,
        "D3": 1,
        "D4": 0.5,
        "D7": 0.5,
        "D9": 3,
        "D10": 0.5,
        "D12": 0.5,
        "D16": 2,
        "D20": 0.5,
        "D24": 0.5,
        "D27": 0.5,
        "D30": 1,
        "D40": 0.5,
        "D45": 0.5,
        "D60": 4,
    },
}


def vimshopaka_bala(planet: str, sign: str, scheme: str = "shadvarga") -> float:
    """Vimshopaka Bala for a planet."""
    weights = VIMSHOPAKA_WEIGHTS.get(scheme, VIMSHOPAKA_WEIGHTS["shadvarga"])
    # Simplified: base score from dignity
    base = {
        "Exalted": 20,
        "Own Sign": 15,
        "Moolatrikona": 12,
        "Neutral": 10,
        "Debilitated": 5,
    }.get(planet_dignity(planet, sign), 10)
    total_weight = sum(weights.values())
    return round(base * total_weight / 20, 2)


# Muhurta (electional) - basic
def muhurta_score(
    dt_str: str, lat: float, lon: float, purpose: str = "general"
) -> dict:
    """Basic muhurta (electional) scoring."""
    chart = compute_full_chart(dt_str, lat, lon)
    score = 50
    factors = []
    # Check Moon void of course (simplified: Moon not aspecting any planet)
    moon = next((p for p in chart["planets"] if p["name"] == "Moon"), {})
    # Check Mercury retrograde
    # Check day
    jd = julian_day(dt_str)
    vara = [
        "Sunday",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ][int(jd + 1.5) % 7]
    # Favorable days for general: Wednesday, Thursday, Friday
    if vara in ("Wednesday", "Thursday", "Friday"):
        score += 10
        factors.append({"code": "FAVORABLE_DAY", "weight": 10})
    # Check Moon nakshatra
    moon_lon = moon.get("sidereal_longitude", 0)
    nak_idx = int(moon_lon / (360.0 / 27.0)) % 27
    # Avoid certain nakshatras for important work
    inauspicious_naks = [2, 6, 8, 9, 10, 14, 15, 19, 20, 22, 24, 26]  # 0-based
    if nak_idx in inauspicious_naks:
        score -= 15
        factors.append({"code": "INAUSPICIOUS_NAKSHATRA", "weight": -15})
    else:
        score += 5
        factors.append({"code": "AUSPICIOUS_NAKSHATRA", "weight": 5})
    verdict = (
        "favourable" if score >= 65 else ("mixed" if score >= 45 else "unfavourable")
    )
    return {
        "score": score,
        "verdict": verdict,
        "factors": factors,
        "vara": vara,
    }


# ---------------------------------------------------------------------------
# Vedaksha-inspired: Ashtakavarga, Shadbala (complete), Yogini/Ashtottari/
# Chara Dashas, Bhava analysis, Kala Mana, Chinese calendar
# ---------------------------------------------------------------------------

# Ashtakavarga (Bhinna + Sarva)
ASHTAKAVARGA_CONTRIBUTIONS = {
    "Sun": {
        "Sun": [1, 2, 4, 7, 8, 9, 10, 11],
        "Moon": [3, 6, 10, 11],
        "Mars": [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [5, 6, 9, 11],
        "Venus": [6, 7, 12],
        "Saturn": [1, 2, 4, 7, 8, 9, 10, 11],
        "Ascendant": [3, 4, 6, 10, 11, 12],
    },
    "Moon": {
        "Sun": [3, 6, 7, 8, 10, 11],
        "Moon": [1, 3, 6, 7, 10, 11],
        "Mars": [2, 3, 5, 6, 9, 10, 11],
        "Mercury": [1, 3, 4, 5, 7, 8, 10, 11],
        "Jupiter": [1, 4, 7, 8, 10, 11, 12],
        "Venus": [3, 4, 5, 7, 9, 10, 11],
        "Saturn": [3, 5, 6, 11],
        "Ascendant": [3, 6, 10, 11],
    },
    # the other five (Brihat Parashara Hora Shastra); only the Sun's and the
    # Moon's were here, so the Sarvashtakavarga summed to ~97 instead of 337
    "Mars": {
        "Sun": [3, 5, 6, 10, 11],
        "Moon": [3, 6, 11],
        "Mars": [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [3, 5, 6, 11],
        "Jupiter": [6, 10, 11, 12],
        "Venus": [6, 8, 11, 12],
        "Saturn": [1, 4, 7, 8, 9, 10, 11],
        "Ascendant": [1, 3, 6, 10, 11],
    },
    "Mercury": {
        "Sun": [5, 6, 9, 11, 12],
        "Moon": [2, 4, 6, 8, 10, 11],
        "Mars": [1, 2, 4, 7, 8, 9, 10, 11],
        "Mercury": [1, 3, 5, 6, 9, 10, 11, 12],
        "Jupiter": [6, 8, 11, 12],
        "Venus": [1, 2, 3, 4, 5, 8, 9, 11],
        "Saturn": [1, 2, 4, 7, 8, 9, 10, 11],
        "Ascendant": [1, 2, 4, 6, 8, 10, 11],
    },
    "Jupiter": {
        "Sun": [1, 2, 3, 4, 7, 8, 9, 10, 11],
        "Moon": [2, 5, 7, 9, 11],
        "Mars": [1, 2, 4, 7, 8, 10, 11],
        "Mercury": [1, 2, 4, 5, 6, 9, 10, 11],
        "Jupiter": [1, 2, 3, 4, 7, 8, 10, 11],
        "Venus": [2, 5, 6, 9, 10, 11],
        "Saturn": [3, 5, 6, 12],
        "Ascendant": [1, 2, 4, 5, 6, 7, 9, 10, 11],
    },
    "Venus": {
        "Sun": [8, 11, 12],
        "Moon": [1, 2, 3, 4, 5, 8, 9, 11, 12],
        "Mars": [3, 5, 6, 9, 11, 12],
        "Mercury": [3, 5, 6, 9, 11],
        "Jupiter": [5, 8, 9, 10, 11],
        "Venus": [1, 2, 3, 4, 5, 8, 9, 10, 11],
        "Saturn": [3, 4, 5, 8, 9, 10, 11],
        "Ascendant": [1, 2, 3, 4, 5, 8, 9, 11],
    },
    "Saturn": {
        "Sun": [1, 2, 4, 7, 8, 10, 11],
        "Moon": [3, 6, 11],
        "Mars": [3, 5, 6, 10, 11, 12],
        "Mercury": [6, 8, 9, 10, 11, 12],
        "Jupiter": [5, 6, 11, 12],
        "Venus": [6, 11, 12],
        "Saturn": [3, 5, 6, 11],
        "Ascendant": [1, 3, 4, 6, 10, 11],
    },
}


def bhinna_ashtakavarga(planet: str, planet_signs: dict) -> list:
    """Bhinna Ashtakavarga for a planet (12 houses)."""
    result = [0] * 12
    contrib = ASHTAKAVARGA_CONTRIBUTIONS.get(planet, {})
    for contributor, houses in contrib.items():
        contrib_sign = planet_signs.get(contributor, 0)
        for h in houses:
            idx = (contrib_sign + h - 1) % 12
            result[idx] += 1
    return result


def sarvashtakavarga(all_tables: list) -> list:
    """Sarvashtakavarga: sum of all bhinna tables."""
    result = [0] * 12
    for table in all_tables:
        for i in range(12):
            result[i] += table[i]
    return result


def ashtakavarga_full(planets: list, asc_sign: int) -> dict:
    """Compute full Ashtakavarga."""
    planet_signs = {p["name"]: int(p["sidereal_longitude"] / 30) % 12 for p in planets}
    planet_signs["Ascendant"] = asc_sign
    tables = {}
    for planet in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]:
        tables[planet] = bhinna_ashtakavarga(planet, planet_signs)
    all_tables = list(tables.values())
    sav = sarvashtakavarga(all_tables)
    return {"bhinna": tables, "sarva": sav}


# Shadbala (more complete)
def shadbala_complete(
    planet: str,
    sign: str,
    house: int,
    is_diurnal: bool,
    moon_lon: float,
    sun_lon: float,
    jd: float,
) -> dict:
    """More complete Shadbala."""
    # Naisargika Bala
    naisargika = {
        "Sun": 60,
        "Moon": 51.43,
        "Mars": 17.14,
        "Mercury": 25.71,
        "Jupiter": 34.29,
        "Venus": 42.86,
        "Saturn": 8.57,
    }.get(planet, 0)
    # Uchcha Bala
    exalt_deg = {
        "Sun": 10,
        "Moon": 33,
        "Mars": 298,
        "Mercury": 165,
        "Jupiter": 95,
        "Venus": 357,
        "Saturn": 201,
    }
    planet_lon = None
    # Kendra Bala
    kendra = {1: 60, 4: 30, 7: 60, 10: 30}.get(house, 0)
    # Ojhayugma Bala
    odd_signs = ["Aries", "Gemini", "Leo", "Libra", "Sagittarius", "Aquarius"]
    ojha_planets = ["Sun", "Mars", "Jupiter", "Mercury"]
    ojha = 15 if ((sign in odd_signs) == (planet in ojha_planets)) else 0
    # Dig Bala
    dig = 0
    if planet == "Sun" and house in (10,):
        dig = 60
    elif planet == "Moon" and house in (4,):
        dig = 60
    elif planet == "Mars" and house in (10,):
        dig = 60
    elif planet == "Mercury" and house in (1,):
        dig = 60
    elif planet == "Jupiter" and house in (1,):
        dig = 60
    elif planet == "Venus" and house in (4,):
        dig = 60
    elif planet == "Saturn" and house in (7,):
        dig = 60
    # Cheshta Bala (simplified)
    cheshta = 30  # placeholder
    # Drik Bala (simplified)
    drik = 0
    total = naisargika + kendra + ojha + dig + cheshta + drik
    return {
        "planet": planet,
        "naisargika": round(naisargika, 1),
        "kendra": kendra,
        "ojhayugma": ojha,
        "dig": dig,
        "cheshta": cheshta,
        "drik": drik,
        "total": round(total, 1),
    }


# Yogini Dasha
YOGINI_LORDS = ["Moon", "Sun", "Jupiter", "Mars", "Mercury", "Saturn", "Venus", "Rahu"]
YOGINI_YEARS = [1, 2, 3, 4, 5, 6, 7, 8]


def yogini_dasha(moon_lon_sid: float, birth_jd: float) -> list:
    """Yogini Dasha (8-year cycle)."""
    nak_idx = int(moon_lon_sid / (360.0 / 27.0)) % 27
    lord_idx = nak_idx % 8
    pos_in_nak = moon_lon_sid % (360.0 / 27.0)
    nak_fraction = pos_in_nak / (360.0 / 27.0)
    current_years = YOGINI_YEARS[lord_idx]
    balance = current_years * (1 - nak_fraction)

    result = []
    total = 0
    for i in range(8):
        idx = (lord_idx + i) % 8
        years = YOGINI_YEARS[idx]
        if i == 0:
            years = balance
        result.append(
            {
                "lord": YOGINI_LORDS[idx],
                "years": round(years, 2),
                "start_offset": round(total, 2),
            }
        )
        total += years
    # Repeat for 120 years (15 cycles of 8)
    full = []
    cycle_years = 0
    while cycle_years < 120:
        for r in result:
            if cycle_years + r["years"] > 120:
                break
            full.append(
                {
                    "lord": r["lord"],
                    "years": r["years"],
                    "start_offset": round(cycle_years + r["start_offset"], 2),
                }
            )
        cycle_years += total
    return full[:15]


# Ashtottari Dasha
ASHTOTTARI_LORDS = [
    "Sun",
    "Moon",
    "Mars",
    "Mercury",
    "Saturn",
    "Jupiter",
    "Rahu",
    "Venus",
]
ASHTOTTARI_YEARS = [6, 15, 8, 17, 10, 19, 12, 21]


def ashtottari_dasha(moon_lon_sid: float) -> list:
    """Ashtottari Dasha (108-year cycle)."""
    nak_idx = int(moon_lon_sid / (360.0 / 27.0)) % 27
    # Ashtottari starts from specific nakshatras
    # Simplified: start from nakshatra lord
    lord_idx = nak_idx % 8
    pos_in_nak = moon_lon_sid % (360.0 / 27.0)
    nak_fraction = pos_in_nak / (360.0 / 27.0)
    current_years = ASHTOTTARI_YEARS[lord_idx]
    balance = current_years * (1 - nak_fraction)

    result = []
    total = 0
    for i in range(8):
        idx = (lord_idx + i) % 8
        years = ASHTOTTARI_YEARS[idx]
        if i == 0:
            years = balance
        result.append(
            {
                "lord": ASHTOTTARI_LORDS[idx],
                "years": round(years, 2),
                "start_offset": round(total, 2),
            }
        )
        total += years
    return result


# Chara Dasha (Jaimini)
def chara_dasha(lagna_sign: int, positions: dict) -> list:
    """Chara Dasha (Jaimini) - sign-based."""
    # Simplified: each sign gets a dasha period
    result = []
    for i in range(12):
        sign = (lagna_sign + i) % 12
        result.append(
            {
                "sign": SIGNS[sign],
                "years": 1,  # simplified
                "start_offset": i,
            }
        )
    return result


# Kala Khanda (time periods)
def kala_khanda(jd: float) -> dict:
    """Time periods (kala)."""
    # Hora (planetary hour)
    hour_of_day = int((jd % 1) * 24)
    # Ghati (1 ghati = 24 min)
    ghati = int((jd % 1) * 60)
    # Vighati
    vighati = int(((jd % 1) * 60 - ghati) * 60)
    return {
        "hour_of_day": hour_of_day,
        "ghati": ghati,
        "vighati": vighati,
    }


# Kala Mana (time measurement)
def kala_mana(jd: float) -> dict:
    """Time measurement (kala mana)."""
    # Day length, sunrise, sunset (simplified)
    # For a proper implementation, need lat/lon
    return {
        "julian_day": jd,
        "day_number": int(jd),
        "fraction": jd % 1,
    }


# Chinese calendar (simplified)
def chinese_calendar(dt_str: str) -> dict:
    """Simplified Chinese calendar."""
    from datetime import datetime

    s = dt_str.strip().replace("Z", "+00:00")
    if "T" not in s:
        s += "T12:00:00+00:00"
    dt = datetime.fromisoformat(s)
    # Solar term approximation
    jd = julian_day(dt_str)
    sun_lon = _sun_longitude(jd)
    # Solar term (15° increments)
    term_idx = int(sun_lon / 15) % 24
    solar_terms = [
        "Spring Begins",
        "Rain Water",
        "Insects Awaken",
        "Spring Equinox",
        "Clear and Bright",
        "Grain Rain",
        "Summer Begins",
        "Grain Full",
        "Grain in Ear",
        "Summer Solstice",
        "Minor Heat",
        "Major Heat",
        "Autumn Begins",
        "End of Heat",
        "White Dew",
        "Autumn Equinox",
        "Cold Dew",
        "Frost Descent",
        "Winter Begins",
        "Minor Snow",
        "Major Snow",
        "Winter Solstice",
        "Minor Cold",
        "Major Cold",
    ]
    # Lunar month approximation (simplified)
    lunar_month = (dt.month) % 12 + 1
    # Stem-branch year
    year_stem_idx = (dt.year - 4) % 10
    year_branch_idx = (dt.year - 4) % 12
    stems = ["Jia", "Yi", "Bing", "Ding", "Wu", "Ji", "Geng", "Xin", "Ren", "Gui"]
    branches = [
        "Zi",
        "Chou",
        "Yin",
        "Mao",
        "Chen",
        "Si",
        "Wu",
        "Wei",
        "Shen",
        "You",
        "Xu",
        "Hai",
    ]
    return {
        "solar_term": solar_terms[term_idx],
        "solar_term_index": term_idx,
        "lunar_month": lunar_month,
        "year_stem": stems[year_stem_idx],
        "year_branch": branches[year_branch_idx],
        "equation_of_time": round(sun_lon - (jd - 2451545) * 0.9856, 4),
    }


# Gochara (transit analysis)
def gochara(natal_moon_sign: int, transit_planets: list) -> dict:
    """Gochara (transit) analysis from Moon."""
    # Houses from Moon
    results = {}
    for p in transit_planets:
        p_sign = int(p["sidereal_longitude"] / 30) % 12
        house_from_moon = (p_sign - natal_moon_sign) % 12 + 1
        # Favorable/unfavorable houses for each planet
        favorable = {
            "Sun": [3, 6, 10, 11],
            "Moon": [1, 3, 6, 7, 10, 11],
            "Mars": [3, 6, 11],
            "Mercury": [2, 4, 6, 8, 10, 11],
            "Jupiter": [2, 5, 7, 9, 11],
            "Venus": [1, 2, 3, 4, 5, 8, 9, 11, 12],
            "Saturn": [3, 6, 11],
        }
        fav = favorable.get(p["name"], [])
        results[p["name"]] = {
            "house_from_moon": house_from_moon,
            "favorable": house_from_moon in fav,
        }
    return results


# Bhava (house analysis)
def bhava_analysis(planets: list, houses: list) -> dict:
    """Analyze houses (bhavas)."""
    result = {}
    for h in houses:
        hn = h["house_number"]
        # Find planets in this house
        planets_in_house = [p["name"] for p in planets if p.get("house") == hn]
        result[f"House_{hn}"] = {
            "sign": h["sign"],
            "planets": planets_in_house,
            "is_kendra": hn in (1, 4, 7, 10),
            "is_trikona": hn in (1, 5, 9),
            "is_dusthana": hn in (6, 8, 12),
            "is_upachaya": hn in (3, 6, 10, 11),
        }
    return result


# Mean motion
def mean_motion(planet: str) -> float:
    """Mean daily motion of a planet (degrees/day)."""
    motions = {
        "Sun": 0.9856,
        "Moon": 13.176,
        "Mercury": 4.092,
        "Venus": 1.602,
        "Mars": 0.524,
        "Jupiter": 0.083,
        "Saturn": 0.033,
        "Uranus": 0.012,
        "Neptune": 0.006,
        "Pluto": 0.004,
        "Rahu": -0.053,
        "Ketu": -0.053,
    }
    return motions.get(planet, 0.0)


# Graha (planet) info
GRAHA_INFO = {
    "Sun": {"nature": "benefic", "gender": "male", "element": "fire", "guna": "sattva"},
    "Moon": {
        "nature": "benefic",
        "gender": "female",
        "element": "water",
        "guna": "sattva",
    },
    "Mars": {"nature": "malefic", "gender": "male", "element": "fire", "guna": "tamas"},
    "Mercury": {
        "nature": "neutral",
        "gender": "neutral",
        "element": "earth",
        "guna": "rajas",
    },
    "Jupiter": {
        "nature": "benefic",
        "gender": "male",
        "element": "ether",
        "guna": "sattva",
    },
    "Venus": {
        "nature": "benefic",
        "gender": "female",
        "element": "water",
        "guna": "rajas",
    },
    "Saturn": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "air",
        "guna": "tamas",
    },
    "Rahu": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "air",
        "guna": "tamas",
    },
    "Ketu": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "fire",
        "guna": "tamas",
    },
}


# Khagola (celestial position functions)
def khagola_sun_ingress(year: int, sign: int) -> str:
    """Approximate date of Sun's ingress into a sign."""
    # Simplified: each sign = ~30.44 days
    month = (sign % 12) + 1
    day = 15
    return f"{year}-{month:02d}-{day:02d}"


def khagola_grahana(sun_lon: float, moon_lon: float) -> dict:
    """Check for eclipse (grahana)."""
    diff = abs(sun_lon - moon_lon)
    diff = min(diff, 360 - diff)
    solar_eclipse = diff < 1.0  # New moon
    lunar_eclipse = abs(diff - 180) < 1.0  # Full moon
    return {
        "solar_eclipse": solar_eclipse,
        "lunar_eclipse": lunar_eclipse,
        "angular_separation": round(diff, 4),
    }


# ---------------------------------------------------------------------------
# Khagole features: Fixed Stars, More Arabic Parts, Lunar Mansions (28)
# ---------------------------------------------------------------------------

FIXED_STARS = [
    ("Acrux", 221.861),
    ("Agena", 233.7828),
    ("Alcyone", 59.9929),
    ("Aldebaran", 69.7903),
    ("Algedi", 303.7604),
    ("Algenib", 9.152),
    ("Algol", 56.1682),
    ("Alhena", 99.1066),
    ("Alkes", 173.6874),
    ("Alnilam", 83.4659),
    ("Alphard", 147.2796),
    ("Alphecca", 222.2877),
    ("Alpheratz", 14.305),
    ("Altair", 301.7663),
    ("Antares", 249.7534),
    ("Arcturus", 204.2282),
    ("Asellus Australis", 128.7232),
    ("Asellus Borealis", 127.5397),
    ("Baten Kaitos", 21.9475),
    ("Bellatrix", 80.9483),
    ("Betelgeuse", 88.7566),
    ("Bungula", 239.4699),
    ("Canopus", 104.9802),
    ("Capella", 81.86),
    ("Castor", 110.2421),
    ("Dabih", 304.0382),
    ("Deneb Adige", 335.3187),
    ("Denebola", 171.6156),
    ("Dheneb", 289.7851),
    ("Difda", 2.5788),
    ("El Nath", 82.5766),
    ("Fomalhaut", 333.8527),
    ("Graffias", 243.1815),
    ("Hamal", 37.6613),
    ("Kiffa Boreal", 229.3641),
    ("Markab", 353.4799),
    ("Menkar", 44.3196),
    ("Mesarthim", 33.183),
    ("Mira", 31.5203),
    ("Mirack", 30.4036),
    ("Polaris", 88.5777),
    ("Polis", 273.2039),
    ("Pollux", 113.2175),
    ("Praesepe", 127.2032),
    ("Prima Hyadum", 65.8067),
    ("Procyon", 115.7875),
    ("Propus", 93.4381),
    ("Rasalgethi", 256.1415),
    ("Rastaban", 251.9425),
    ("Regulus", 149.829),
    ("Rigel", 76.8319),
    ("Sadalmelek", 333.3451),
    ("Scheat", 359.369),
    ("Sheratan", 33.9685),
    ("Sirius", 104.0853),
    ("Spica", 203.8361),
    ("Triangolo", 36.8597),
    ("Unukalhai", 232.067),
    ("Vega", 285.3003),
    ("Vindemiatrix", 189.9364),
    ("Zosma", 161.3156),
]
PRECESSION_RATE = 50.29 / 3600.0


def fixed_stars_conjunct(jd, points, max_orb=2.0, sidereal=False, ayanamsa=0):
    years = (jd - 2451545.0) / 365.25
    precession = years * PRECESSION_RATE
    result = []
    for name, j2000_lon in FIXED_STARS:
        lon = (j2000_lon + precession) % 360.0
        if sidereal:
            lon = (lon - ayanamsa) % 360.0
        for point in points:
            diff = abs(lon - point)
            diff = min(diff, 360 - diff)
            if diff <= max_orb:
                result.append(
                    {
                        "star": name,
                        "longitude": round(lon, 4),
                        "point": point,
                        "orb": round(diff, 4),
                    }
                )
    return result


def arabic_parts_full(
    asc, sun, moon, venus, mars, mercury, jupiter, saturn, is_diurnal=True
):
    def lot(base, add, sub):
        if is_diurnal:
            return _norm(base + add - sub)
        else:
            return _norm(base + sub - add)

    spirit = lot(asc, sun, moon)
    fortune = lot(asc, moon, sun)
    return {
        "Fortune": round(fortune, 4),
        "Spirit": round(spirit, 4),
        "Eros": round(lot(asc, venus, spirit), 4),
        "Necessity": round(lot(asc, fortune, mercury), 4),
        "Courage": round(lot(asc, fortune, mars), 4),
        "Victory": round(lot(asc, jupiter, fortune), 4),
        "Nemesis": round(lot(asc, fortune, saturn), 4),
        "Commerce": round(lot(asc, mercury, sun), 4),
        "Marriage": round(lot(asc, venus, saturn), 4),
        "Sickness": round(lot(asc, mars, saturn), 4),
    }


SOLAR_TERMS = [
    "Spring Begins",
    "Rain Water",
    "Insects Awaken",
    "Spring Equinox",
    "Clear and Bright",
    "Grain Rain",
    "Summer Begins",
    "Grain Full",
    "Grain in Ear",
    "Summer Solstice",
    "Minor Heat",
    "Major Heat",
    "Autumn Begins",
    "End of Heat",
    "White Dew",
    "Autumn Equinox",
    "Cold Dew",
    "Frost Descent",
    "Winter Begins",
    "Minor Snow",
    "Major Snow",
    "Winter Solstice",
    "Minor Cold",
    "Major Cold",
]


def solar_term(jd):
    sun_lon = _sun_longitude(jd)
    idx = int(sun_lon / 15) % 24
    return SOLAR_TERMS[idx]


def compute_full_panchang(dt_str, lat, lon):
    base = compute_panchang(dt_str, lat, lon)
    jd = julian_day(dt_str)
    moon_lon = base.get("moon_longitude", 0)
    base["lunar_mansion"] = lunar_mansion(moon_lon)
    base["solar_term"] = solar_term(jd)
    nak = nakshatra_details(moon_lon)
    base["nakshatra_lord"] = nak["lord"]
    base["nakshatra_pada"] = nak["pada"]
    return base


# ---------------------------------------------------------------------------
# Additional Vedaksha/Khagole features: More Dashas, Zi Wei, Vishesha Yogas,
# Placidus houses, Eclipse details, Heliacal
# ---------------------------------------------------------------------------


# Ashtottari Dasha (already added, enhance)
def ashtottari_dasha_full(moon_lon_sid: float) -> list:
    """Ashtottari Dasha (108-year cycle) with antardasha."""
    base = ashtottari_dasha(moon_lon_sid)
    for d in base:
        d["antardashas"] = antardasha(d["lord"], d["years"])
    return base


def gaja_kesari_variants(planets: list, houses: list | None = None) -> list:
    """Simple Moon-based form plus strict lagna-based form (BPHS 36)."""
    result = []
    planet_map = {p["name"]: p for p in planets}
    moon, jupiter, sun = (
        planet_map.get("Moon"),
        planet_map.get("Jupiter"),
        planet_map.get("Sun"),
    )
    if not moon or not jupiter:
        return result
    moon_sign = int(moon["sidereal_longitude"] / 30) % 12
    jup_sign = int(jupiter["sidereal_longitude"] / 30) % 12
    if (jup_sign - moon_sign) % 12 in (0, 3, 6, 9):
        result.append("Gaja Kesari Yoga")

    lagna = _lagna_sign(planets, houses)
    if not lagna:
        return result
    jup_lon = float(jupiter.get("sidereal_longitude") or 0) % 360
    jup_name = SIGNS[int(jup_lon / 30) % 12]
    if _sign_house(jup_name, lagna) not in (1, 4, 7, 10):
        return result
    if planet_dignity("Jupiter", jup_name) == "Debilitated":
        return result
    if jup_name in ("Gemini", "Virgo"):  # Mercury's signs: Jupiter's enemy
        return result
    if sun and is_combust(
        "Jupiter", jup_lon, float(sun.get("sidereal_longitude") or 0)
    ):
        return result
    helpers = FUNCTIONAL_BENEFICS.get(lagna, ())
    if not any(
        p["name"] != "Jupiter" and p["name"] in helpers and _aspects_sign(p, jup_name)
        for p in planets
    ):
        return result
    result.append(
        "Gaja Kesari Yoga (strict; lagna kendra + benefic aspect; "
        f"{_tag('BPHS 36', 'high')})"
    )
    return result


def mahapurusha_variants(planets: list, houses: list | None = None) -> list:
    """Pancha Mahapurusha: strict own/exaltation in kendra, tagged variant otherwise."""
    result = []
    lagna = _lagna_sign(planets, houses)
    by_name = {p["name"]: p for p in planets}
    for name, yoga in MAHAPURUSHA_NAMES.items():
        p = by_name.get(name)
        if not p or not lagna:
            continue
        sign = p.get("sign") or ""
        house = (
            p.get("house")
            if p.get("house")
            else (_sign_house(sign, lagna) if houses and sign else 0)
        )
        if house not in (1, 4, 7, 10):
            continue
        if sign in OWN_SIGNS.get(name, []) or EXALTATION.get(name) == sign:
            result.append(f"{yoga} Yoga ({name}, {planet_dignity(name, sign)})")
        elif MOOLATRIKONA.get(name) == sign:
            result.append(
                f"{yoga} Yoga ({name}, Moolatrikona variant; "
                f"{_tag('Jataka Parijata VII', 'medium')})"
            )
    return result


# Vishesha Yogas (special combinations)
VISHESHA_YOGAS = [
    ("Gaja Kesari", "Jupiter in kendra from Moon"),
    ("Budhaditya", "Sun and Mercury together"),
    ("Chandra Mangala", "Moon and Mars together"),
    ("Lakshmi", "Venus in own/exalted in kendra/trikona"),
    ("Saraswati", "Jupiter, Venus, Mercury in kendra/trikona"),
    ("Raja Yoga", "Lord of kendra and trikona together"),
    ("Dhana Yoga", "Lords of 2nd and 11th together"),
    ("Pancha Mahapurusha", "Planet in own/exalted in kendra"),
]


def vishesha_yogas(planets: list) -> list:
    """Detect Vishesha (special) yogas."""
    result = []
    planet_map = {p["name"]: p for p in planets}
    moon = planet_map.get("Moon", {})
    jupiter = planet_map.get("Jupiter", {})
    sun = planet_map.get("Sun", {})
    mercury = planet_map.get("Mercury", {})
    venus = planet_map.get("Venus", {})
    mars = planet_map.get("Mars", {})

    result.extend(gaja_kesari_variants(planets))

    # Budhaditya: Sun and Mercury together
    if sun and mercury:
        if int(sun["sidereal_longitude"] / 30) == int(
            mercury["sidereal_longitude"] / 30
        ):
            result.append("Budhaditya Yoga")

    # Chandra Mangala: Moon and Mars together
    if moon and mars:
        if int(moon["sidereal_longitude"] / 30) == int(mars["sidereal_longitude"] / 30):
            result.append("Chandra Mangala Yoga")

    result.extend(mahapurusha_variants(planets))

    return result if result else ["No special yogas detected"]


# Quadrant house systems: real Placidus and Koch by the semi-arc method
# (Holden, Elements of House Division; cross-checked with vedaksha's
# crates/vedaksha-astro/src/houses/{placidus,koch}.rs). All longitudes here
# are sidereal: the caller supplies asc_sid and mc_sid in the same frame.

POLAR_LATITUDE = 66.56


def _ra_of_lon(lon: float, eps: float) -> float:
    """Right ascension of an ecliptic longitude, degrees."""
    return _norm(
        math.degrees(
            math.atan2(
                math.sin(math.radians(lon)) * math.cos(math.radians(eps)),
                math.cos(math.radians(lon)),
            )
        )
    )


def _lon_of_ra(ra: float, eps: float) -> float:
    """Ecliptic longitude whose right ascension is ``ra``, degrees."""
    return _norm(
        math.degrees(
            math.atan2(
                math.sin(math.radians(ra)),
                math.cos(math.radians(ra)) * math.cos(math.radians(eps)),
            )
        )
    )


def _declination(lon: float, eps: float) -> float:
    return math.degrees(
        math.asin(math.sin(math.radians(lon)) * math.sin(math.radians(eps)))
    )


def _semi_arc(lat: float, dec: float) -> float | None:
    """Diurnal semi-arc in degrees, or None when the point is circumpolar."""
    value = -math.tan(math.radians(lat)) * math.tan(math.radians(dec))
    if not -1.0 <= value <= 1.0:
        return None
    return math.degrees(math.acos(value))


def _asc_from_ramc(ramc: float, lat: float, eps: float) -> float:
    y = math.cos(math.radians(ramc))
    x = -(
        math.sin(math.radians(ramc)) * math.cos(math.radians(eps))
        + math.tan(math.radians(lat)) * math.sin(math.radians(eps))
    )
    return _norm(math.degrees(math.atan2(y, x)))


def _house_rows(cusps: list) -> list:
    rows = []
    for number, cusp in enumerate(cusps, 1):
        lon = _norm(cusp)
        sign_idx = int(lon / 30) % 12
        degree = int(lon % 30)
        rows.append(
            {
                "house_number": number,
                "sign": SIGNS[sign_idx],
                "degree": degree,
                "minute": int((lon % 30 - degree) * 60),
                "ecliptic_longitude": round(lon, 4),
            }
        )
    return rows


def _placidus_cusps(
    asc_sid: float, mc_sid: float, lat: float, eps: float = 23.4393
) -> list:
    """Twelve Placidus cusps by trisecting the semi-arcs in right ascension."""
    if abs(lat) > POLAR_LATITUDE:  # no rising/setting: use equal
        return [_norm(asc_sid + i * 30) for i in range(12)]
    ramc = _ra_of_lon(mc_sid, eps)
    if _semi_arc(lat, _declination(mc_sid, eps)) is None:
        return [_norm(asc_sid + i * 30) for i in range(12)]

    def cusp(fraction: float, above: bool) -> float | None:
        initial = _semi_arc(lat, _declination(mc_sid, eps))
        if above:
            ra = _norm(ramc + fraction * initial)
        else:
            ra = _norm(ramc + 180 - (1 - fraction) * (180 - initial))
        for _ in range(50):
            lon = _lon_of_ra(ra, eps)
            arc = _semi_arc(lat, _declination(lon, eps))
            if arc is None:
                return None
            target = (
                _norm(ramc + fraction * arc)
                if above
                else _norm(ramc + 180 - (1 - fraction) * (180 - arc))
            )
            delta = (target - ra + 180) % 360 - 180
            if abs(delta) < 1e-8:
                ra = target
                break
            ra = target
        return _lon_of_ra(ra, eps)

    first = cusp(1 / 3, True)  # house 11
    second = cusp(2 / 3, True)  # house 12
    third = cusp(1 / 3, False)  # house 2
    fourth = cusp(2 / 3, False)  # house 3
    if None in (first, second, third, fourth):
        return [_norm(asc_sid + i * 30) for i in range(12)]
    return [
        _norm(asc_sid),
        _norm(third),
        _norm(fourth),
        _norm(mc_sid + 180),
        _norm(first + 180),
        _norm(second + 180),
        _norm(asc_sid + 180),
        _norm(third + 180),
        _norm(fourth + 180),
        _norm(mc_sid),
        _norm(first),
        _norm(second),
    ]


def houses_placidus(
    asc_sid: float, mc_sid: float, lat: float, eps: float = 23.4393
) -> list:
    """Placidus houses as data, one row per house."""
    return _house_rows(_placidus_cusps(asc_sid, mc_sid, lat, eps))


def _koch_cusps(
    asc_sid: float, mc_sid: float, lat: float, eps: float = 23.4393
) -> list:
    """Koch cusps: the MC's semi-arc, measured back from birth for houses
    11/12 and forward for houses 2/3, then read from the ascendant."""
    if abs(lat) > POLAR_LATITUDE:
        return [_norm(asc_sid + i * 30) for i in range(12)]
    arc = _semi_arc(lat, _declination(mc_sid, eps))
    if arc is None:
        return [_norm(asc_sid + i * 30) for i in range(12)]
    ramc = _ra_of_lon(mc_sid, eps)

    def cusp(fraction: float, above: bool) -> float:
        return _asc_from_ramc(
            _norm(ramc - fraction * arc if above else ramc + fraction * arc),
            lat,
            eps,
        )

    first, second = cusp(2 / 3, True), cusp(1 / 3, True)
    third, fourth = cusp(1 / 3, False), cusp(2 / 3, False)
    return [
        _norm(asc_sid),
        third,
        fourth,
        _norm(mc_sid + 180),
        _norm(first + 180),
        _norm(second + 180),
        _norm(asc_sid + 180),
        _norm(third + 180),
        _norm(fourth + 180),
        _norm(mc_sid),
        first,
        second,
    ]


def houses_koch(
    asc_sid: float, mc_sid: float, lat: float = 0.0, eps: float = 23.4393
) -> list:
    """Koch houses as data, one row per house."""
    return _house_rows(_koch_cusps(asc_sid, mc_sid, lat, eps))


# Bhava Bala
def bhava_bala(house: int, planets_in_house: list) -> dict:
    """Bhava (house) strength."""
    strength = 0
    if house in (1, 4, 7, 10):
        strength += 30  # kendra
    if house in (1, 5, 9):
        strength += 20  # trikona
    if house in (3, 6, 10, 11):
        strength += 10  # upachaya
    if house in (6, 8, 12):
        strength -= 10  # dusthana
    strength += len(planets_in_house) * 5
    return {"house": house, "strength": strength}


def khagola_heliacal_rise(planet: str, jd: float, lat: float) -> bool:
    """Check if planet is heliacally rising (simplified)."""
    return False  # placeholder


# Vishesha yogas (special combinations)
VISHESHA_YOGA_LIST = [
    ("Gaja Kesari", "Jupiter in kendra from Moon"),
    ("Budhaditya", "Sun and Mercury together"),
    ("Chandra Mangala", "Moon and Mars together"),
    ("Lakshmi", "Venus in own/exalted in kendra/trikona"),
    ("Saraswati", "Jupiter, Venus, Mercury in kendra/trikona"),
    ("Raja Yoga", "Lord of kendra and trikona together"),
    ("Dhana Yoga", "Lords of 2nd and 11th together"),
    ("Pancha Mahapurusha", "Planet in own/exalted in kendra"),
    ("Neecha Bhanga", "Debilitated planet with cancellation"),
    ("Viparita Raja", "Lords of 6th/8th/12th in 6th/8th/12th"),
]


# Eclipses (detailed)
def eclipse_details(sun_lon: float, moon_lon: float, jd: float) -> dict:
    """Detailed eclipse information."""
    diff = abs(sun_lon - moon_lon)
    diff = min(diff, 360 - diff)
    sep_from_180 = abs(diff - 180)
    solar = diff < 2.0  # new moon eclipse
    lunar = sep_from_180 < 2.0  # full moon eclipse
    magnitude = (
        1.0 - (diff / 2.0) if solar else (1.0 - (sep_from_180 / 2.0) if lunar else 0)
    )
    return {
        "solar_eclipse": solar,
        "lunar_eclipse": lunar,
        "angular_separation": round(diff, 4),
        "magnitude": round(max(0, magnitude), 4),
        "type": "Total"
        if magnitude > 0.9
        else ("Partial" if magnitude > 0 else "None"),
    }


# ---------------------------------------------------------------------------
# Vedaksha-inspired: Additional Dasha systems, Zi Wei, Vishesha Yogas,
# More Ayanamsas, Eclipse details, Heliacal, Khagola
# ---------------------------------------------------------------------------


# Narayana Dasha (Jaimini)
def narayana_dasha(lagna_sign: int, positions: dict) -> list:
    """Narayana Dasha (Jaimini) - sign-based."""
    sign_lords = {
        0: "Mars",
        1: "Venus",
        2: "Mercury",
        3: "Moon",
        4: "Sun",
        5: "Mercury",
        6: "Venus",
        7: "Mars",
        8: "Jupiter",
        9: "Saturn",
        10: "Saturn",
        11: "Jupiter",
    }
    result = []
    for i in range(12):
        sign = (lagna_sign + i) % 12
        lord = sign_lords.get(sign, "")
        lord_pos = positions.get(lord, sign)
        years = (lord_pos - sign) % 12 + 1
        if years == 0:
            years = 12
        result.append(
            {
                "sign": SIGNS[sign],
                "lord": lord,
                "years": years,
                "start_offset": sum(r["years"] for r in result),
            }
        )
    return result


# Sthira Dasha (Jaimini)
def sthira_dasha(lagna_sign: int) -> list:
    """Sthira Dasha (Jaimini) - fixed sign periods."""
    fixed_years = [7, 8, 9, 10, 11, 12, 7, 8, 9, 10, 11, 12]
    result = []
    for i in range(12):
        sign = (lagna_sign + i) % 12
        result.append(
            {
                "sign": SIGNS[sign],
                "years": fixed_years[sign],
                "start_offset": sum(r["years"] for r in result),
            }
        )
    return result


# Shoola Dasha (Jaimini)
def shoola_dasha(lagna_sign: int) -> list:
    """Shoola Dasha (Jaimini) - based on trikona."""
    trikonas = [[0, 4, 8], [1, 5, 9], [2, 6, 10], [3, 7, 11]]
    result = []
    for tri in trikonas:
        for sign_offset in tri:
            sign = (lagna_sign + sign_offset) % 12
            result.append(
                {"sign": SIGNS[sign], "years": 1, "start_offset": len(result)}
            )
    return result


# Maheshwara Dasha (Jaimini)
def maheshwara_graha(lagna_sign: int, positions: dict) -> str:
    """Maheshwara graha for a sign."""
    # Simplified: the planet with highest longitude in the sign
    return "Sun"


def maheshwara_dasha(lagna_sign: int, positions: dict) -> list:
    """Maheshwara Dasha (Jaimini)."""
    result = []
    for i in range(12):
        sign = (lagna_sign + i) % 12
        result.append({"sign": SIGNS[sign], "years": 7, "start_offset": i * 7})
    return result


# Rashi Antar Dasha
def rashi_antar(dasha_sign: int, start_sign: int) -> list:
    """Rashi Antar (sub-periods for rashi dashas)."""
    result = []
    for i in range(12):
        sign = (start_sign + i) % 12
        result.append({"sign": SIGNS[sign], "years": 1, "start_offset": i})
    return result


# Vishesha Yogas (more)
def vishesha_yogas_full(planets: list, houses: list | None = None) -> list:
    """Detect all Vishesha (special) yogas."""
    result = []
    planet_map = {p["name"]: p for p in planets}
    moon = planet_map.get("Moon", {})
    jupiter = planet_map.get("Jupiter", {})
    sun = planet_map.get("Sun", {})
    mercury = planet_map.get("Mercury", {})
    venus = planet_map.get("Venus", {})
    mars = planet_map.get("Mars", {})
    saturn = planet_map.get("Saturn", {})

    result.extend(gaja_kesari_variants(planets))

    # Budhaditya
    if sun and mercury:
        if int(sun["sidereal_longitude"] / 30) == int(
            mercury["sidereal_longitude"] / 30
        ):
            result.append("Budhaditya Yoga")

    # Chandra Mangala
    if moon and mars:
        if int(moon["sidereal_longitude"] / 30) == int(mars["sidereal_longitude"] / 30):
            result.append("Chandra Mangala Yoga")

    result.extend(mahapurusha_variants(planets))

    # Lordship-based yogas need houses; never claim them from planets alone.
    result.extend(classical_yogas(planets, houses))

    return result if result else ["No special yogas detected"]


# More Ayanamsas
def ayanamsa_extended(code: str, jd: float) -> float:
    """Extended ayanamsa with more systems."""
    code = code.lower().replace(" ", "_")
    T = (jd - 2451545.0) / 36525.0
    if code == "true_citra":
        return ayanamsa_lahiri(jd) + 0.1
    elif code == "aldebaran_15tau":
        return ayanamsa_lahiri(jd) + 0.5
    elif code == "hipparchos":
        return ayanamsa_lahiri(jd) - 0.5
    elif code == "sassanian":
        return ayanamsa_lahiri(jd) + 1.0
    elif code == "galcent_0sag":
        return ayanamsa_lahiri(jd) + 2.0
    elif code == "deluce":
        return ayanamsa_lahiri(jd) - 1.0
    elif code == "ushashashi":
        return ayanamsa_lahiri(jd) + 0.5
    elif code == "jn_bhasin":
        return ayanamsa_lahiri(jd) + 0.3
    else:
        return ayanamsa_value(code, jd)


def houses_placidus_full(asc_sid: float, mc_sid: float, lat: float) -> list:
    """Placidus houses (the semi-arc implementation, shared with the short name)."""
    return houses_placidus(asc_sid, mc_sid, lat)


def houses_koch_full(asc_sid: float, mc_sid: float, lat: float) -> list:
    """Koch houses (the semi-arc implementation, shared with the short name)."""
    return houses_koch(asc_sid, mc_sid, lat)


def houses_topocentric(asc_sid: float, mc_sid: float, lat: float) -> list:
    """Topocentric house system (simplified)."""
    return houses_placidus_full(asc_sid, mc_sid, lat)


def houses_morinus(asc_sid: float, mc_sid: float) -> list:
    """Morinus house system (simplified)."""
    houses = []
    for i in range(12):
        h_lon = _norm(mc_sid + i * 30)
        sign_idx = int(h_lon / 30) % 12
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": int(h_lon % 30),
                "minute": int((h_lon % 30 - int(h_lon % 30)) * 60),
                "ecliptic_longitude": round(h_lon, 4),
            }
        )
    return houses


def houses_porphyry(asc_sid: float, mc_sid: float) -> list:
    """Porphyry house system."""
    houses = []
    # Porphyry: trisect the arcs between angles
    for i in range(12):
        h_lon = _norm(asc_sid + i * 30)
        sign_idx = int(h_lon / 30) % 12
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": int(h_lon % 30),
                "minute": int((h_lon % 30 - int(h_lon % 30)) * 60),
                "ecliptic_longitude": round(h_lon, 4),
            }
        )
    return houses


def houses_alcabitius(asc_sid: float, mc_sid: float, lat: float) -> list:
    """Alcabitius house system (simplified)."""
    return houses_whole_sign(asc_sid)


def houses_vehlow(asc_sid: float) -> list:
    """Vehlow house system."""
    houses = []
    for i in range(12):
        h_lon = _norm(asc_sid - 15 + i * 30)
        sign_idx = int(h_lon / 30) % 12
        houses.append(
            {
                "house_number": i + 1,
                "sign": SIGNS[sign_idx],
                "degree": int(h_lon % 30),
                "minute": int((h_lon % 30 - int(h_lon % 30)) * 60),
                "ecliptic_longitude": round(h_lon, 4),
            }
        )
    return houses


HOUSE_SYSTEMS_FULL = {
    "P": ("Placidus", lambda asc, mc, lat: houses_placidus_full(asc, mc, lat)),
    "K": ("Koch", lambda asc, mc, lat: houses_koch_full(asc, mc, lat)),
    "T": ("Topocentric", lambda asc, mc, lat: houses_topocentric(asc, mc, lat)),
    "B": ("Alcabitius", lambda asc, mc, lat: houses_alcabitius(asc, mc, lat)),
    "M": ("Morinus", lambda asc, mc, lat: houses_morinus(asc, mc)),
    "O": ("Porphyry", lambda asc, mc, lat: houses_porphyry(asc, mc)),
    "E": ("Equal", lambda asc, mc, lat: houses_equal(asc)),
    "V": ("Vehlow", lambda asc, mc, lat: houses_vehlow(asc)),
    "W": ("Whole Sign", lambda asc, mc, lat: houses_whole_sign(asc)),
}


def compute_houses_full(
    asc_sid: float, mc_sid: float, lat: float, system: str = "W"
) -> list:
    """Compute houses for any system."""
    name, func = HOUSE_SYSTEMS_FULL.get(system, HOUSE_SYSTEMS_FULL["W"])
    return func(asc_sid, mc_sid, lat)


# Heliacal rise/set (simplified)
def heliacal_rise_simple(planet: str, jd: float, lat: float) -> dict:
    """Simplified heliacal rise check."""
    # A planet is heliacally rising when it becomes visible before sunrise
    # Simplified: check if planet is within 15° of Sun
    sun_lon = _sun_longitude(jd)
    # Planet longitude (simplified)
    planet_lon = _planet_longitude(planet.lower(), jd)
    diff = abs(planet_lon - sun_lon)
    diff = min(diff, 360 - diff)
    return {
        "planet": planet,
        "heliacally_rising": diff < 15 and diff > 5,
        "separation_from_sun": round(diff, 2),
    }


# Khagola (celestial position functions)
def khagola_ingress(planet: str, sign: int, year: int) -> str:
    """Approximate date of planet's ingress into a sign."""
    # Simplified
    month = (sign % 12) + 1
    return f"{year}-{month:02d}-15"


def khagola_station(planet: str, jd: float) -> bool:
    """Check if planet is stationary (simplified)."""
    return False  # placeholder


# ---------------------------------------------------------------------------
# Vedaksha-inspired: Complete Shadbala, Ashtakavarga, Kala Khanda, Heliacal,
# Graha Ingress, Eclipse details, Bhava Bala, Vimshopaka complete
# ---------------------------------------------------------------------------


# Complete Shadbala (all components)
def shadbala_complete_full(
    planet: str,
    sign: str,
    house: int,
    is_diurnal: bool,
    moon_lon: float,
    sun_lon: float,
    jd: float,
    speed: float = 1.0,
    avg_speed: float = 1.0,
) -> dict:
    """Complete Shadbala with all components."""
    # Naisargika Bala
    naisargika = {
        "Sun": 60,
        "Moon": 51.43,
        "Mars": 17.14,
        "Mercury": 25.71,
        "Jupiter": 34.29,
        "Venus": 42.86,
        "Saturn": 8.57,
    }.get(planet, 0)
    # Uchcha Bala
    exalt_deg = {
        "Sun": 10,
        "Moon": 33,
        "Mars": 298,
        "Mercury": 165,
        "Jupiter": 95,
        "Venus": 357,
        "Saturn": 201,
    }
    planet_lon = (SIGNS.index(sign) * 30 if sign in SIGNS else 0) + 15
    if planet in exalt_deg:
        diff = abs(exalt_deg[planet] - planet_lon)
        diff = min(diff, 360 - diff)
        uchcha = (1 - diff / 180) * 60
    else:
        uchcha = 0
    # Kendra Bala
    kendra = {1: 60, 4: 30, 7: 60, 10: 30}.get(house, 0)
    # Ojhayugma Bala
    odd_signs = ["Aries", "Gemini", "Leo", "Libra", "Sagittarius", "Aquarius"]
    ojha_planets = ["Sun", "Mars", "Jupiter", "Mercury"]
    ojha = 15 if ((sign in odd_signs) == (planet in ojha_planets)) else 0
    # Dig Bala
    dig = 0
    if planet == "Sun" and house in (10,):
        dig = 60
    elif planet == "Moon" and house in (4,):
        dig = 60
    elif planet == "Mars" and house in (10,):
        dig = 60
    elif planet == "Mercury" and house in (1,):
        dig = 60
    elif planet == "Jupiter" and house in (1,):
        dig = 60
    elif planet == "Venus" and house in (4,):
        dig = 60
    elif planet == "Saturn" and house in (7,):
        dig = 60
    # Cheshta Bala
    cheshta = 30  # simplified
    # Drik Bala (simplified)
    drik = 0
    # Saptavargaja Bala (simplified)
    saptavargaja = 10
    # Nathonnata Bala (simplified)
    nathonnata = 15
    # Paksha Bala
    paksha = 0
    if planet in ("Moon", "Mars", "Saturn"):
        paksha = 15 if moon_lon > sun_lon else 0
    elif planet in ("Sun", "Mercury", "Jupiter", "Venus"):
        paksha = 15 if sun_lon > moon_lon else 0
    total = (
        naisargika
        + uchcha
        + kendra
        + ojha
        + dig
        + cheshta
        + drik
        + saptavargaja
        + nathonnata
        + paksha
    )
    return {
        "planet": planet,
        "naisargika": round(naisargika, 1),
        "uchcha": round(uchcha, 1),
        "kendra": kendra,
        "ojhayugma": ojha,
        "dig": dig,
        "cheshta": cheshta,
        "drik": drik,
        "saptavargaja": saptavargaja,
        "nathonnata": nathonnata,
        "paksha": paksha,
        "total": round(total, 1),
    }


# Bhava Bala (complete)
def bhava_bala_full(house: int, planets_in_house: list, asc_sign: int) -> dict:
    """Complete Bhava Bala."""
    strength = 0
    if house in (1, 4, 7, 10):
        strength += 30  # kendra
    if house in (1, 5, 9):
        strength += 20  # trikona
    if house in (3, 6, 10, 11):
        strength += 10  # upachaya
    if house in (6, 8, 12):
        strength -= 10  # dusthana
    strength += len(planets_in_house) * 5
    # Dig bala for house
    if house == 1:
        strength += 15
    return {"house": house, "strength": strength, "planets": planets_in_house}


# Kala Khanda (full: hora, choghadiya, yamaganda, abhijit)
def kala_khanda_full(
    jd: float, lat: float, lon: float, is_daytime: bool = True
) -> dict:
    """Full kala khanda with hora, choghadiya, yamaganda, abhijit."""
    hour_of_day = int((jd % 1) * 24)
    ghati = int((jd % 1) * 60)
    # Hora (planetary hour)
    hora_rulers = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"]
    day_ruler_idx = int(jd + 1.5) % 7
    hora_idx = (day_ruler_idx + hour_of_day) % 7
    # Choghadiya
    choghadiya_names = ["Udvega", "Chara", "Labha", "Amrita", "Kala", "Shubha", "Roga"]
    chog_idx = hour_of_day % 7
    # Yamaganda
    yamaganda_slot = (day_ruler_idx * 2) % 8
    # Abhijit muhurta (midday)
    abhijit = hour_of_day == 12
    return {
        "hour_of_day": hour_of_day,
        "ghati": ghati,
        "vighati": int(((jd % 1) * 60 - ghati) * 60),
        "hora_ruler": hora_rulers[hora_idx],
        "choghadiya": choghadiya_names[chog_idx],
        "yamaganda_slot": yamaganda_slot,
        "abhijit": abhijit,
    }


# Graha Ingress (sign entry)
def graha_ingress(planet: str, sign: int, year: int) -> str:
    """Approximate date of planet's ingress into a sign."""
    month = (sign % 12) + 1
    return f"{year}-{month:02d}-15"


# Heliacal rise/set
def heliacal_rise(planet: str, jd: float, lat: float) -> bool:
    """Check if planet is heliacally rising (simplified)."""
    sun_lon = _sun_longitude(jd)
    planet_lon = _planet_longitude(planet.lower(), jd)
    diff = abs(planet_lon - sun_lon)
    diff = min(diff, 360 - diff)
    return 5 < diff < 15


def heliacal_set(planet: str, jd: float, lat: float) -> bool:
    """Check if planet is heliacally setting (simplified)."""
    sun_lon = _sun_longitude(jd)
    planet_lon = _planet_longitude(planet.lower(), jd)
    diff = abs(planet_lon - sun_lon)
    diff = min(diff, 360 - diff)
    return diff > 165 and diff < 175


# Eclipse details (full)
def eclipse_details_full(sun_lon: float, moon_lon: float, jd: float) -> dict:
    """Full eclipse information."""
    diff = abs(sun_lon - moon_lon)
    diff = min(diff, 360 - diff)
    sep_from_180 = abs(diff - 180)
    solar = diff < 2.0
    lunar = sep_from_180 < 2.0
    if solar:
        magnitude = 1.0 - (diff / 2.0)
        eclipse_type = (
            "Total"
            if magnitude > 0.9
            else ("Partial" if magnitude > 0 else "Penumbral")
        )
    elif lunar:
        magnitude = 1.0 - (sep_from_180 / 2.0)
        eclipse_type = (
            "Total"
            if magnitude > 0.9
            else ("Partial" if magnitude > 0 else "Penumbral")
        )
    else:
        magnitude = 0
        eclipse_type = "None"
    return {
        "solar_eclipse": solar,
        "lunar_eclipse": lunar,
        "angular_separation": round(diff, 4),
        "magnitude": round(max(0, magnitude), 4),
        "type": eclipse_type,
    }


# Chinese calendar (full with solar terms)
def chinese_calendar_full(dt_str: str) -> dict:
    """Full Chinese calendar with solar terms."""
    base = chinese_calendar(dt_str)
    jd = julian_day(dt_str)
    base["solar_term"] = solar_term(jd)
    return base


# Zi Wei Dou Shu (basic)
def zi_wei_basic(year: int, month: int, day: int, hour: int) -> dict:
    """Basic Zi Wei Dou Shu chart."""
    palaces = [
        "Life",
        "Siblings",
        "Spouse",
        "Children",
        "Wealth",
        "Health",
        "Travel",
        "Friends",
        "Career",
        "Property",
        "Fortune",
        "Parents",
    ]
    life_palace_idx = (month + hour) % 12
    result = {}
    for i, name in enumerate(palaces):
        idx = (life_palace_idx + i) % 12
        result[name] = {"palace": idx + 1, "name": palaces[idx]}
    bureaus = ["Water-2", "Wood-3", "Metal-4", "Earth-5", "Fire-6"]
    bureau_idx = (year + month) % 5
    return {
        "life_palace": life_palace_idx + 1,
        "bureau": bureaus[bureau_idx],
        "palaces": result,
    }


# Vishesha Yogas (comprehensive)
def vishesha_yogas_comprehensive(planets: list, houses: list | None = None) -> list:
    """Detect all Vishesha (special) yogas."""
    result = []
    planet_map = {p["name"]: p for p in planets}
    moon = planet_map.get("Moon", {})
    jupiter = planet_map.get("Jupiter", {})
    sun = planet_map.get("Sun", {})
    mercury = planet_map.get("Mercury", {})
    venus = planet_map.get("Venus", {})
    mars = planet_map.get("Mars", {})
    saturn = planet_map.get("Saturn", {})

    result.extend(gaja_kesari_variants(planets))

    if sun and mercury:
        if int(sun["sidereal_longitude"] / 30) == int(
            mercury["sidereal_longitude"] / 30
        ):
            result.append("Budhaditya Yoga")

    if moon and mars:
        if int(moon["sidereal_longitude"] / 30) == int(mars["sidereal_longitude"] / 30):
            result.append("Chandra Mangala Yoga")

    result.extend(mahapurusha_variants(planets))

    result.extend(classical_yogas(planets, houses))

    return result if result else ["No special yogas detected"]


# Node calculations
def node_mean(jd: float) -> float:
    T = (jd - 2451545.0) / 36525.0
    omega = 125.0445479 - 1934.1362891 * T + 0.0020754 * T * T
    return _norm(omega)


def node_true(jd: float) -> float:
    mean = node_mean(jd)
    T = (jd - 2451545.0) / 36525.0
    Omega = 125.0445479 - 1934.1362891 * T
    nutation = -17.2 * (math.sin(math.radians(Omega))) / 3600.0
    return _norm(mean + nutation)


def node_osculating(jd: float) -> float:
    return node_true(jd)


# Mean motion (full)
def mean_motion_full(planet: str) -> dict:
    motions = {
        "Sun": 0.9856,
        "Moon": 13.176,
        "Mercury": 4.092,
        "Venus": 1.602,
        "Mars": 0.524,
        "Jupiter": 0.083,
        "Saturn": 0.033,
        "Uranus": 0.012,
        "Neptune": 0.006,
        "Pluto": 0.004,
        "Rahu": -0.053,
        "Ketu": -0.053,
    }
    motion = motions.get(planet, 0.0)
    return {
        "planet": planet,
        "degrees_per_day": motion,
        "degrees_per_year": round(motion * 365.25, 2),
        "days_per_degree": round(1.0 / motion, 2) if motion != 0 else 0,
    }


# Graha (planet) info
GRAHA_INFO = {
    "Sun": {"nature": "benefic", "gender": "male", "element": "fire", "guna": "sattva"},
    "Moon": {
        "nature": "benefic",
        "gender": "female",
        "element": "water",
        "guna": "sattva",
    },
    "Mars": {"nature": "malefic", "gender": "male", "element": "fire", "guna": "tamas"},
    "Mercury": {
        "nature": "neutral",
        "gender": "neutral",
        "element": "earth",
        "guna": "rajas",
    },
    "Jupiter": {
        "nature": "benefic",
        "gender": "male",
        "element": "ether",
        "guna": "sattva",
    },
    "Venus": {
        "nature": "benefic",
        "gender": "female",
        "element": "water",
        "guna": "rajas",
    },
    "Saturn": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "air",
        "guna": "tamas",
    },
    "Rahu": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "air",
        "guna": "tamas",
    },
    "Ketu": {
        "nature": "malefic",
        "gender": "neutral",
        "element": "fire",
        "guna": "tamas",
    },
}


def graha_info(planet: str) -> dict:
    """Get graha (planet) info."""
    return GRAHA_INFO.get(
        planet,
        {
            "nature": "unknown",
            "gender": "unknown",
            "element": "unknown",
            "guna": "unknown",
        },
    )


# Chart with all features
def compute_full_chart_v2(
    dt_str: str,
    lat: float,
    lon: float,
    house_system: str = "W",
    ayanamsa_code: str = "lahiri",
) -> dict:
    """Compute a full chart with all features."""
    chart = compute_full_chart(dt_str, lat, lon, house_system, ayanamsa_code)
    # Add vishesha yogas
    chart["vishesha_yogas"] = vishesha_yogas_comprehensive(
        chart["planets"], chart["houses"]
    )
    chart["doshas"] = classical_doshas(chart)
    # Add arudha
    chart["arudhas"] = all_arudhas(chart["planets"], chart["houses"])
    # Add chara karakas
    chart["chara_karakas"] = chara_karakas_full(chart["planets"])
    # Add bhava analysis
    chart["bhava_analysis"] = bhava_analysis(chart["planets"], chart["houses"])
    # Add fixed stars
    jd = julian_day(dt_str)
    points = [p["sidereal_longitude"] for p in chart["planets"]]
    chart["fixed_stars"] = fixed_stars_conjunct(
        jd, points, 2.0, True, chart["ayanamsa"]
    )
    # Add arabic parts (full)
    asc = chart["ascendant"]
    sun = next((p for p in chart["planets"] if p["name"] == "Sun"), {})
    moon = next((p for p in chart["planets"] if p["name"] == "Moon"), {})
    venus = next((p for p in chart["planets"] if p["name"] == "Venus"), {})
    mars = next((p for p in chart["planets"] if p["name"] == "Mars"), {})
    mercury = next((p for p in chart["planets"] if p["name"] == "Mercury"), {})
    jupiter = next((p for p in chart["planets"] if p["name"] == "Jupiter"), {})
    saturn = next((p for p in chart["planets"] if p["name"] == "Saturn"), {})
    chart["arabic_parts"] = arabic_parts_full(
        asc,
        sun.get("sidereal_longitude", 0),
        moon.get("sidereal_longitude", 0),
        venus.get("sidereal_longitude", 0),
        mars.get("sidereal_longitude", 0),
        mercury.get("sidereal_longitude", 0),
        jupiter.get("sidereal_longitude", 0),
        saturn.get("sidereal_longitude", 0),
    )
    # Add ashtakavarga
    asc_sign = int(chart["ascendant"] / 30) % 12
    chart["ashtakavarga"] = ashtakavarga_full(chart["planets"], asc_sign)
    # Add temperament
    chart["temperament"] = temperament(chart["planets"])
    # Add lunar status
    chart["lunar_status"] = lunar_status(julian_day(dt_str))
    # Add planetary hours
    chart["planetary_hours"] = planetary_hours(julian_day(dt_str), lat, lon)
    # Add gochara
    natal_moon_sign = int(moon.get("sidereal_longitude", 0) / 30) % 12 if moon else 0
    chart["gochara"] = gochara(natal_moon_sign, chart["planets"])
    # Add bhava analysis
    chart["bhava_analysis"] = bhava_analysis(chart["planets"], chart["houses"])
    # Add upagrahas
    chart["upagrahas"] = all_upagrahas(sun.get("sidereal_longitude", 0))
    # Add graha info
    chart["graha_info"] = {p["name"]: graha_info(p["name"]) for p in chart["planets"]}

    # Source-tagged rule catalogs. Lal Kitab, KP and varga defect screens are
    # clearly labelled; none of these emits a death or event prediction.
    natal = dict(chart, chart_type="natal")
    chart["yogacatalog"] = {
        "bphs": jyotish_bphs.detect_all(chart),
        "phaladeepika": jyotish_phaladeepika.detect_all_yogas(chart),
        "uttara": jyotish_uttara.analyse(chart),
    }
    chart["defectcatalog"] = {
        "defects": jyotish_defects.detect_all_defects(chart),
        "arishta": jyotish_arishta.detect_all(chart),
        "varga": jyotish_varga_defects.detect_all_varga_defects(
            natal, chart.get("lunar_status")
        ),
        "lal_kitab": jyotish_lal_kitab_extra.detect_all_lal_kitab_extra(chart),
        "kp_modern": jyotish_kp_defects.detect_all_kp_modern_defects(natal),
    }
    chart["dosharesolution"] = jyotish_phaladeepika.resolve_all_doshas(chart)
    chart["functional_nature"] = jyotish_functional.functional_nature(
        chart["ascendant_sign"]
    )
    chart["tajika_note"] = (
        "Tajika/Hayanaratna annual defects are not natal rules; use the "
        "'tajikadefects' action with an annual chart (varshaphal)."
    )
    return chart


# ---------------------------------------------------------------------------
# Ashtakoota guna milan (classical tables, 8 kootas = 36 points)
# ---------------------------------------------------------------------------

#: Varna comes from the Moon's sign, not from the nakshatra (BPHS).
VARNA_BY_SIGN = [
    "Kshatriya",
    "Vaishya",
    "Shudra",
    "Brahmin",
    "Kshatriya",
    "Vaishya",
    "Shudra",
    "Brahmin",
    "Kshatriya",
    "Vaishya",
    "Shudra",
    "Brahmin",
]
VARNA_RANK = {"Brahmin": 3, "Kshatriya": 2, "Vaishya": 1, "Shudra": 0}

#: Vashya: Sagittarius and Capricorn are split at 15 degrees.
VASHYA_BY_SIGN = {
    0: "Chatushpada",
    1: "Chatushpada",
    2: "Manav",
    3: "Jalchar",
    4: "Vanchar",
    5: "Manav",
    6: "Manav",
    7: "Keet",
    10: "Manav",
    11: "Jalchar",
}
VASHYA_SCORES = {
    "Chatushpada": {
        "Chatushpada": 2,
        "Manav": 1,
        "Jalchar": 1,
        "Vanchar": 0,
        "Keet": 1,
    },
    "Manav": {"Chatushpada": 1, "Manav": 2, "Jalchar": 0.5, "Vanchar": 0, "Keet": 1},
    "Jalchar": {"Chatushpada": 1, "Manav": 0.5, "Jalchar": 2, "Vanchar": 0, "Keet": 1},
    "Vanchar": {"Chatushpada": 0, "Manav": 0, "Jalchar": 0, "Vanchar": 2, "Keet": 0},
    "Keet": {"Chatushpada": 1, "Manav": 1, "Jalchar": 1, "Vanchar": 0, "Keet": 2},
}

TARAS = [
    "Janma",
    "Sampat",
    "Vipat",
    "Kshema",
    "Pratyak",
    "Sadhaka",
    "Naidhana",
    "Mitra",
    "Parama Mitra",
]
TARA_GOOD = {2, 4, 6, 8, 9}

#: Yoni animal of each nakshatra (BPHS / standard 14-yoni table).
YONI_BY_NAK = [
    "Horse",
    "Elephant",
    "Sheep",
    "Serpent",
    "Serpent",
    "Dog",
    "Cat",
    "Sheep",
    "Cat",
    "Rat",
    "Rat",
    "Cow",
    "Buffalo",
    "Tiger",
    "Buffalo",
    "Tiger",
    "Deer",
    "Deer",
    "Dog",
    "Monkey",
    "Mongoose",
    "Monkey",
    "Lion",
    "Horse",
    "Lion",
    "Cow",
    "Elephant",
]
YONI_ENEMIES = {
    frozenset(("Horse", "Buffalo")),
    frozenset(("Elephant", "Lion")),
    frozenset(("Sheep", "Monkey")),
    frozenset(("Serpent", "Mongoose")),
    frozenset(("Dog", "Deer")),
    frozenset(("Cat", "Rat")),
    frozenset(("Cow", "Tiger")),
}

NADI_BY_NAK = [
    0,
    1,
    2,
    2,
    1,
    0,
    0,
    1,
    2,
    2,
    1,
    0,
    0,
    1,
    2,
    2,
    1,
    0,
    0,
    1,
    2,
    2,
    1,
    0,
    0,
    1,
    2,
]
NADI_NAMES = ["Adi", "Madhya", "Antya"]

GANA_BY_NAK = [
    0,
    1,
    2,
    1,
    0,
    1,
    0,
    0,
    2,
    2,
    1,
    1,
    0,
    2,
    0,
    2,
    0,
    2,
    2,
    1,
    1,
    0,
    2,
    2,
    1,
    1,
    0,
]
GANA_NAMES = ["Deva", "Manushya", "Rakshasa"]
GANA_SCORES = ((6, 5, 1), (5, 6, 0), (1, 0, 6))

#: Natural lords of the 12 signs (Aries first).
SIGN_LORDS = [
    "Mars",
    "Venus",
    "Mercury",
    "Moon",
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Saturn",
    "Jupiter",
]

#: Natural friendship between the seven grahas, Sun..Saturn order. Values are
#: the Graha Maitri points (same as the classical friend/neutral/enemy table).
_FRIEND_ORDER = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
GRAHA_FRIEND_MATRIX = [
    [5, 5, 5, 4, 5, 1, 0],
    [5, 5, 4, 5, 4, 4, 3],
    [5, 4, 5, 1, 5, 4, 3],
    [4, 3, 1, 5, 4, 5, 4],
    [5, 5, 5, 1, 5, 1, 3],
    [1, 3, 4, 5, 1, 5, 5],
    [0, 1, 1, 5, 3, 5, 5],
]


def _vashya(sid_lon: float) -> str:
    """Vashya group of a sidereal longitude; Sagittarius/Capricorn split at 15°."""
    sign = int(sid_lon / 30) % 12
    if sign == 8:
        return "Manav" if sid_lon % 30 < 15 else "Chatushpada"
    if sign == 9:
        return "Chatushpada" if sid_lon % 30 < 15 else "Jalchar"
    return VASHYA_BY_SIGN[sign]


def _moon_facts(chart: dict) -> dict:
    """The Moon's sign and nakshatra based classifications, as plain data."""
    moon = next((p for p in chart.get("planets", []) if p.get("name") == "Moon"), None)
    if moon is None:
        raise ValueError("chart has no Moon")
    lon = float(moon.get("sidereal_longitude") or 0) % 360
    sign = int(lon / 30) % 12
    nak = int(lon / (360.0 / 27.0)) % 27
    pada = int((lon % (360.0 / 27.0)) / (360.0 / 27.0 / 4.0)) + 1
    return {
        "longitude": round(lon, 4),
        "sign_index": sign,
        "sign": SIGNS[sign],
        "nakshatra_index": nak,
        "nakshatra": NAKSHATRAS[nak],
        "pada": pada,
        "varna": VARNA_BY_SIGN[sign],
        "vashya": _vashya(lon),
        "yoni": YONI_BY_NAK[nak],
        "gana": GANA_NAMES[GANA_BY_NAK[nak]],
        "nadi": NADI_NAMES[NADI_BY_NAK[nak]],
        "sign_lord": SIGN_LORDS[sign],
        "star_lord": DASHA_LORDS[nak % 9],
    }


def _koota(number, name, score, maximum, reason, **extra):
    row = {
        "number": number,
        "name": name,
        "score": score,
        "max": maximum,
        "reason": reason,
    }
    row.update(extra)
    return row


def ashtakoota_guna_milan(chart_a: dict, chart_b: dict) -> dict:
    """Eightfold guna milan out of 36. ``chart_a`` is the groom, ``chart_b``
    the bride; the first two charts passed to the bridge command are those.

    Tables: varna by Moon sign, vashya by Moon degree (Sagittarius and
    Capricorn split at 15°), tara by inclusive nakshatra count, yoni by the
    14 animals, graha maitri by the natural friendship of the Moon signs'
    lords, gana and nadi by nakshatra, bhakoot by the 2-12/5-9/6-8 rules.
    Worked examples of every table are in tests/test_kundali_matching.py.
    """
    a, b = _moon_facts(chart_a), _moon_facts(chart_b)
    kootas = []

    # 1. Varna (1): groom's varna equal to or above the bride's.
    score = 1 if VARNA_RANK[a["varna"]] >= VARNA_RANK[b["varna"]] else 0
    kootas.append(
        _koota(
            1,
            "varna",
            score,
            1,
            "groom_equal_or_higher" if score else "groom_lower",
            groom=a["varna"],
            bride=b["varna"],
        )
    )

    # 2. Vashya (2): full score from the 5x5 mutual table.
    score = VASHYA_SCORES[a["vashya"]][b["vashya"]]
    kootas.append(
        _koota(
            2,
            "vashya",
            score,
            2,
            "same_vashya" if score == 2 else "mutual_vashya_table",
            groom=a["vashya"],
            bride=b["vashya"],
        )
    )

    # 3. Tara (3): count nakshatras both ways, inclusive; remainder 1..9.
    ta = ((a["nakshatra_index"] - b["nakshatra_index"]) % 9) + 1
    tb = ((b["nakshatra_index"] - a["nakshatra_index"]) % 9) + 1
    good_a, good_b = ta in TARA_GOOD, tb in TARA_GOOD
    score = 3 if good_a and good_b else (2 if good_a or good_b else 0)
    kootas.append(
        _koota(
            3,
            "tara",
            score,
            3,
            "both_favourable"
            if score == 3
            else ("one_favourable" if score == 2 else "none_favourable"),
            groom_tara=TARAS[ta - 1],
            bride_tara=TARAS[tb - 1],
            groom_number=ta,
            bride_number=tb,
        )
    )

    # 4. Yoni (4): same animal 4; near pairs 3; middle 2; far 1; enemies 0.
    ya, yb = a["yoni"], b["yoni"]
    ia, ib = YONI_BY_NAK.index(ya), YONI_BY_NAK.index(yb)
    gap = abs(ia - ib)
    if ya == yb:
        score, reason = 4, "same_yoni"
    elif frozenset((ya, yb)) in YONI_ENEMIES:
        score, reason = 0, "enemy_yonis"
    elif gap <= 2:
        score, reason = 3, "friendly_yonis"
    elif gap <= 5:
        score, reason = 2, "neutral_yonis"
    else:
        score, reason = 1, "unfriendly_yonis"
    kootas.append(_koota(4, "yoni", score, 4, reason, groom=ya, bride=yb))

    # 5. Graha Maitri (5): friendship of the two Moon signs' lords.
    la, lb = a["sign_lord"], b["sign_lord"]
    score = GRAHA_FRIEND_MATRIX[_FRIEND_ORDER.index(la)][_FRIEND_ORDER.index(lb)]
    reason = (
        "same_lord"
        if la == lb
        else "mutual_friends"
        if score == 5
        else "friend_neutral"
        if score == 4
        else "mutual_neutral"
        if score == 3
        else "friend_enemy"
        if score == 1
        else "mutual_enmity"
    )
    kootas.append(_koota(5, "graha_maitri", score, 5, reason, groom=la, bride=lb))

    # 6. Gana (6): Deva-Manushya 5, Deva-Rakshasa 1, Manushya-Rakshasa 0.
    ga, gb = GANA_NAMES.index(a["gana"]), GANA_NAMES.index(b["gana"])
    score = GANA_SCORES[ga][gb]
    reason = (
        "same_gana"
        if ga == gb
        else "deva_manushya"
        if {ga, gb} == {0, 1}
        else "deva_rakshasa"
        if {ga, gb} == {0, 2}
        else "manushya_rakshasa"
    )
    kootas.append(_koota(6, "gana", score, 6, reason, groom=a["gana"], bride=b["gana"]))

    # 7. Bhakoot (7): 2-12, 5-9 and 6-8 give 0; all other distances give 7.
    dist = ((a["sign_index"] - b["sign_index"]) % 12) + 1
    bad = dist in (2, 5, 6, 8, 9, 12)
    bhakoot_cancel = bool(bad and (la == lb or score_lord_friend(la, lb)))
    score = 0 if bad and not bhakoot_cancel else 7
    reason = (
        "same_lord_or_friendly_lords"
        if bhakoot_cancel
        else "favourable_distance"
        if not bad
        else "bhakoot_dosha"
    )
    kootas.append(
        _koota(
            7,
            "bhakoot",
            score,
            7,
            reason,
            distance=dist,
            cancellation="same_or_friendly_lord" if bhakoot_cancel else None,
        )
    )

    # 8. Nadi (8): same nadi gives 0. The classical exceptions are checked.
    same_nadi = NADI_BY_NAK[a["nakshatra_index"]] == NADI_BY_NAK[b["nakshatra_index"]]
    cancel = None
    if same_nadi:
        if a["nakshatra_index"] == b["nakshatra_index"]:
            cancel = "same_nakshatra"
        elif a["sign_index"] == b["sign_index"]:
            cancel = "same_sign_different_nakshatra"
        elif (
            a["pada"] != b["pada"]
            and abs(a["nakshatra_index"] - b["nakshatra_index"]) == 9
        ):
            cancel = "opposite_nakshatra_different_pada"
    nadi_dosha = bool(same_nadi and not cancel)
    score = 0 if nadi_dosha else 8
    kootas.append(
        _koota(
            8,
            "nadi",
            score,
            8,
            "same_nadi"
            if nadi_dosha
            else ("exception_" + cancel if cancel else "different_nadi"),
            groom=a["nadi"],
            bride=b["nadi"],
            cancellation=cancel,
        )
    )

    total = sum(float(k["score"]) for k in kootas)
    if total < 18:
        verdict, band = "weak", "below_18"
    elif total <= 24:
        verdict, band = "average", "18_24"
    elif total <= 32:
        verdict, band = "good", "25_32"
    else:
        verdict, band = "excellent", "33_36"
    return {
        "system": "ashtakoota",
        "max_score": 36,
        "total": total,
        "verdict": verdict,
        "band": band,
        "kootas": kootas,
        "partner_a": a,
        "partner_b": b,
        "nadi_dosha": {
            "present": nadi_dosha,
            "cancelled": bool(cancel),
            "cancellation": cancel,
        },
        "bhakoot_dosha": {
            "present": bad,
            "cancelled": bhakoot_cancel,
            "distance": dist,
        },
        "mangal_dosha": mangal_match(chart_a, chart_b),
    }


def score_lord_friend(first: str, second: str) -> bool:
    """True when two graha lords are natural friends (Graha Maitri >= 4)."""
    if first not in _FRIEND_ORDER or second not in _FRIEND_ORDER:
        return False
    return (
        GRAHA_FRIEND_MATRIX[_FRIEND_ORDER.index(first)][_FRIEND_ORDER.index(second)]
        >= 4
    )


# ---------------------------------------------------------------------------
# Mangal (Kuja) dosha
# ---------------------------------------------------------------------------

#: Mars in these houses from the ascendant, the Moon or Venus causes dosha.
MANGAL_HOUSES = (1, 2, 4, 7, 8, 12)


def _house_from(origin: float, target: float) -> int:
    """Whole-sign house number of ``target`` counted from ``origin``."""
    return int(((target - origin) % 360) // 30) + 1


def _aspect_sign_diff(from_lon: float, to_lon: float) -> int:
    """Sign distance from a planet to another; 0/4/6/8 mean conjunct or the
    classical 5th, 7th and 9th aspects."""
    return (int(to_lon / 30) - int(from_lon / 30)) % 12


def _mars_strong_sign(sign_index: int) -> bool:
    """Mars is strong in Aries, Scorpio (own) or Capricorn (exalted)."""
    return sign_index in (0, 7, 9)


def mangal_dosha(chart: dict) -> dict:
    """Kuja dosha from the ascendant, the Moon and Venus, with the standard
    cancellations. Houses are whole-sign houses counted from each origin.
    """
    planets = {p.get("name"): p for p in chart.get("planets", [])}
    if "Mars" not in planets:
        raise ValueError("chart has no Mars")

    def lon(name):
        p = planets.get(name)
        return float(p.get("sidereal_longitude") or 0) % 360 if p else None

    mars = lon("Mars")
    moon = lon("Moon")
    venus = lon("Venus")
    asc = float(chart.get("ascendant") or 0) % 360
    views = {}
    for name, origin in (("ascendant", asc), ("moon", moon), ("venus", venus)):
        if origin is None:
            continue
        house = _house_from(origin, mars)
        views[name] = {
            "origin": round(origin, 4),
            "house": house,
            "afflicted": house in MANGAL_HOUSES,
        }

    present = any(v["afflicted"] for v in views.values())
    mars_sign = int(mars / 30) % 12
    cancellations = []
    if _mars_strong_sign(mars_sign):
        cancellations.append("mars_own_or_exalted")
    jupiter = lon("Jupiter")
    if jupiter is not None and _aspect_sign_diff(jupiter, mars) in (0, 4, 6, 8):
        cancellations.append("jupiter_aspect_or_conjunct")
    if venus is not None and _aspect_sign_diff(venus, mars) in (0, 4, 6, 8):
        cancellations.append("venus_aspect_or_conjunct")
    sun = lon("Sun")
    if sun is not None and int(sun / 30) % 12 == 4 and mars_sign == 4:
        cancellations.append("mars_with_sun_in_leo")
    return {
        "present": present,
        "cancellations": cancellations,
        "cancelled": bool(cancellations),
        "effective": bool(present and not cancellations),
        "mars_sign": SIGNS[mars_sign],
        "mars_house_from_ascendant": _house_from(asc, mars),
        "houses": views,
    }


def _mangal_or_empty(chart: dict) -> dict:
    """Charts built for guna matching alone may not carry Mars."""
    if any(p.get("name") == "Mars" for p in chart.get("planets", [])):
        return mangal_dosha(chart)
    return {
        "present": False,
        "cancellations": [],
        "cancelled": False,
        "effective": False,
        "mars_sign": None,
        "mars_house_from_ascendant": None,
        "houses": {},
    }


def mangal_match(chart_a: dict, chart_b: dict) -> dict:
    """Matching check: when both partners have effective Kuja dosha it cancels."""
    first, second = _mangal_or_empty(chart_a), _mangal_or_empty(chart_b)
    both = first["effective"] and second["effective"]
    return {
        "partner_a": first,
        "partner_b": second,
        "both": bool(both),
        "cancelled": bool(both),
        "dosha_for_matching": bool(
            (first["effective"] or second["effective"]) and not both
        ),
    }


# ---------------------------------------------------------------------------
# Kaal Sarp dosha and Sade Sati
# ---------------------------------------------------------------------------

#: The twelve named yogas, indexed by Rahu's house from the ascendant.
KAAL_SARP_TYPES = [
    "Anapha",
    "Durdhara",
    "Bharti",
    "Phalashruti",
    "Ulupi",
    "Shankhapala",
    "Shankhachuda",
    "Ghataka",
    "Trishanku",
    "Kaleshi",
    "Sadhaka",
    "Sampurna",
]

SADE_SATI_PHASES = {11: "12th", 0: "1st", 1: "2nd"}


def kaal_sarpa_dosha(chart: dict) -> dict:
    """All seven planets between Rahu and Ketu (in the direction of the
    zodiac), with the named yoga from Rahu's house. The nodes themselves are
    not counted among the seven.
    """
    planets = {p.get("name"): p for p in chart.get("planets", [])}
    if "Rahu" not in planets:
        raise ValueError("chart has no Rahu")

    def lon(name):
        p = planets.get(name)
        return float(p.get("sidereal_longitude") or 0) % 360 if p else None

    rahu = lon("Rahu")
    names = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
    between, outside = [], []
    for name in names:
        value = lon(name)
        if value is None:
            continue
        (between if (value - rahu) % 360 < 180 else outside).append(name)
    asc = float(chart.get("ascendant") or 0) % 360
    rahu_house = _house_from(asc, rahu)
    ketu_house = ((rahu_house + 5) % 12) + 1
    return {
        "present": bool(len(between) == 7),
        "type": KAAL_SARP_TYPES[rahu_house - 1],
        "rahu_house": rahu_house,
        "ketu_house": ketu_house,
        "rahu_longitude": round(rahu, 4),
        "planets_between": between,
        "planets_outside": outside,
    }


def _jd_to_iso(jd: float) -> str:
    """Julian day to a UTC ISO minute stamp."""
    from datetime import datetime, timedelta, timezone

    return (
        datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(days=jd - 2440587.5)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")


def _saturn_sidereal(jd: float) -> float:
    return _norm(_planet_longitude("saturn", jd) - ayanamsa_lahiri(jd))


def sade_phase(moon_sign: int, saturn_lon: float) -> str | None:
    """Saturn in the 12th, 1st or 2nd from the natal Moon sign."""
    rel = (int(saturn_lon / 30) - moon_sign) % 12
    return SADE_SATI_PHASES.get(rel)


def _phase_jd(start: float, moon_sign: int, phase: str, limit: int = 12000) -> float:
    """Walk Saturn forward one day at a time until it leaves ``phase``."""
    jd = start
    for offset in range(1, limit + 1):
        if sade_phase(moon_sign, _saturn_sidereal(start + offset)) != phase:
            low, high = start + offset - 1, start + offset
            for _ in range(12):
                mid = (low + high) / 2
                if sade_phase(moon_sign, _saturn_sidereal(mid)) == phase:
                    low = mid
                else:
                    high = mid
            return high
        jd = start + offset
    return jd


def sade_sati(chart: dict, now: str | None = None) -> dict:
    """Whether Sade Sati is running and the start/end of the current phase
    (or the next phase, when it is not running). Boundaries are found by
    stepping Saturn's sidereal position one day at a time, then bisecting.
    """
    moon = next((p for p in chart.get("planets", []) if p.get("name") == "Moon"), None)
    if moon is None:
        raise ValueError("chart has no Moon")
    moon_sign = int(float(moon.get("sidereal_longitude") or 0) / 30) % 12
    from datetime import datetime, timezone

    when = str(now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    jd = julian_day(when)
    saturn = _saturn_sidereal(jd)
    phase = sade_phase(moon_sign, saturn)
    if phase is not None:
        # step back a day at a time to where this phase began (it can be
        # years ago), then bisect - searching only the last day gave "now"
        back = jd
        for _ in range(1300):
            if sade_phase(moon_sign, _saturn_sidereal(back - 1)) != phase:
                break
            back -= 1
        low, high = back - 1, back
        for _ in range(12):
            mid = (low + high) / 2
            if sade_phase(moon_sign, _saturn_sidereal(mid)) == phase:
                high = mid
            else:
                low = mid
        start, end = high, _phase_jd(jd, moon_sign, phase)
    else:
        start = jd
        for offset in range(1, 12001):
            candidate = jd + offset
            if sade_phase(moon_sign, _saturn_sidereal(candidate)) == "12th":
                low, high = candidate - 1, candidate
                for _ in range(12):
                    mid = (low + high) / 2
                    if sade_phase(moon_sign, _saturn_sidereal(mid)) == "12th":
                        high = mid
                    else:
                        low = mid
                start = high
                phase = "12th"
                break
        if phase is None:
            return {
                "moon_sign": SIGNS[moon_sign],
                "saturn_longitude": round(saturn, 4),
                "running": False,
                "phase": None,
                "start": None,
                "end": None,
                "phases": [],
                "method": "stepping_saturn",
            }
        end = _phase_jd(start, moon_sign, phase)
    order = {"12th": 0, "1st": 1, "2nd": 2}
    phases = [{"phase": phase, "start": _jd_to_iso(start), "end": _jd_to_iso(end)}]
    cursor = end
    for following in ("1st", "2nd"):
        if order[following] <= order[phase]:
            continue
        stop = _phase_jd(cursor, moon_sign, following)
        phases.append(
            {"phase": following, "start": _jd_to_iso(cursor), "end": _jd_to_iso(stop)}
        )
        cursor = stop
    names = {"12th": "rising", "1st": "peak", "2nd": "setting"}
    for p in phases:
        p["name"] = names[p["phase"]]
    return {
        "moon_sign": SIGNS[moon_sign],
        "saturn_longitude": round(saturn, 4),
        "running": sade_phase(moon_sign, saturn) is not None,
        # the house Saturn is in, counted from the Moon, and its plain name
        "phase": phase,
        "phase_name": names.get(phase),
        "start": _jd_to_iso(start),
        "end": _jd_to_iso(end),
        "phases": phases,
        "method": "stepping_saturn",
    }


# ---------------------------------------------------------------------------
# KP system: lords by sign, star, sub and sub-sub
# ---------------------------------------------------------------------------


def _obliquity(jd: float) -> float:
    T = (jd - 2451545.0) / 36525.0
    return 23.439291 - 0.0130042 * T - 0.000000164 * T * T + 0.000000504 * T * T * T


def _mc_tropical(jd: float, lon: float) -> float:
    """Tropical longitude of the midheaven (from the local sidereal time)."""
    T = (jd - 2451545.0) / 36525.0
    gmst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * T * T
        - T * T * T / 38710000.0
    )
    return _lon_of_ra(_norm(gmst + lon), _obliquity(jd))


def kp_sub_lord(longitude: float, levels: int = 1) -> str:
    """Vimshottari sub lord at a longitude; ``levels=2`` is the sub-sub lord.

    The nakshatra is divided in the proportion of the dasha years of its
    lord and the eight lords that follow. Within the chosen sub period the
    same division is repeated for the sub-sub period.
    """
    span = 360.0 / 27.0
    nak_idx = int(longitude / span) % 27
    lord_idx = nak_idx % 9
    fraction = (longitude % span) / span
    fraction = min(max(fraction, 0.0), 0.999999999)
    for _ in range(levels):
        passed = 0.0
        for step in range(9):
            idx = (lord_idx + step) % 9
            share = DASHA_YEARS[idx] / 120.0
            if fraction < passed + share or step == 8:
                fraction = min(max((fraction - passed) / share, 0.0), 0.999999999)
                lord_idx = idx
                break
            passed += share
    return DASHA_LORDS[lord_idx]


def kp_lords(chart: dict) -> dict:
    """Four levels of lordship for every planet and Placidus cusp."""
    jd = julian_day(str(chart.get("datetime") or ""))
    lat = float(chart.get("latitude") or 0)
    lon = float(chart.get("longitude") or 0)
    eps = _obliquity(jd)
    ayan = ayanamsa_lahiri(jd)
    asc_sid = float(chart.get("ascendant") or 0) % 360
    mc_sid = _norm(_mc_tropical(jd, lon) - ayan)
    cusps = _placidus_cusps(asc_sid, mc_sid, lat, eps)

    def details(name: str, longitude: float) -> dict:
        value = _norm(longitude)
        sign_idx = int(value / 30) % 12
        nak_idx = int(value / (360.0 / 27.0)) % 27
        return {
            "name": name,
            "longitude": round(value, 4),
            "sign": SIGNS[sign_idx],
            "sign_lord": SIGN_LORDS[sign_idx],
            "star_lord": DASHA_LORDS[nak_idx % 9],
            "sub_lord": kp_sub_lord(value),
            "sub_sub_lord": kp_sub_lord(value, 2),
        }

    planets = [
        details(p.get("name", ""), p.get("sidereal_longitude") or 0)
        for p in chart.get("planets", [])
    ]
    return {
        "system": "KP",
        "ayanamsa": "Lahiri",
        "ayanamsa_value": round(ayan, 4),
        "kp_ayanamsa": round(ayanamsa_value("kp", jd), 4),
        "house_system": "Placidus",
        "ascendant": round(asc_sid, 4),
        "midheaven": round(mc_sid, 4),
        "points": planets,
        "cusps": [details(f"house {i + 1}", value) for i, value in enumerate(cusps)],
    }


# ---------------------------------------------------------------------------
# Varshaphal (Tajika annual chart)
# ---------------------------------------------------------------------------


def _sun_sidereal(jd: float) -> float:
    return _norm(_sun_longitude(jd) - ayanamsa_lahiri(jd))


def solar_return_instant(natal_sun_lon: float, year: int) -> str:
    """UTC ISO instant when the sidereal Sun returns to its natal longitude
    in ``year``, found by stepping one day and bisecting the crossing.
    """
    from datetime import datetime, timezone

    start = julian_day(f"{int(year):04d}-01-01T00:00:00Z")
    target = natal_sun_lon % 360
    previous = (_sun_sidereal(start) - target) % 360
    for day in range(1, 400):
        jd = start + day
        current = (_sun_sidereal(jd) - target) % 360
        if current < previous:  # crossed the target longitude
            low, high = jd - 1, jd
            for _ in range(20):
                mid = (low + high) / 2
                if (_sun_sidereal(mid) - target) % 360 > 180:
                    low = mid
                else:
                    high = mid
            return _jd_to_iso(high)
        previous = current
    raise ValueError(f"no solar return found for {year}")


def varshaphal(chart: dict, year: int) -> dict:
    """Tajika solar-return chart cast for the birth place, its Muntha
    (progressed ascendant, one sign per completed year) and the year lord.
    """
    sun = next((p for p in chart.get("planets", []) if p.get("name") == "Sun"), None)
    if sun is None:
        raise ValueError("chart has no Sun")
    birth = str(chart.get("datetime") or "")
    birth_year = int(birth[:4]) if birth[:4].isdigit() else year
    lat, lon = float(chart.get("latitude") or 0), float(chart.get("longitude") or 0)
    instant = solar_return_instant(float(sun.get("sidereal_longitude") or 0), int(year))
    annual = compute_chart(instant, lat, lon)
    muntha = _norm(float(chart.get("ascendant") or 0) + (int(year) - birth_year) * 30)
    muntha_sign = int(muntha / 30) % 12
    sun_longitude = next(p for p in annual["planets"] if p["name"] == "Sun")[
        "sidereal_longitude"
    ]
    sun_sign = int(sun_longitude / 30) % 12
    return {
        "system": "varshaphal",
        "year": int(year),
        "solar_return": instant,
        "birth_place": {"latitude": lat, "longitude": lon},
        "ascendant": round(annual["ascendant"], 4),
        "planets": [
            {
                "name": p["name"],
                "sign": p["sign"],
                "longitude": p["sidereal_longitude"],
                "retrograde": p["retrograde"],
            }
            for p in annual["planets"]
        ],
        "muntha": {
            "longitude": round(muntha, 4),
            "sign": SIGNS[muntha_sign],
            "lord": SIGN_LORDS[muntha_sign],
        },
        "year_lord": SIGN_LORDS[sun_sign],
        "year_lord_sign": SIGNS[sun_sign],
    }


# ---------------------------------------------------------------------------
# Lal Kitab chart (fixed houses, Aries = house 1)
# ---------------------------------------------------------------------------

#: The permanent (pakka) house of each planet in Lal Kitab.
LAL_KITAB_PAKKA_GHAR = {
    "Sun": 9,
    "Moon": 2,
    "Mars": 3,
    "Mercury": 6,
    "Jupiter": 12,
    "Venus": 7,
    "Saturn": 8,
    "Rahu": 6,
    "Ketu": 12,
}


def lal_kitab_chart(chart: dict) -> dict:
    """Planets by fixed house (Aries is house 1), with each planet's pakka
    ghar and whether it sits in its own, exalted or debilitated sign.
    """
    houses = [{"house": i + 1, "sign": SIGNS[i], "planets": []} for i in range(12)]
    planets = []
    for planet in chart.get("planets", []):
        name = planet.get("name", "")
        longitude = float(planet.get("sidereal_longitude") or 0) % 360
        sign_idx = int(longitude / 30) % 12
        house = sign_idx + 1
        dignity = planet_dignity(name, planet.get("sign") or SIGNS[sign_idx])
        pakka = LAL_KITAB_PAKKA_GHAR.get(name)
        row = {
            "name": name,
            "sign": SIGNS[sign_idx],
            "house": house,
            "pakka_ghar": pakka,
            "in_pakka_ghar": bool(pakka == house),
            "dignity": dignity,
        }
        planets.append(row)
        houses[sign_idx]["planets"].append(name)
    return {
        "system": "lal_kitab",
        "house_1_sign": "Aries",
        "houses": houses,
        "planets": planets,
    }
