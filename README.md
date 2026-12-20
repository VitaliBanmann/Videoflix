# Videoflix Backend

Django REST Framework Backend für Videoflix Streaming-Plattform.

## Repositories

- Backend: https://github.com/VitaliBanmann/Videoflix
- Frontend (separate project): https://github.com/Developer-Akademie-Backendkurs/project.Videoflix

Das Frontend ist ein separates Vanilla-JavaScript-Projekt. Die API-Basis-URL
ist `http://127.0.0.1:8000/api/`. Der lokale Quellcode liegt in `frontend/`,
wird aber nicht in dieses Backend-Repository übernommen.

Für die Abgabe wird das Original-Frontend separat geklont. Die lokal
vorgenommenen Korrekturen am Registrierungsbutton und an der Passwortprüfung
sind darin **nicht** enthalten; diese beiden Abweichungen des Originals sind
bei der Bewertung zu berücksichtigen.

Das Frontend und seine UI-Assets unterliegen der Developer-Akademie-Lernlizenz und sind nicht durch die Backend-Lizenz abgedeckt. Bei einer zulässigen Portfolio-Veröffentlichung ist die vorgeschriebene Attribution aufzunehmen:

> Entwickelt im Rahmen des Weiterbildungsprogramms der Developer Akademie GmbH.

## 📋 Anforderungen

- Für den empfohlenen Start: Docker Desktop mit Docker Compose und Git.
- Für den alternativen Host-Start: Python 3.13+, PostgreSQL 14+, Redis 7+
  und FFmpeg.

## 🚀 Setup & Installation

### Vollständiger lokaler Stack mit Docker Compose (empfohlen)

Zuerst das Frontend separat im Backend-Projektordner klonen, sofern
`frontend/` noch nicht vorhanden ist:

```bash
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix frontend
docker compose --profile frontend up -d --build
docker compose exec backend python manage.py createsuperuser
```

Der Stack startet PostgreSQL, Redis, Django, den Worker, das lokale
Mailpit-Testpostfach und das separate Frontend. Migrationen laufen beim
Backend-Start automatisch.
Eine `.env` oder lokal installierte Python- und Datenbankumgebung ist für
diesen Start nicht erforderlich. PostgreSQL ist am Host auf Port 5433
erreichbar. Die Host-Ports und Containernamen sind bei Bedarf über
Umgebungsvariablen anpassbar.

- Frontend: http://127.0.0.1:5500/
- Admin: http://127.0.0.1:8000/admin/
- Testpostfach: http://127.0.0.1:8025/

Aktivierungs- und Passwort-Reset-Mails erscheinen im Testpostfach. Mailpit
versendet **keine echten E-Mails**. Nur Testdaten verwenden; jeder mit lokalem
Zugang zum Postfach kann die enthaltenen Links sehen. Ohne das Profil
`frontend` startet Compose nur das Backend und seine Dienste; alternativ kann
das Frontend mit Live Server gestartet werden.

### Alternative: Django direkt auf dem Host starten

Diese Variante setzt lokalen PostgreSQL auf Port 5432 voraus. Datenbank
`videoflix_db` anlegen; Redis kann lokal laufen oder mit
`docker compose up -d redis` gestartet werden. Unter Windows:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# .env auf die lokale Datenbank und Redis einstellen
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Für die Video-Konvertierung zusätzlich in einem zweiten Terminal starten:

```powershell
.\venv\Scripts\python.exe manage.py rqworker default
```

Beim Speichern einer neuen oder geänderten Originalvideodatei im Adminbereich wird die HLS-Konvertierung automatisch eingereiht. FFmpeg erstellt 480p-, 720p- und 1080p-Varianten unter `MEDIA_ROOT/hls/`; die Auflösungen werden erst nach erfolgreicher Erstellung aller Varianten als bereit markiert.
Unter Windows verwendet Django RQ automatisch einen Worker ohne Unix-`fork`; er verarbeitet Aufträge nacheinander direkt im Worker-Prozess. Auf Plattformen mit `fork` bleibt der normale RQ-Worker aktiv.
Im Development-Modus (`DEBUG=True`) stellt Django Dateien aus `MEDIA_ROOT` auch unter `MEDIA_URL` bereit. Für Produktionsbetrieb sollten Mediendateien stattdessen über den Webserver oder Storage ausgeliefert werden.

## 🧑‍💼 Admin-Interface
- URL: http://localhost:8000/admin/
- Credentials: Siehe `createsuperuser` Output

## 🎬 Beispielvideos und Upload

Das Projekt enthält keine Film-Bibliothek und lädt keine Videos automatisch herunter. Drei Testvideos wurden lokal verarbeitet, sind aber durch `.gitignore` und `.dockerignore` vom Repository und Docker-Build ausgeschlossen. Für weitere Testinhalte eignen sich offen lizenzierte Filme, zum Beispiel [Big Buck Bunny bei Blender Video](https://video.blender.org/w/pAQiVCgv2CsLg79KKXUoMw); Blender kennzeichnet den Film mit einer Creative-Commons-Attribution-Lizenz. Lizenz- und Attributionsbedingungen vor der Verwendung auf der Quellseite prüfen. Für echte Kataloginhalte nur selbst erstellte oder ausdrücklich lizenzierte Videos verwenden.

1. Im Admin zuerst ein `Genre` anlegen.
2. Unter `Videos` Titel, Beschreibung, Genre, Thumbnail, Dauer in Sekunden und Originaldatei (`mp4`, `mkv`, `avi` oder `mov`) eintragen.
3. Video zunächst unveröffentlicht speichern. Der RQ-Worker erzeugt anschließend die HLS-Auflösungen.
4. Erst veröffentlichen, wenn alle drei Auflösungen als bereit angezeigt werden.

## 📁 Projektstruktur

```
videoflix_backend/
├── videoflix_backend/      # Projekt-Konfiguration
│   ├── settings.py         # Django Settings
│   ├── urls.py             # URL Router
│   └── wsgi.py
├── accounts/               # Authentifizierung & User Management
│   ├── models.py           # CustomUser Model
│   ├── serializers.py      # DRF Serializers
│   └── views.py            # API Views
├── videos/                 # Video Management & Streaming
│   ├── models.py           # Video, Genre, VideoResolution Models
│   ├── serializers.py      # DRF Serializers
│   └── views.py            # API Views
├── manage.py
├── requirements.txt
├── .env                    # Environment Variables
├── .env.example
└── docker-compose.yml      # PostgreSQL + Redis
```

## 🔑 API Endpoints

### Authentifizierung
- `POST /api/register/` - Registrierung mit `email`, `password`, `confirmed_password`, `privacy_policy`
- `GET /api/activate/<uid>/<token>/` - E-Mail bestätigen
- `POST /api/login/` - Login; Access- und Refresh-JWT werden als HttpOnly-Cookies gesetzt
- `POST /api/logout/` - Refresh-Token widerrufen und Auth-Cookies löschen
- `POST /api/token/refresh/` - Cookies verwenden, um JWT-Cookies zu erneuern
- `POST /api/password_reset/` - Passwort-Reset-Mail anfordern
- `POST /api/password_confirm/<uid>/<token>/` - Passwort mit `new_password` und `confirm_password` ändern

Im Docker-Stack werden E-Mails im lokalen Mailpit-Testpostfach angezeigt. Bei
direktem Host-Start wird standardmäßig das Konsolen-Backend verwendet. Die
Links führen standardmäßig auf `http://127.0.0.1:5500`; `FRONTEND_URL` kann in
`.env` angepasst werden.

Die Datenschutz-Zustimmung ist serverseitig verpflichtend; das Beispiel für
die Registrierung in der Endpunkt-PDF enthält dieses zusätzliche Feld nicht.
Aus Sicherheitsgründen werden JWTs nur in HttpOnly-Cookies und nicht als
Response-Body zurückgegeben.
Bei einer bereits verwendeten E-Mail-Adresse nennt die Registrierung den
Grund und verweist auf Aktivierung, Login und Passwort-Reset. Dies erleichtert
die Bedienung, weicht aber von der Forderung nach einer neutralen Fehlermeldung
ab und ermöglicht die Feststellung, ob eine Adresse registriert ist.

### Videos
- `GET /api/video/` - authentifizierte, nach `created_at` absteigend sortierte Videoliste (unpaginiert)
- `GET /api/video/<movie_id>/<resolution>/index.m3u8` - authentifiziertes HLS-Manifest (`application/vnd.apple.mpegurl`)
- `GET /api/video/<movie_id>/<resolution>/<segment>.ts` - authentifiziertes HLS-Segment (`video/MP2T`)

Die Videoliste enthält `id`, `created_at`, `title`, `description`, `thumbnail_url` und `category`. `category` wird aus dem Genre-Namen gebildet. Nicht veröffentlichte Videos und nicht fertige Auflösungen werden nicht ausgeliefert. HLS-Dateien müssen relativ zu `MEDIA_ROOT` im `VideoResolution.file_path` referenziert werden.

### Rechtliche Informationen

Datenschutzerklärung und Impressum sind statische Frontend-Seiten unter `frontend/pages/privacy/` und `frontend/pages/imprint/`. Dafür sind in der Endpunktdokumentation keine Backend-API-Routen definiert.

## 🧪 Testing

```bash
# Alle Tests ausführen
python -m pytest

# Mit Coverage-Floor wie in CI
python -m pytest --cov=accounts --cov=videos --cov-report=term-missing --cov-fail-under=80

# Formatierung und Stil prüfen
python -m black --check accounts videos videoflix_backend
python -m flake8 accounts videos videoflix_backend
```

## 📦 Deployment-Status

Der vorhandene Docker-Compose-Stack ist für lokale Entwicklung und Lernzwecke
gedacht, nicht für einen öffentlichen Produktivbetrieb. Er verwendet
Development-Einstellungen (`DEBUG=True`, Mailpit-Testpostfach und lokale
Mediendateien); `docker-compose.prod.yml` ist nicht vorhanden.

Vor einem öffentlichen Deployment müssen unter anderem Geheimnisse sicher gesetzt, `DEBUG=False`, `ALLOWED_HOSTS`, HTTPS und sichere Cookies konfiguriert sowie E-Mail-, Medien-, Backup- und Datenschutzkonzepte festgelegt werden.

## 🔒 Sicherheit

Wichtige Sicherheitsmaßnahmen:

- [ ] `DEBUG = False` in Production
- [ ] `SECRET_KEY` ändern in Production
- [ ] `ALLOWED_HOSTS` konfigurieren
- [ ] HTTPS/SSL aktivieren
- [ ] CORS nur für Frontend-Domain erlauben
- [ ] JWT `AUTH_COOKIE_SECURE = True` in Production
- [ ] Database Backups regelmäßig erstellen

## 🐛 Troubleshooting

### PostgreSQL Verbindungsfehler
```bash
# Compose-Service-Logs prüfen
docker compose logs postgres

# Container neu starten
docker compose restart postgres
```

### Redis Verbindungsfehler
```bash
# Redis Verbindung testen
redis-cli ping
# Sollte PONG zurückgeben
```

### Migrationen fehlgeschlagen
```bash
# Backend-Logs prüfen und Migrationen anzeigen
docker compose logs backend
docker compose exec backend python manage.py showmigrations
```

## 📚 Weitere Ressourcen

- [Django Documentation](https://docs.djangoproject.com/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [djangorestframework-simplejwt](https://github.com/jpadilla/django-rest-framework-simplejwt)
- [PostgreSQL Dokumentation](https://www.postgresql.org/docs/)
- [Redis Dokumentation](https://redis.io/documentation)

## 📝 Lizenz

Der Backend-Code in diesem Repository ist unter der MIT-Lizenz aus `LICENSE` verfügbar. Das separat bezogene Frontend und seine Assets unterliegen der Developer-Akademie-Lernlizenz; deren Bedingungen und Attribution sind zusätzlich einzuhalten.
