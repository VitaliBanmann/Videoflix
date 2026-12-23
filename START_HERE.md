# Videoflix starten

Die aktuelle Projekt- und API-Dokumentation steht in [README.md](README.md).
Die alten Phasen- und Startschritte wurden durch den jetzt fertigen lokalen
Entwicklungsstack ersetzt.

## Docker-Start unter Windows

Im Projektordner PowerShell öffnen und ausführen:

```powershell
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

In `.env` die Datenbank-, Admin- und SMTP-Zugangsdaten setzen. Eine bereits
vorhandene `.env` nicht überschreiben, sondern ergänzen. Danach:

```powershell
docker compose up -d --build
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Den zweiten Befehl in einem separaten Terminal ausführen.
Das Backend ist unter <http://127.0.0.1:8000/> und der Admin unter
<http://127.0.0.1:8000/admin/> erreichbar. Das Frontend läuft unter
<http://127.0.0.1:5500/>.
E-Mails werden über das in `.env` konfigurierte SMTP-Konto gesendet.

Uploads und erzeugte HLS-Dateien bleiben im Docker-Medienvolume und
werden nicht ins Git-Repository aufgenommen. Weitere Setup-Varianten,
Endpunkte und Einschränkungen stehen in der [README](README.md).
