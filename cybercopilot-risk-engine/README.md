# CyberCoPilot — moteur de quantification des risques

Moteur Python Monte Carlo inspiré de FAIR, exprimant les pertes annuelles en MAD, avec une API FastAPI.

## Installation (Windows / PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Lancer l'API

```powershell
uvicorn risk_engine.api:app --reload
```

Documentation interactive : http://127.0.0.1:8000/docs

## Exemple d'appel

```powershell
curl.exe -X POST "http://127.0.0.1:8000/simulate" `
  -H "Content-Type: application/json" `
  --data-binary "@examples/scenario_ransomware.json"
```

L'entrée reprend les champs demandés. `seed` est optionnel et peut être ajouté au JSON pour rendre les résultats reproductibles.

## Utilisation comme librairie

```python
import json
from risk_engine import simulate_scenario

with open("examples/scenario_ransomware.json", encoding="utf-8") as f:
    result = simulate_scenario(json.load(f))
print(result)
```

## API

- `POST /simulate` : un scénario.
- `POST /simulate/batch` : `{ "scenarios": [ ... ] }`, agrégation annuelle des pertes des scénarios.

La réponse de `/simulate` respecte les clés demandées : `scenario_id`, `avant`, `apres`, `gain`, `courbe`. La courbe fournie correspond au scénario **avant mesure** ; les statistiques avant/après sont toutes deux présentes.

## Choix de modélisation

- **Fréquence** : le taux annuel est tiré indépendamment pour chaque année simulée selon une bêta-PERT, puis le nombre d'incidents est tiré selon une loi de Poisson conditionnelle à ce taux. Cela représente l'incertitude sur la fréquence moyenne et la variabilité annuelle du nombre d'événements.
- **Sévérité** : chaque incident reçoit une perte tirée d'une bêta-PERT indépendante. Le paramètre probable est le mode. Le paramètre lambda vaut 4, choix classique donnant davantage de poids à l'estimation la plus probable.
- **Agrégation annuelle** : les pertes de tous les incidents d'une année sont additionnées.
- **Mesure** : une réduction de fréquence multiplie les trois paramètres de fréquence par `1 - reduction_frequence`. Une réduction d'impact multiplie les trois paramètres de sévérité par `1 - reduction_impact`. Les réductions sont des fractions entre 0 et 1.
- **Reproductibilité** : `numpy.random.SeedSequence` sépare les flux aléatoires avant/après ; le même scénario et le même seed donnent la même réponse.

## Tests

```powershell
pytest -q
```

Les tests couvrent la reproductibilité, min=max, fréquence nulle, mesure à 100 % et validation des paramètres.

## Trois scénarios d'exemple

Voir `examples/scenarios.json` :
1. Rançongiciel sur le SI de production.
2. Indisponibilité du fournisseur cloud.
3. Exfiltration de données clients.

Les scénarios sont fictifs et leurs paramètres ne constituent pas des données statistiques réelles. Pour générer les résultats de démonstration, exécuter le script ci-dessous.

## Générer les résultats des trois exemples

```powershell
python -c "import json; from risk_engine import simulate_scenario; d=json.load(open('examples/scenarios.json',encoding='utf-8')); print(json.dumps([simulate_scenario(x) for x in d],ensure_ascii=False,indent=2))"
```

## Limites à présenter

- Les estimations min/probable/max sont des jugements d'experts : la qualité du résultat dépend de leur calibration.
- Le modèle suppose une fréquence conditionnellement Poisson et des sévérités indépendantes et identiquement distribuées.
- Il ne modélise pas explicitement les dépendances entre scénarios, les pertes extrêmes au-delà du maximum estimé, ni les évolutions temporelles.
- Les réductions de contrôle sont supposées constantes et certaines ; coût de la mesure, délai de déploiement et risque résiduel opérationnel ne sont pas intégrés.
- La courbe de dépassement est empirique et calculée sur les pertes annuelles simulées.

## Performance

L'implémentation vectorise les tirages : les sévérités sont générées en un seul tableau et agrégées par année avec `numpy.bincount`. La performance exacte dépend de la machine et du nombre total d'incidents simulés ; mesurer sur l'environnement cible avant la démo.
