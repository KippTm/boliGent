from __future__ import annotations

import re

# Default "actual Copenhagen" postal codes: core København + Frederiksberg,
# excluding Brønshøj (2700), Vanløse (2720), and Greater Copenhagen suburbs.
DEFAULT_COPENHAGEN_POSTCODE_SPECS: list[str] = [
    "1000-1499",  # Indre By (København K)
    "1500-1799",  # Vesterbro (København V)
    "1800-2000",  # Frederiksberg C & Frederiksberg
    "2100",       # Østerbro (København Ø)
    "2150",       # Nordhavn
    "2200",       # Nørrebro (København N)
    "2300",       # Amager / København S / Ørestad / Islands Brygge
    "2400",       # Nordvest (København NV)
    "2450",       # Sydhavn (København SV)
    "2500",       # Valby
]

# Best-effort district/city name -> representative Danish postal code for sources
# that show neighborhood names instead of 4-digit postal codes on search cards.
DISTRICT_TO_POSTCODE: dict[str, int] = {
    # Core Copenhagen + Frederiksberg
    "indre by": 1000,
    "københavn k": 1000,
    "koebenhavn k": 1000,
    "christianshavn": 1400,
    "vesterbro": 1500,
    "københavn v": 1500,
    "koebenhavn v": 1500,
    "frederiksberg c": 1800,
    "frederiksberg": 2000,
    "østerbro": 2100,
    "oesterbro": 2100,
    "københavn ø": 2100,
    "koebenhavn oe": 2100,
    "nordhavn": 2150,
    "nørrebro": 2200,
    "noerrebro": 2200,
    "københavn n": 2200,
    "koebenhavn n": 2200,
    "amager": 2300,
    "amagerbro": 2300,
    "sundby": 2300,
    "ørestad": 2300,
    "oerestad": 2300,
    "islands brygge": 2300,
    "københavn s": 2300,
    "koebenhavn s": 2300,
    "nordvest": 2400,
    "bispebjerg": 2400,
    "københavn nv": 2400,
    "koebenhavn nv": 2400,
    "sydhavn": 2450,
    "sydhavnen": 2450,
    "tegnholmen": 2450,
    "teglholmen": 2450,
    "sluseholmen": 2450,
    "københavn sv": 2450,
    "koebenhavn sv": 2450,
    "valby": 2500,
    # Outer København & Greater Copenhagen (explicitly mapped so they get excluded accurately)
    "glostrup": 2600,
    "brøndby": 2605,
    "rødovre": 2610,
    "albertslund": 2620,
    "vallensbæk": 2625,
    "taastrup": 2630,
    "ishøj": 2635,
    "hedehusene": 2640,
    "hvidovre": 2650,
    "brøndby strand": 2660,
    "greve": 2670,
    "solrød strand": 2680,
    "karlslunde": 2690,
    "brønshøj": 2700,
    "broenshoej": 2700,
    "husum": 2700,
    "tingbjerg": 2700,
    "vanløse": 2720,
    "vanloese": 2720,
    "herlev": 2730,
    "skovlunde": 2740,
    "ballerup": 2750,
    "måløv": 2760,
    "smørum": 2765,
    "kastrup": 2770,
    "dragør": 2791,
    "kongens lyngby": 2800,
    "lyngby": 2800,
    "gentofte": 2820,
    "virum": 2830,
    "holte": 2840,
    "nærum": 2850,
    "søborg": 2860,
    "dyssegård": 2870,
    "bagsværd": 2880,
    "hellerup": 2900,
    "charlottenlund": 2920,
    "klampenborg": 2930,
    "vedbæk": 2950,
    "rungsted kyst": 2960,
    "hørsholm": 2970,
    "kokkedal": 2980,
    "nivå": 2990,
}

_POSTCODE_RE = re.compile(r"\b([1-9]\d{3})\b")


def parse_postcode_specs(specs: list[int | str]) -> set[int]:
    """Expand a list of postcodes and 'start-end' ranges into a set of ints."""
    result: set[int] = set()
    for raw in specs:
        text = str(raw).strip()
        if not text:
            continue
        if "-" in text:
            parts = text.split("-", 1)
            try:
                start = int(parts[0].strip())
                end = int(parts[1].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid postal code range: {raw!r}") from exc
            if start > end or start < 1000 or end > 9999:
                raise ValueError(
                    f"Postal code range must be valid 4-digit Danish postcodes (1000-9999): {raw!r}"
                )
            result.update(range(start, end + 1))
        else:
            try:
                code = int(text)
            except ValueError as exc:
                raise ValueError(f"Invalid postal code: {raw!r}") from exc
            if code < 1000 or code > 9999:
                raise ValueError(f"Postal code must be between 1000 and 9999: {raw!r}")
            result.add(code)
    return result


def extract_postcode(text: str | None) -> int | None:
    """Extract a 4-digit Danish postal code from text, falling back to district name."""
    if not text:
        return None
    match = _POSTCODE_RE.search(text)
    if match:
        code = int(match.group(1))
        if 1000 <= code <= 9999:
            return code
    return infer_postcode_from_district(text)


def infer_postcode_from_district(text: str | None) -> int | None:
    """Infer a representative postal code from a Copenhagen/Greater CPH district name."""
    if not text:
        return None
    lower = text.lower()
    # Match longest district names first (e.g., 'frederiksberg c' before 'frederiksberg')
    for name in sorted(DISTRICT_TO_POSTCODE, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lower):
            return DISTRICT_TO_POSTCODE[name]
    return None
