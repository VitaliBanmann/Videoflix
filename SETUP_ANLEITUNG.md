# Lokales Setup

Diese Anleitung beschreibt den aktuellen Entwicklungsstand. Für Anforderungen,
API-Endpunkte, Video-Uploads und Einschränkungen siehe [README.md](README.md).

## Option 1: Gesamten Stack mit Docker Compose starten

Voraussetzung ist Docker Desktop mit Docker Compose. Im Projektordner:

```powershell
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix frontend
docker compose --profile frontend up -d --build
docker compose exec backend python manage.py createsuperuser
```

Falls `frontend/` bereits vorhanden ist, den Klonschritt überspringen.
Compose startet PostgreSQL, Redis, Django, den RQ-Worker, Mailpit und das
Frontend. Datenbankmigrationen werden beim Backendstart angewendet. Das Backend
ist unter <http://127.0.0.1:8000/> und das Frontend unter
<http://127.0.0.1:5500/> erreichbar.
Das lokale Testpostfach ist unter <http://127.0.0.1:8025/> erreichbar;
es versendet keine E-Mails ins Internet.
Für echte Bestätigungs- und Passwort-Reset-Mails `.env.example` nach `.env`
kopieren, die SMTP-Zugangsdaten sowie `DEFAULT_FROM_EMAIL` eintragen und den
Stack neu starten. `FRONTEND_URL` muss auf die erreichbare Frontend-Adresse
zeigen. Ohne eigene SMTP-Konfiguration verwendet Compose Mailpit.

## Option 2: Django auf dem Host starten

Diese Variante setzt eine lokale PostgreSQL-Datenbank `videoflix_db` voraus.
Redis kann lokal laufen oder über `docker compose up -d redis` gestartet
werden. Abhängigkeiten installieren und `.env` anhand von `.env.example`
konfigurieren:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Für die HLS-Verarbeitung in einem zweiten Terminal:

```powershell
.\venv\Scripts\python.exe manage.py rqworker default
```

FFmpeg muss lokal installiert und über `PATH` oder `FFMPEG_PATH` erreichbar
sein. Neue Originaldateien werden nach dem Speichern im Admin zur Verarbeitung
eingereiht.

## Projektchecks

```powershell
.\venv\Scripts\python.exe -m flake8 accounts videos videoflix_backend
.\venv\Scripts\python.exe -m black --check accounts videos videoflix_backend
.\venv\Scripts\python.exe -m pytest --cov=accounts --cov=videos --cov-fail-under=80
```

Der Compose-Stack ist für lokale Entwicklung und Lernzwecke vorgesehen, nicht
für den öffentlichen Produktivbetrieb. Die Datenschutzerklärung ist noch nicht
veröffentlichungsreif, da Hosting- und Verarbeitungsangaben offen sind.
