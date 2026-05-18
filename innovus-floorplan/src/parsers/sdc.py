from __future__ import annotations

import re

from src.models import ClockInfo, SdcSummary

CREATE_CLOCK_RE = re.compile(
    r"create_clock\s+(?:-name\s+(\S+)\s+)?(?:-period\s+([\d.]+))?",
    re.IGNORECASE,
)
CREATE_CLOCK_NAME_PERIOD_RE = re.compile(
    r"create_clock\s+-name\s+(\S+)\s+-period\s+([\d.]+)",
    re.IGNORECASE,
)
CREATE_CLOCK_PERIOD_NAME_RE = re.compile(
    r"create_clock\s+-period\s+([\d.]+)\s+-name\s+(\S+)",
    re.IGNORECASE,
)
INPUT_DELAY_RE = re.compile(r"set_input_delay\b", re.IGNORECASE)
OUTPUT_DELAY_RE = re.compile(r"set_output_delay\b", re.IGNORECASE)
MULTICYCLE_RE = re.compile(r"set_multicycle_path\b", re.IGNORECASE)
OPCOND_RE = re.compile(r"set_operating_conditions\s+(-?\S+)", re.IGNORECASE)


def _strip_comments(text: str) -> str:
    text = re.sub(r"#[^\n]*", "", text)
    return text


def _parse_clocks(text: str) -> list[ClockInfo]:
    clocks: list[ClockInfo] = []

    for match in CREATE_CLOCK_NAME_PERIOD_RE.finditer(text):
        name, period = match.group(1), float(match.group(2))
        freq = 1000.0 / period if period > 0 else None
        clocks.append(ClockInfo(name=name, period_ns=period, frequency_mhz=freq))

    for match in CREATE_CLOCK_PERIOD_NAME_RE.finditer(text):
        period, name = float(match.group(1)), match.group(2)
        freq = 1000.0 / period if period > 0 else None
        clocks.append(ClockInfo(name=name, period_ns=period, frequency_mhz=freq))

    for match in CREATE_CLOCK_RE.finditer(text):
        name = match.group(1) or "clk"
        period_str = match.group(2)
        if period_str is None:
            continue
        period = float(period_str)
        freq = 1000.0 / period if period > 0 else None
        entry = ClockInfo(name=name, period_ns=period, frequency_mhz=freq)
        if not any(c.name == entry.name and c.period_ns == entry.period_ns for c in clocks):
            clocks.append(entry)

    return clocks


def parse_sdc(content: str | None) -> SdcSummary:
    if not content or not content.strip():
        return SdcSummary(has_sdc=False)

    cleaned = _strip_comments(content)
    clocks = _parse_clocks(cleaned)
    max_mhz = max((c.frequency_mhz for c in clocks if c.frequency_mhz), default=None)
    operating = OPCOND_RE.findall(cleaned)

    return SdcSummary(
        clocks=clocks,
        max_clock_mhz=max_mhz,
        input_delay_count=len(INPUT_DELAY_RE.findall(cleaned)),
        output_delay_count=len(OUTPUT_DELAY_RE.findall(cleaned)),
        multicycle_path_count=len(MULTICYCLE_RE.findall(cleaned)),
        operating_conditions=operating,
        has_sdc=True,
    )
