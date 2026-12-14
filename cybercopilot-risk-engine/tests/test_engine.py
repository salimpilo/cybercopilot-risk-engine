import pytest
from risk_engine.engine import simulate_scenario
from risk_engine.models import RiskScenario


def base(**overrides):
    data = {
        "scenario_id": "TEST", "nom": "Test",
        "frequence_annuelle": {"min": 0.1, "probable": 0.5, "max": 1.0},
        "perte_par_incident_mad": {"min": 100, "probable": 500, "max": 1000},
        "mesure": {"nom": "Mesure", "reduction_frequence": 0, "reduction_impact": 0.5},
        "iterations": 10000, "seuils_mad": [100, 500], "seed": 123
    }
    data.update(overrides)
    return data


def test_same_seed_is_reproducible():
    assert simulate_scenario(base()) == simulate_scenario(base())


def test_min_equals_max():
    result = simulate_scenario(base(
        frequence_annuelle={"min": 1, "probable": 1, "max": 1},
        perte_par_incident_mad={"min": 100, "probable": 100, "max": 100},
        mesure={"nom": "Aucune réduction", "reduction_frequence": 0, "reduction_impact": 0}
    ))
    assert result["avant"]["perte_moyenne"] == pytest.approx(100, abs=2)


def test_zero_frequency_means_zero_losses():
    result = simulate_scenario(base(
        frequence_annuelle={"min": 0, "probable": 0, "max": 0}
    ))
    assert result["avant"]["perte_moyenne"] == 0
    assert result["avant"]["p99"] == 0


def test_measure_at_100_percent_impact():
    result = simulate_scenario(base(
        mesure={"nom": "Suppression totale impact", "reduction_frequence": 0, "reduction_impact": 1}
    ))
    assert result["apres"]["perte_moyenne"] == 0
    assert result["apres"]["p90"] == 0


def test_invalid_triangular_parameters():
    with pytest.raises(ValueError):
        RiskScenario.model_validate(base(
            frequence_annuelle={"min": 2, "probable": 1, "max": 3}
        ))
