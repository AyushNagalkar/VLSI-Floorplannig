# XGBoost floorplan predictor (AI_TCL)

Trains on `../AI_TCL/*/ *_ui_candidate_scores.csv` and predicts best `target_util`, `aspect_ratio`, and `effort` per known circuit.

## Train

```powershell
cd h:\VLSI\xgb-floorplan
pip install -r requirements.txt
python train.py
```

Outputs: `models/xgb_objective_pipeline.joblib`, `models/design_registry.json`

## Trained circuits (9)

barrel_shifter, divider, fifo, fifo_sync, fir_filter, i2c_controller, multiplier, spi_controller, uart

## Integration

`innovus-floorplan` uses hybrid analyze:

1. Verilog top module matched to registry → **XGBoost** params + **AI_TCL placement TCL** + **AI explanation**
2. No match → **full AI** (Gemini) prediction
