# Videoflix starten

Die aktuelle Projekt- und API-Dokumentation steht in [README.md](README.md).
Die alten Phasen- und Startschritte wurden durch den jetzt fertigen lokalen
Entwicklungsstack ersetzt.

## Docker-Start unter Windows

Im Projektordner PowerShell öffnen und ausführen:

```powershell
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix frontend
docker compose --profile frontend up -d --build
docker compose exec backend python manage.py createsuperuser
```

Das Backend ist unter <http://127.0.0.1:8000/> und der Admin unter
<http://127.0.0.1:8000/admin/> erreichbar. Das Frontend läuft unter
<http://127.0.0.1:5500/>.
E-Mails landen beim Docker-Start im lokalen Testpostfach
<http://127.0.0.1:8025/> und werden nicht extern zugestellt.

Uploads und erzeugte HLS-Dateien bleiben im Docker-Medienvolume und
werden nicht ins Git-Repository aufgenommen. Weitere Setup-Varianten,
Endpunkte und Einschränkungen stehen in der [README](README.md).
