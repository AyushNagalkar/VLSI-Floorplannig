from __future__ import annotations

import re

from src.models import VerilogSummary

MACRO_PATTERNS = [
    (r"\b(SRAM|sram|mem_|MEM_|ram_|RAM_)", "SRAM"),
    (r"\b(PLL|pll|clk_pll)", "PLL"),
    (r"\b(ROM|rom_)", "ROM"),
    (r"\b(DSP|dsp_|mult_|MULT_)", "DSP"),
    (r"\b(ADC|adc_|DAC|dac_)", "ANALOG"),
    (r"\b(pad_|PAD_|io_pad)", "IO_PAD"),
]

MODULE_RE = re.compile(r"^\s*module\s+(\w+)", re.MULTILINE)
ENDMODULE_RE = re.compile(r"^\s*endmodule\b", re.MULTILINE)
PORT_DIR_RE = re.compile(r"\b(input|output|inout)\b")
INSTANCE_RE = re.compile(
    r"^\s*(\w+)\s+(?:#\s*\([^)]*\)\s*)?(\w+)\s*(?:\([^)]*\))?\s*;",
    re.MULTILINE,
)
CELL_INSTANCE_RE = re.compile(
    r"^\s*(\w+)\s+(?:#\s*\([^)]*\)\s*)?(\w+)\s*\(",
    re.MULTILINE,
)


def _strip_comments(text: str) -> str:
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return text


def _find_top_module(text: str) -> str | None:
    modules = MODULE_RE.findall(text)
    if not modules:
        return None
    return modules[0]


def _count_ports(text: str) -> tuple[int, int, int]:
    inputs = len(re.findall(r"\binput\b", text))
    outputs = len(re.findall(r"\boutput\b", text))
    inouts = len(re.findall(r"\binout\b", text))
    return inputs, outputs, inouts


def _count_instances(text: str) -> int:
    instances = CELL_INSTANCE_RE.findall(text)
    filtered = [
        (cell, inst)
        for cell, inst in instances
        if cell not in {"module", "endmodule", "input", "output", "inout", "wire", "reg"}
    ]
    return len(filtered)


def _count_modules(text: str) -> int:
    return len(MODULE_RE.findall(text))


def _detect_macros(text: str) -> list[str]:
    found: list[str] = []
    for pattern, label in MACRO_PATTERNS:
        if re.search(pattern, text):
            if label not in found:
                found.append(label)
    return found


def _estimate_hierarchy_depth(text: str) -> int:
    depth = text.count("module ")
    return max(1, min(depth, 20))


def parse_verilog(content: str) -> VerilogSummary:
    cleaned = _strip_comments(content)
    top_module = _find_top_module(cleaned)
    in_ports, out_ports, inout_ports = _count_ports(cleaned)
    instance_count = _count_instances(cleaned)
    module_count = _count_modules(cleaned)

    if instance_count > 0:
        gate_count = instance_count
    else:
        gate_count = max(module_count * 50, in_ports + out_ports + inout_ports)

    return VerilogSummary(
        top_module=top_module,
        input_ports=in_ports,
        output_ports=out_ports,
        inout_ports=inout_ports,
        total_ports=in_ports + out_ports + inout_ports,
        instance_count=instance_count,
        module_count=module_count,
        estimated_gate_count=gate_count,
        macros=_detect_macros(cleaned),
        hierarchy_depth_hint=_estimate_hierarchy_depth(cleaned),
    )
