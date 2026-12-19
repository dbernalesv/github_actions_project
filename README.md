# github_actions_project

Aplicación web pequeña con Flask, pruebas automatizadas y publicación de una imagen Docker mediante GitHub Actions.

## Ejecutar localmente

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
python app.py
```

La aplicación estará disponible en <http://127.0.0.1:8080/>. Los endpoints `/health` y `/version` muestran el estado y la versión de compilación. En local, la versión predeterminada es `dev`; la imagen publicada recibe el SHA del commit.

## Construir y ejecutar con Docker

```powershell
docker build -t github_actions_project:local .
docker run --rm -p 8080:8080 github_actions_project:local
```

## CI/CD

El workflow `CI/CD` llama los workflows reutilizables del repositorio público [`github_actions_templates`](https://github.com/dbernalesv/github_actions_templates), fijados a una revisión por SHA.

- En pull requests a `main`, ejecuta las pruebas Python.
- En pushes a `main` (incluido el merge del PR), construye y publica la imagen en Docker Hub con los tags `latest` y `sha-<commit>`.

La publicación recibe los repository secrets `DOCKERHUB_USERNAME` y `DOCKERHUB_TOKEN`. El workflow de pruebas no recibe secretos.

### Snyk Code en pull requests a develop

Al abrir o actualizar un PR desde una rama `feature/*` del mismo repositorio hacia `develop`, Snyk Code analiza el proyecto completo con el secreto `SNYK_TOKEN`.

En GitHub Actions, abre la ejecución de **Snyk Code** y consulta **Summary** para ver los totales por severidad y el detalle de los hallazgos. En **Artifacts**, descarga `snyk-code-pr-<número>` para obtener `snyk-code-report.pdf`.

El generador del reporte se obtiene de la última versión de `main` al comenzar cada ejecución. El Summary y el PDF indican el commit utilizado.

Los hallazgos altos, incluso los preexistentes, hacen fallar la comprobación después de publicar el reporte. Los medios y bajos se incluyen sin provocar un fallo. Si el análisis queda incompleto, la comprobación también falla.
