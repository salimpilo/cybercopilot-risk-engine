from typing import Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class TriangularPert(BaseModel):
    min: float = Field(ge=0)
    probable: float = Field(ge=0)
    max: float = Field(ge=0)

    @model_validator(mode="after")
    def valid_order(self):
        if not self.min <= self.probable <= self.max:
            raise ValueError("Il faut respecter min <= probable <= max.")
        return self


class Measure(BaseModel):
    nom: str
    reduction_frequence: float = Field(default=0.0, ge=0, le=1)
    reduction_impact: float = Field(default=0.0, ge=0, le=1)


class RiskScenario(BaseModel):
    scenario_id: str
    nom: str
    frequence_annuelle: TriangularPert
    perte_par_incident_mad: TriangularPert
    mesure: Optional[Measure] = None
    iterations: int = Field(default=10_000, ge=1, le=2_000_000)
    seuils_mad: List[float] = Field(default_factory=list)
    seed: Optional[int] = None

    @model_validator(mode="after")
    def valid_thresholds(self):
        if any(x < 0 for x in self.seuils_mad):
            raise ValueError("Les seuils doivent être positifs ou nuls.")
        return self
