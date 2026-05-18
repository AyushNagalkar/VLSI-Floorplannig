# VLSI Floorplan AI

Innovus floorplan assistant: Verilog/SDC analysis, XGBoost (trained on AI_TCL circuits), Gemini recommendations, TCL generation.

## Run locally

```bash
cd innovus-floorplan
pip install -r requirements.txt
copy ..\.env.example .env   # add GEMINI_API_KEY
python run.py
```

Open http://localhost:8080

## Retrain XGBoost

```bash
cd xgb-floorplan
pip install -r requirements.txt
python train.py
```

Requires `AI_TCL/` dataset in repo root.

## Deploy free (Render + GitHub)

1. Push this repo to GitHub.
2. [Render](https://render.com) → **New Web Service** → connect `AyushNagalkar/VLSI-Floorplannig`.
3. Render reads `render.yaml` automatically.
4. Set **Environment** → `GEMINI_API_KEY` = your key.
5. Deploy.

## Structure

- `innovus-floorplan/` — FastAPI app + UI
- `xgb-floorplan/` — XGBoost training & models
- `AI_TCL/` — training datasets & reference TCL
