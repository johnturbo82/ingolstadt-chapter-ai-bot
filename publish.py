#!/usr/bin/env python3
"""Prüft einen von Claude erzeugten Beitrag (JSON) und veröffentlicht ihn via WordPress REST API.

Aufruf:
    python3 publish.py post.json          # Beitrag prüfen und an WordPress senden
    python3 publish.py post.json --dry-run  # nur prüfen, nichts senden
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

WP_URL = os.environ.get("WP_URL", "https://www.ingolstadt-chapter.de/wp-json/wp/v2/posts")
WP_USER = os.environ.get("WP_USER")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD")
ALLOWED_STATUS = {"publish", "draft", "skip"}


def extract_valid_json(raw: str) -> dict:
    # Fall 1: Datei ist bereits valides JSON.
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Fall 2: JSON in ```json ... ```-Codeblock extrahieren.
    match = re.search(r"```json\s*(.*?)```", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Fall 3: Alles zwischen erster { und letzter } extrahieren.
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            pass

    raise ValueError("Die Eingabe enthält kein valides JSON.")


def validate_post(post: dict) -> dict:
    status = post.get("status")
    if status not in ALLOWED_STATUS:
        raise ValueError(f"Ungültiger status: {status!r} (erlaubt: {', '.join(sorted(ALLOWED_STATUS))}).")
    if status == "skip":
        return post

    missing_fields = [field for field in ("title", "content") if not post.get(field)]
    if missing_fields:
        raise ValueError("Es fehlen erforderliche Felder: " + ", ".join(missing_fields))

    content = post["content"]
    if "<!-- wp:" not in content:
        raise ValueError("Der Content enthält kein Gutenberg-Block-Markup.")
    if "<!--more-->" not in content:
        block_end = re.search(r"<!--\s*/wp:[^>]+-->", content)
        if block_end is None:
            raise ValueError("Kein abgeschlossener Gutenberg-Block für den More-Tag gefunden.")
        insert_at = block_end.end()
        post["content"] = content[:insert_at] + "\n<!--more-->\n" + content[insert_at:]
    return post


def publish(post: dict) -> None:
    if not WP_USER or not WP_APP_PASSWORD:
        raise RuntimeError("WP_USER und WP_APP_PASSWORD müssen als Umgebungsvariablen gesetzt sein.")

    payload = {key: post[key] for key in ("title", "content", "status", "slug") if post.get(key)}
    token = base64.b64encode(f"{WP_USER}:{WP_APP_PASSWORD}".encode()).decode()
    request = urllib.request.Request(
        WP_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "ingolstadt-chapter-bot",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"WordPress antwortete mit HTTP {exc.code}: {detail}") from exc
    print(f"Beitrag gesendet ({payload['status']}): {body.get('link', WP_URL)}")


def main() -> int:
    args = [arg for arg in sys.argv[1:] if arg != "--dry-run"]
    dry_run = "--dry-run" in sys.argv[1:]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2

    raw = Path(args[0]).read_text(encoding="utf-8")
    try:
        post = validate_post(extract_valid_json(raw))
    except ValueError as exc:
        print(f"Fehler: {exc} Beitrag wurde nicht gesendet.", file=sys.stderr)
        return 1

    if post["status"] == "skip":
        print(f"Kein Beitrag erstellt: {post.get('reason', 'Kein geeignetes Thema gefunden.')}")
        return 0

    if dry_run:
        print(f"OK (dry-run): '{post['title']}' mit status={post['status']} wäre gesendet worden.")
        return 0

    try:
        publish(post)
    except RuntimeError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
