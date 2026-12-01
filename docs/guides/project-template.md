# Project template

## Download with the CLI

Install the Uptimely CLI first by following the
[CLI setup guide](cli-setup.md). The example command downloads the project
template for the installed CLI version.

From outside an existing example project, download the template into a new
directory:

```sh
mkdir pump-analytics
cd pump-analytics
uptimely example
```

## Download with Python

Alternatively, use Python's standard library to download the latest stable
template. Run this from the directory where you want `pump-analytics/`
created. The destination must not already exist.

```python
# script

from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile


archive_url = "https://uptimely.ai/core/example.zip"
destination = Path("pump-analytics")
request = Request(
    archive_url,
    headers={"User-Agent": "uptimely-core-template-downloader/1.0"},
)

with urlopen(request, timeout=30) as response:
    archive_data = BytesIO(response.read())

destination.mkdir(exist_ok=False)
with ZipFile(archive_data) as archive:
    archive.extractall(destination)
```

## Development environment

### Local setup

Initialize the project with uv:

```sh
source code/init.sh
```

### Dev Container

Alternatively, the environment can be established to an isolated Dev Container. Install Docker and the VS Code Dev Containers extension, then open the `code/` folder in VS Code and
select **Dev Containers: Reopen in Container** from the Command Palette.

The container runs the same setup script automatically. Run the
commands below in its terminal. Explorer port 8001 is forwarded to your host.

## Verify setup

Run commands from the example project root. In the Dev Container, its virtual
environment is already on `PATH`:

```sh
uptimely build
uptimely run
```

For local setup, select the environment synced from `code/pyproject.toml`:

```sh
uv run --project code uptimely build
uv run --project code uptimely run
```
