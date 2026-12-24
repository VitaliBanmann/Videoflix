# Videoflix Backend

Videoflix ist eine Videoplattform mit Benutzerkonten und Video-Streaming.
Dieses Repository enthält das Backend mit einer REST-API für die
Authentifizierung, die Videoverwaltung und die Wiedergabe über HLS.

Das [Frontend](https://github.com/Developer-Akademie-Backendkurs/project.Videoflix)
ist ein separates Projekt und wird für den lokalen Start zusätzlich geklont.

## Funktionen

- Registrierung mit E-Mail-Aktivierung und Passwort-Reset
- Anmeldung mit JWTs in HttpOnly-Cookies
- Videoverwaltung über den Django-Admin
- Automatische Umwandlung hochgeladener Videos in 480p, 720p und 1080p
- Geschützte Video- und HLS-Endpunkte für angemeldete Benutzer

## Technologien

Das Backend verwendet Python, Django und Django REST Framework. PostgreSQL
speichert die Daten, Redis dient als Cache und Warteschlange. Django RQ
verarbeitet die Videoaufträge im Hintergrund; FFmpeg erstellt die
HLS-Dateien.

## Lokal starten

Voraussetzungen sind Git, Docker Desktop mit Docker Compose und Python zum
lokalen Bereitstellen des separaten Frontends.

```bash
git clone https://github.com/VitaliBanmann/Videoflix.git
cd Videoflix
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix.git frontend
cp -n .env.example .env
```

In `.env` mindestens `SECRET_KEY`, `DB_PASSWORD`, die `DJANGO_SUPERUSER_*`-
Werte und die SMTP-Einstellungen ersetzen. Danach den Backend-Stack und in
einem zweiten Terminal das Frontend starten:

```bash
docker compose up -d --build
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Die Compose-Datei, das Backend-Dockerfile und das Startskript entsprechen
dem [vorgegebenen Setup](https://github.com/Developer-Akademie-Backendkurs/material.videoflix-docker-files).
Docker startet PostgreSQL, Redis, Django, den RQ-Worker und Nginx.
Migrationen und die Erstellung des Administratorkontos erfolgen beim Start.
Die Nginx-Konfiguration stellt nur Thumbnails direkt bereit; Videos bleiben
über die geschützte API erreichbar.

| Dienst | Adresse |
| --- | --- |
| Frontend | http://127.0.0.1:5500/ |
| Django-Admin | http://127.0.0.1:8000/admin/ |
| API | http://127.0.0.1:8000/api/ |

Der Stack lässt sich mit `docker compose stop` anhalten.
Die Datenbank und hochgeladene Dateien bleiben in Docker-Volumes erhalten.
Beim Wechsel vom bisherigen Setup werden bestehende Docker-Volumes nicht
automatisch migriert. Vorhandene Daten sichern und die PostgreSQL-Version
prüfen; Volumes nicht löschen, wenn die Daten noch benötigt werden.

### Registrierung und E-Mails

Nach der Registrierung muss das Konto über den Aktivierungslink bestätigt
werden. Aktivierungs- und Passwort-Reset-Mails werden an die angegebene
Adresse gesendet, sofern ein funktionierendes SMTP-Konto konfiguriert ist.

Für den Versand über ein eigenes SMTP-Konto in `.env` `EMAIL_BACKEND` auf
`django.core.mail.backends.smtp.EmailBackend` setzen sowie `EMAIL_HOST`,
`EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` und `DEFAULT_FROM_EMAIL`
anpassen. Für STARTTLS auf Port 587 `EMAIL_USE_TLS=True` setzen; für implizites
TLS auf Port 465 stattdessen `EMAIL_USE_SSL=True`. TLS und SSL dürfen nicht
gleichzeitig aktiviert sein.
Docker Compose übernimmt diese Werte für das Backend und den Worker. Ohne
gültige SMTP-Angaben ist kein E-Mail-Versand möglich. `.env` enthält
Zugangsdaten und darf nicht veröffentlicht werden. Für den produktiven
Aktivierungslink außerdem `FRONTEND_URL` auf die öffentlich erreichbare
Frontend-Adresse setzen.

### Videos hinzufügen

Im Repository sind keine Videos enthalten. Nach dem ersten Start ist der
Videokatalog daher leer. Testvideos können im Adminbereich hinzugefügt werden:

1. Unter **Genres** ein Genre anlegen.
2. Unter **Videos** Titel, Beschreibung, Genre, Thumbnail und
   Originaldatei (`mp4`, `mkv`, `avi` oder `mov`) eintragen.
3. Das Video speichern. Der Worker ermittelt die Dauer und erstellt die drei
   HLS-Auflösungen im Hintergrund. Nach erfolgreicher Verarbeitung erscheint
   es automatisch im Katalog, sofern **Is published** aktiviert ist.
   Die Option kann beim Speichern oder nachträglich deaktiviert werden.

Der Access-Token ist standardmäßig 60 Minuten gültig; danach ist eine erneute
Anmeldung erforderlich, sofern das Frontend den Token nicht erneuert. Die
Laufzeit kann über `SIMPLE_JWT_ACCESS_TOKEN_LIFETIME` angepasst werden. Ein
bereits in `.env` gesetzter Wert überschreibt den Standardwert.

Die Videodateien und erzeugten HLS-Dateien bleiben im Docker-Medienvolume
und werden nicht in Git gespeichert. Bitte nur Videos verwenden, für die die
nötigen Rechte vorliegen.

## API

Die API ist lokal unter `http://127.0.0.1:8000/api/` erreichbar.

| Methode | Endpunkt | Funktion |
| --- | --- | --- |
| POST | `/api/register/` | Konto registrieren |
| GET | `/api/activate/<uid>/<token>/` | Konto aktivieren |
| POST | `/api/login/` | Anmelden |
| POST | `/api/logout/` | Abmelden |
| POST | `/api/token/refresh/` | Access-Token erneuern |
| POST | `/api/password_reset/` | Passwort-Reset anfordern |
| POST | `/api/password_confirm/<uid>/<token>/` | Passwort ändern |
| GET | `/api/video/` | Veröffentlichte Videos abrufen |
| GET | `/api/video/<movie_id>/<resolution>/index.m3u8` | HLS-Playlist abrufen |
| GET | `/api/video/<movie_id>/<resolution>/<segment>.ts` | HLS-Segment abrufen |

Für die Registrierung werden `email`, `password`, `confirmed_password` und
`privacy_policy` benötigt. Bei der Anmeldung werden Access- und
Refresh-Token als HttpOnly-Cookies gesetzt. Die Video-Endpunkte sind nur
für angemeldete Benutzer zugänglich.

## Tests

Für die Tests auf dem Host werden Python 3.13 oder neuer, PostgreSQL, Redis
und FFmpeg benötigt. Die Einstellungen können über eine `.env`-Datei auf
Grundlage von `.env.example` angepasst werden.

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python -m pytest
```

Weitere Hinweise zum Start ohne Docker stehen in
[SETUP_ANLEITUNG.md](SETUP_ANLEITUNG.md).

## Hinweise

- Das Original-Frontend enthält einen JavaScript-Fehler beim Passwort-Reset
  und aktiviert den Registrierungsbutton bereits bei leerem Formular.
- Die verpflichtende Datenschutz-Zustimmung ist ein zusätzliches
  Registrierungsfeld gegenüber dem Beispiel in der Endpunktbeschreibung.
- Bei einer bereits registrierten E-Mail-Adresse wird ein entsprechender
  Hinweis angezeigt. Damit lässt sich feststellen, ob eine Adresse
  registriert ist; das weicht von einer neutralen Fehlermeldung ab.
- Die Docker-Konfiguration ist für die lokale Entwicklung gedacht und nicht
  für einen öffentlichen Produktivbetrieb eingerichtet.

## Lizenz

Der Backend-Code steht unter der [MIT-Lizenz](LICENSE). Das separat
bereitgestellte Frontend und seine Assets unterliegen der Developer-Akademie-
Lernlizenz.

Entwickelt im Rahmen des Weiterbildungsprogramms der Developer Akademie GmbH.
