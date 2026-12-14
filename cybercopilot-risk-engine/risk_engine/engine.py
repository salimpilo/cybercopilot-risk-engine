
import numpy as np
from typing import Iterable
from .models import RiskScenario, TriangularPert


def _pert_sample(
    spec: TriangularPert,
    size: int,
    rng: np.random.Generator
) -> np.ndarray:
    """Echantillonnage Beta-PERT classique avec lambda = 4."""

    lo = spec.min
    mode = spec.probable
    hi = spec.max

    if lo == hi:
        return np.full(size, lo, dtype=float)

    alpha = 1.0 + 4.0 * (mode - lo) / (hi - lo)
    beta = 1.0 + 4.0 * (hi - mode) / (hi - lo)

    return lo + rng.beta(alpha, beta, size=size) * (hi - lo)


def _simulate_losses(
    frequency: TriangularPert,
    severity: TriangularPert,
    iterations: int,
    rng: np.random.Generator
) -> np.ndarray:
    """Simulation des pertes annuelles."""

    rates = _pert_sample(frequency, iterations, rng)

    counts = rng.poisson(rates)

    total_incidents = int(counts.sum())

    annual_losses = np.zeros(iterations, dtype=float)

    if total_incidents > 0:

        year_indexes = np.repeat(
            np.arange(iterations),
            counts
        )

        incident_losses = _pert_sample(
            severity,
            total_incidents,
            rng
        )

        annual_losses = np.bincount(
            year_indexes,
            weights=incident_losses,
            minlength=iterations
        ).astype(float)

    return annual_losses


def _stats(
    losses: np.ndarray,
    thresholds: Iterable[float]
) -> dict:
    """Calcul des statistiques financières."""

    return {
        "perte_moyenne": float(np.mean(losses)),

        "p50": float(np.percentile(losses, 50)),

        "p90": float(np.percentile(losses, 90)),

        "p99": float(np.percentile(losses, 99)),

        "proba_depassement": {
            str(t): float(np.mean(losses > t))
            for t in thresholds
        }
    }


def _scaled(
    spec: TriangularPert,
    factor: float
) -> TriangularPert:
    """Réduction de fréquence ou impact."""

    return TriangularPert(
        min=spec.min * factor,
        probable=spec.probable * factor,
        max=spec.max * factor
    )


def _exceedance_curve(
    losses: np.ndarray,
    points: int = 101
) -> list:
    """Courbe de probabilité de dépassement."""

    x = np.unique(
        np.quantile(
            losses,
            np.linspace(0, 1, points)
        )
    )

    return [
        {
            "perte": float(value),
            "probabilite_depassement": float(
                np.mean(losses > value)
            )
        }
        for value in x
    ]


def simulate_scenario(
    scenario: RiskScenario | dict
) -> dict:
    """Simulation d'un scénario avant et après mesure."""

    if isinstance(scenario, dict):
        scenario = RiskScenario.model_validate(scenario)

    seed_sequence = np.random.SeedSequence(scenario.seed)

    before_seed, after_seed = seed_sequence.spawn(2)

    before_rng = np.random.default_rng(before_seed)
    after_rng = np.random.default_rng(after_seed)

    # Simulation AVANT mesure
    before = _simulate_losses(
        scenario.frequence_annuelle,
        scenario.perte_par_incident_mad,
        scenario.iterations,
        before_rng
    )

    measure = scenario.mesure

    # Simulation APRES mesure
    if measure is None:

        after = before.copy()

    else:

        frequency_after = _scaled(
            scenario.frequence_annuelle,
            1.0 - measure.reduction_frequence
        )

        severity_after = _scaled(
            scenario.perte_par_incident_mad,
            1.0 - measure.reduction_impact
        )

        after = _simulate_losses(
            frequency_after,
            severity_after,
            scenario.iterations,
            after_rng
        )

    before_stats = _stats(
        before,
        scenario.seuils_mad
    )

    after_stats = _stats(
        after,
        scenario.seuils_mad
    )

    return {
        "scenario_id": scenario.scenario_id,

        "avant": before_stats,

        "apres": after_stats,

        "gain": {
            "perte_moyenne":
                before_stats["perte_moyenne"]
                - after_stats["perte_moyenne"],

            "p90":
                before_stats["p90"]
                - after_stats["p90"]
        },

        "courbe": _exceedance_curve(before)
    }


def simulate_batch(
    scenarios: list[RiskScenario | dict]
) -> dict:
    """Agrégation de plusieurs scénarios."""

    parsed = [
        s if isinstance(s, RiskScenario)
        else RiskScenario.model_validate(s)
        for s in scenarios
    ]

    if not parsed:
        raise ValueError(
            "La liste des scénarios ne peut pas être vide."
        )

    iterations = parsed[0].iterations

    if any(s.iterations != iterations for s in parsed):
        raise ValueError(
            "Tous les scénarios doivent avoir le même nombre "
            "d'itérations."
        )

    root_seed = parsed[0].seed

    children = np.random.SeedSequence(
        root_seed
    ).spawn(len(parsed))

    before_total = np.zeros(iterations)
    after_total = np.zeros(iterations)

    thresholds = sorted({
        t
        for s in parsed
        for t in s.seuils_mad
    })

    for scenario, child in zip(parsed, children):

        before_seed, after_seed = child.spawn(2)

        before_rng = np.random.default_rng(before_seed)
        after_rng = np.random.default_rng(after_seed)

        # Avant mesure
        before = _simulate_losses(
            scenario.frequence_annuelle,
            scenario.perte_par_incident_mad,
            iterations,
            before_rng
        )

        before_total += before

        # Après mesure
        if scenario.mesure is None:

            after_total += before

        else:

            frequency_after = _scaled(
                scenario.frequence_annuelle,
                1 - scenario.mesure.reduction_frequence
            )

            severity_after = _scaled(
                scenario.perte_par_incident_mad,
                1 - scenario.mesure.reduction_impact
            )

            after = _simulate_losses(
                frequency_after,
                severity_after,
                iterations,
                after_rng
            )

            after_total += after

    before_stats = _stats(
        before_total,
        thresholds
    )

    after_stats = _stats(
        after_total,
        thresholds
    )

    return {
        "scenario_id": "GLOBAL",

        "avant": before_stats,

        "apres": after_stats,

        "gain": {
            "perte_moyenne":
                before_stats["perte_moyenne"]
                - after_stats["perte_moyenne"],

            "p90":
                before_stats["p90"]
                - after_stats["p90"]
        },

        "courbe": _exceedance_curve(before_total)
    }
