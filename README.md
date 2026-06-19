# Yotofy

[![CI](https://github.com/jstammers/yotofy/actions/workflows/ci.yml/badge.svg)](https://github.com/jstammers/yotofy/actions/workflows/ci.yml)
[![PyPI version](https://badge.fury.io/py/yotofy.svg)](https://badge.fury.io/py/yotofy)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/badge/type--checked-ty-blue?labelColor=orange)](https://github.com/astral-sh/ty)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/jstammers/yotofy/blob/main/LICENSE)

Export a Spotify playlist to your [Yoto](https://yotoplay.com) account as a Make Your Own (MYO) card — from the command line.

## How it works

1. Fetches track metadata from your Spotify playlist.
2. Downloads matching audio from YouTube Music via [spotDL](https://github.com/spotDL/spotify-downloader) (or uses a local folder of files you already own).
3. Uploads each track to Yoto's API, waits for transcoding, then creates a new MYO playlist in your Yoto library.

## Installation

Requires Python 3.12+.

```bash
pip install yotofy
```

Or with [uv](https://docs.astral.sh/uv/) (recommended):

```bash
uv tool install yotofy
```

## Setup

### 1. Create a Spotify app

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and log in.
2. Click **Create app** and fill in a name and description.
3. Under **Redirect URIs**, add exactly: `http://127.0.0.1:8080/callback`
4. Save and note your **Client ID** and **Client Secret** from the app settings page.

### 2. Create a Yoto developer app

1. Go to the [Yoto Developer Dashboard](https://dashboard.yoto.dev/) and sign in with your Yoto account.
2. Create a new application (Public Client type).
3. Under **Allowed Callback URLs**, add exactly: `http://127.0.0.1:8787/callback`
4. Note your **Client ID**.

> **Note:** No client secret is needed for the Yoto app — it uses OAuth2 with PKCE, which is designed for public clients.

### 3. Configure yotofy

Write credentials to the config file:

```bash
yotofy config set spotify.client_id     YOUR_SPOTIFY_CLIENT_ID
yotofy config set spotify.client_secret YOUR_SPOTIFY_CLIENT_SECRET
yotofy config set yoto.client_id        YOUR_YOTO_CLIENT_ID
```

Or open the config file directly in your `$EDITOR`:

```bash
yotofy config edit
```

The config file lives at the platform default location (shown by `yotofy status`), but you can override the path with `--config` or the `YOTOFY_CONFIG` environment variable.

#### Environment variables

Every config value can be set via an environment variable instead of the TOML file. Environment variables take priority over the file.

| Config key               | Environment variable            |
|--------------------------|---------------------------------|
| `spotify.client_id`      | `YOTOFY_SPOTIFY__CLIENT_ID`     |
| `spotify.client_secret`  | `YOTOFY_SPOTIFY__CLIENT_SECRET` |
| `yoto.client_id`         | `YOTOFY_YOTO__CLIENT_ID`        |

### 4. Log in to Yoto

```bash
yotofy login
```

This opens your browser to the Yoto login page. After you sign in, Yoto redirects back to a local server on port 8787 and your tokens are cached automatically. Keep the terminal open until the login completes.

## Usage

### Export a playlist

```bash
yotofy export "My Playlist"
```

Fetches the playlist from Spotify, downloads audio, and creates a new MYO playlist in your Yoto library. Progress is shown as each track uploads and transcodes.

#### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--source spotdl\|local` | `spotdl` | Audio backend. `spotdl` downloads from YouTube Music; `local` uses files you supply. |
| `--from-folder PATH` | — | Required when `--source local`. Path to a folder of audio files. |
| `--workdir PATH` | platform data dir | Where downloaded audio is saved. |
| `--dry-run` | off | List tracks without downloading or uploading. |
| `--config PATH` | platform default | Override the config file location. |

#### Dry run (preview without uploading)

```bash
yotofy export "My Playlist" --dry-run
```

#### Use local audio files

```bash
yotofy export "My Playlist" --source local --from-folder ./audio
```

Files are matched in alphabetical order. Track titles are taken from the filenames.

### Check status

```bash
yotofy status
```

Shows the config location, which credentials are set, and whether your Yoto token is valid.

### Manage config

```bash
# Show all config values (secrets masked)
yotofy config get

# Show one value
yotofy config get spotify.client_id

# Show a secret in plain text
yotofy config get spotify.client_secret --show-secrets

# Write a value
yotofy config set yoto.client_id abc123

# Open the config file in $EDITOR
yotofy config edit
```

## Development

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for package management

### Setup

```bash
git clone https://github.com/jstammers/yotofy.git
cd yotofy
make install
```

### Running Tests

```bash
make test

# With coverage
make test-cov

# Across all Python versions
make test-matrix
```

### Code Quality

```bash
# Run all checks (lint, format, type-check)
make verify

# Auto-fix lint and format issues
make fix
```

### Documentation

```bash
make docs-serve
```

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
