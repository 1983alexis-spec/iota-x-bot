# IOTA X Bot v3.0

Der Bot überwacht offizielle IOTA-Quellen, erkennt neue Meldungen, lässt daraus
einen eigenständigen sachlichen X-Post formulieren, verhindert Doppelposts und
kann anschließend automatisch posten.

## Schutzmechanismen
- Nur offizielle IOTA-Quellen
- Keine automatischen Likes, Follows, Replies oder DMs
- Kein Anlage-Hype oder Kursversprechen
- Tageslimit und Mindestabstand zwischen Posts
- Erster Start markiert alte Meldungen nur als gesehen
- DRY_RUN=true veröffentlicht nichts
- X-Authentifizierung wird beim Start geprüft

## Railway Variables
X_API_KEY
X_API_SECRET
X_ACCESS_TOKEN
X_ACCESS_TOKEN_SECRET
OPENAI_API_KEY
OPENAI_MODEL=gpt-5.6-luna
DRY_RUN=true
CHECK_INTERVAL_SECONDS=900
MAX_POSTS_PER_DAY=5
MIN_POST_GAP_SECONDS=1800
STATE_DB=/data/iota_bot.db

## Railway Volume
Beim worker ein persistentes Volume nach /data mounten.

## Ersttest
1. DRY_RUN=true
2. Deployen
3. Logs prüfen
4. Erst wenn Auth und Feeds sauber laufen: DRY_RUN=false
