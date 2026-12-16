# Ingolstadt Chapter AI Bot

Schreibt einmal pro Woche einen Beitrag für https://www.ingolstadt-chapter.de und veröffentlicht ihn über die WordPress REST API.

## Ablauf

Der Bot läuft als **Claude Code Cloud Scheduled Task** jeden Sonntag um 07:00 (Europe/Berlin):

1. Claude liest [`SKILL.md`](SKILL.md), recherchiert die Quellen (Events, News, Sitemap) und schreibt das Ergebnis als JSON nach `post.json`.
2. `python3 publish.py post.json` prüft das JSON (Status, Gutenberg-Blöcke, More-Tag) und sendet den Beitrag an WordPress. Bei `"status": "skip"` wird nichts gesendet.

## Konfiguration

Folgende Umgebungsvariablen müssen in der Cloud-Umgebung (claude.ai/code → Environment) gesetzt sein:

| Variable | Beschreibung |
| --- | --- |
| `WP_USER` | WordPress-User (z. B. `ai_bot`, Rolle mindestens Autor) |
| `WP_APP_PASSWORD` | WordPress Application Password dieses Users |
| `WP_URL` | optional, Standard: `https://www.ingolstadt-chapter.de/wp-json/wp/v2/posts` |

Die Umgebung braucht Netzwerkzugriff auf `www.ingolstadt-chapter.de` (und für die Recherche auf `harley-davidson.com` u. ä.).

## Lokal testen

```bash
set -a; source .env; set +a
python3 publish.py post.json --dry-run
```
