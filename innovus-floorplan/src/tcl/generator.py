from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.models import FloorplanParams, TclScriptSet


TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def generate_tcl_scripts(params: FloorplanParams) -> TclScriptSet:
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(default=False),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    context = params.model_dump()

    basic = env.get_template("basic.tcl.j2").render(**context)
    power = env.get_template("power.tcl.j2").render(**context)
    full = env.get_template("full.tcl.j2").render(**context)

    return TclScriptSet(basic=basic, power=power, full=full)
