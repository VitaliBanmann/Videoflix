# Lokales Setup

Diese Anleitung beschreibt den aktuellen Entwicklungsstand. Für Anforderungen,
API-Endpunkte, Video-Uploads und Einschränkungen siehe [README.md](README.md).

## Option 1: Gesamten Stack mit Docker Compose starten

Voraussetzung ist Docker Desktop mit Docker Compose. Im Projektordner:

```powershell
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Falls `frontend/` bereits vorhanden ist, den Klonschritt überspringen.
Falls `.env` bereits vorhanden ist, diese nicht überschreiben, sondern ihre
Werte ergänzen. Insbesondere müssen `DB_HOST=db`, `REDIS_HOST=redis`,
eigene Datenbank- und Admin-Zugangsdaten sowie SMTP-Zugangsdaten gesetzt sein.
`EMAIL_BACKEND` muss für den tatsächlichen Versand auf
`django.core.mail.backends.smtp.EmailBackend` stehen.
`FRONTEND_URL` muss auf die erreichbare Frontend-Adresse zeigen.

```powershell
docker compose up -d --build
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Der zweite Befehl läuft in einem separaten Terminal. Compose startet PostgreSQL,
Redis, Django, den RQ-Worker und Nginx. Datenbankmigrationen und das
Administratorkonto werden beim Backendstart erstellt. Das Backend ist unter
<http://127.0.0.1:8000/> und das Frontend unter <http://127.0.0.1:5500/>
erreichbar. Es wird kein lokales Testpostfach gestartet.

Das offizielle Setup verwendet andere Medien-Volumes und möglicherweise eine
andere PostgreSQL-Version als das bisherige Setup. Bestehende Daten vor einem
Wechsel sichern und nicht durch Löschen von Volumes zurücksetzen.

## Option 2: Django auf dem Host starten

Diese Variante setzt eine lokale PostgreSQL-Datenbank `videoflix_db` voraus.
Redis und PostgreSQL müssen für diese Variante vom Host aus erreichbar sein.
Abhängigkeiten installieren und `.env` anhand von `.env.example`
konfigurieren:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Für den Hostbetrieb in `.env` `DB_HOST=localhost` und `REDIS_HOST=localhost`
setzen. Anschließend:

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Für die HLS-Verarbeitung in einem zweiten Terminal:

```powershell
.\venv\Scripts\python.exe manage.py rqworker default
```

FFmpeg und FFprobe müssen lokal installiert und über `PATH` oder `FFMPEG_PATH`
und `FFPROBE_PATH` erreichbar sein. Neue Originaldateien werden nach dem
Speichern im Admin zur Verarbeitung eingereiht.

## Projektchecks

```powershell
.\venv\Scripts\python.exe -m flake8 accounts videos videoflix_backend
.\venv\Scripts\python.exe -m black --check accounts videos videoflix_backend
.\venv\Scripts\python.exe -m pytest --cov=accounts --cov=videos --cov-fail-under=80
```

Der Compose-Stack ist für lokale Entwicklung und Lernzwecke vorgesehen, nicht
für den öffentlichen Produktivbetrieb. Die Datenschutzerklärung ist noch nicht
veröffentlichungsreif, da Hosting- und Verarbeitungsangaben offen sind.
