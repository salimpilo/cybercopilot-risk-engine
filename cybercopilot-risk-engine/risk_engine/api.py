from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from .models import RiskScenario
from .engine import simulate_scenario, simulate_batch

app = FastAPI(
    title="CyberCoPilot Risk Engine",
    description="Simulation quantitative des risques cyber en MAD (Monte Carlo / FAIR-inspired).",
    version="1.0.0",
)


class BatchRequest(BaseModel):
    scenarios: List[RiskScenario]


@app.post("/simulate")
def simulate(payload: RiskScenario):
    try:
        return simulate_scenario(payload)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/simulate/batch")
def simulate_many(payload: BatchRequest):
    try:
        return simulate_batch(payload.scenarios)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))
