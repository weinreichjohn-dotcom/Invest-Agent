# Investeringsagent (paper trading)

Simpel, sikker startramme for en aktie/ETF-agent mod Alpacas **paper**-konto.

## Opsætning
1. Opret gratis paper-konto på alpaca.markets og generer API-nøgler.
2. `cp .env.example .env` og indsæt nøglerne.
3. `pip install -r requirements.txt`
4. `pytest` – kør risikotestene.
5. `python -m agent.main --dry-run` – beregn og log uden at sende ordrer.
6. `python -m agent.main` – send ordrer til paper-kontoen (kør 1x dagligt via cron).

## Struktur
- `agent/strategy.py` – beslutningslogik (udskift med din egen)
- `agent/risk.py` – hårde grænser, strategien kan ikke omgå dem
- `agent/broker.py` – al kommunikation med Alpaca
- `agent/main.py` – én handelscyklus + logning til `logs/decisions.jsonl`
- `agent/config.py` – universe og risikogrænser

## Regler
- Live-handel er bevidst slået fra i koden.
- Kør paper i mindst 2-3 måneder og sammenlign med SPY før du overvejer andet.
