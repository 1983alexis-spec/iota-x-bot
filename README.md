# IOTA X Bot v2

Automatischer, ereignisbasierter IOTA-Bot für X.

## Funktionen
- liest den offiziellen IOTA-Blog per RSS
- liest offizielle IOTA-GitHub-Releases
- filtert relevante Adoption-/Technikmeldungen
- postet nur bei neuen relevanten Meldungen
- erklärt kurz, warum die Meldung relevant ist
- verlinkt die Originalquelle
- verhindert beim ersten Start eine Flut alter Meldungen
- Tageslimit und Mindestabstand zwischen Posts
- sicherer Testmodus mit `DRY_RUN=true`

## Railway-Variablen
Diese Werte bleiben ausschließlich in Railway:
- `X_API_KEY`
- `X_API_SECRET`
- `X_ACCESS_TOKEN`
- `X_ACCESS_TOKEN_SECRET`

Empfohlen:
- `DRY_RUN=true`
- `POLL_SECONDS=1200`
- `MAX_POSTS_PER_DAY=4`
- `MIN_POST_GAP_MINUTES=120`
- `POST_ON_FIRST_RUN=false`

Erst nach erfolgreichem Test `DRY_RUN=false` setzen.

## GitHub
Ersetze im bestehenden Repository:
- `bot.py`
- `requirements.txt`
- `Procfile`
- `README.md`

Optional hinzufügen:
- `.gitignore`
- `.env.example`

Niemals echte X-Schlüssel in GitHub hochladen.
