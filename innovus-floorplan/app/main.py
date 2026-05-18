from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from src.ai.factory import list_providers
from src.ml import xgb_bridge
from src.models import FloorplanParams, GenerateTclRequest, TechNode
from src.service import analyze_design, generate_tcl
from src.tech_loader import list_tech_nodes, load_tech_config


APP_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = APP_ROOT / "static"

app = FastAPI(title="Innovus Floorplan AI", version="1.0.0")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "xgb_ready": xgb_bridge.xgb_available(),
        "trained_designs": xgb_bridge.list_trained_designs(),
    }


@app.get("/api/tech-nodes")
def tech_nodes() -> dict:
    nodes = list_tech_nodes()
    return {
        "nodes": [
            {"id": node, "config": load_tech_config(node)}  # type: ignore[arg-type]
            for node in nodes
        ]
    }


@app.get("/api/providers")
def providers() -> dict:
    return {"providers": list_providers()}


@app.post("/api/analyze")
async def analyze(
    tech_node: TechNode = Form(...),
    provider: str | None = Form(None),
    verilog: UploadFile = File(...),
    sdc: UploadFile | None = File(None),
    user_overrides: str = Form("{}"),
) -> dict:
    try:
        overrides = json.loads(user_overrides) if user_overrides else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid user_overrides JSON: {exc}") from exc

    verilog_bytes = await verilog.read()
    try:
        verilog_text = verilog_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Verilog file must be UTF-8 text") from exc

    sdc_text = None
    if sdc and sdc.filename:
        sdc_bytes = await sdc.read()
        try:
            sdc_text = sdc_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="SDC file must be UTF-8 text") from exc

    try:
        result = analyze_design(
            verilog_text=verilog_text,
            sdc_text=sdc_text,
            tech_node=tech_node,
            provider_name=provider,
            user_overrides=overrides,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return result.model_dump()


@app.post("/api/generate-tcl")
def generate_tcl_endpoint(body: GenerateTclRequest) -> dict:
    try:
        scripts = generate_tcl(body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    return scripts.model_dump()


@app.get("/api/xgb/designs")
def xgb_trained_designs() -> dict:
    from src.ml import xgb_bridge

    return {
        "available": xgb_bridge.xgb_available(),
        "designs": xgb_bridge.list_trained_designs(),
    }


@app.post("/api/generate-tcl-from-form")
def generate_tcl_from_form(body: GenerateTclRequest) -> dict:
    scripts = generate_tcl(body)
    return scripts.model_dump()


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")


def main() -> None:
    import os

    import uvicorn

    port = int(os.environ.get("PORT", "8080"))
    reload = os.environ.get("RENDER") is None and os.environ.get("PORT") is None
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=reload)
