"""Settings loaded from a TOML config file with env-var overrides."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from platformdirs import user_config_dir, user_data_dir
from pydantic import SecretStr
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource


def _default_config_path() -> Path:
    return Path(user_config_dir("yotofy")) / "config.toml"


def _default_data_dir() -> Path:
    return Path(user_data_dir("yotofy"))


class _TomlDictSource(PydanticBaseSettingsSource):
    """Lowest-priority source: values read from a pre-loaded TOML dict."""

    def __init__(self, settings_cls: type[BaseSettings], data: dict[str, Any]) -> None:
        super().__init__(settings_cls)
        self._data = data

    def get_field_value(self, field: Any, field_name: Any) -> Any:  # type: ignore[override]  # noqa: ARG002
        return self._data.get(field), field, False

    def __call__(self) -> dict[str, Any]:
        return self._data


class _EnvFirstMixin(BaseSettings):
    """Mixin that puts env vars ahead of init kwargs in priority."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],  # noqa: ARG003
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,  # noqa: ARG003
        file_secret_settings: PydanticBaseSettingsSource,  # noqa: ARG003
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (env_settings, init_settings)


class SpotifySettings(_EnvFirstMixin):
    client_id: str = ""
    client_secret: SecretStr = SecretStr("")

    model_config = {"env_prefix": "YOTOFY_SPOTIFY__"}  # type: ignore[assignment]


class YotoSettings(_EnvFirstMixin):
    client_id: str = ""

    model_config = {"env_prefix": "YOTOFY_YOTO__"}  # type: ignore[assignment]


class Settings(BaseSettings):
    spotify: SpotifySettings = SpotifySettings()
    yoto: YotoSettings = YotoSettings()
    data_dir: Path = _default_data_dir()

    model_config = {  # type: ignore[assignment]
        "env_prefix": "YOTOFY_",
        "env_nested_delimiter": "__",
    }

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],  # noqa: ARG003
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,  # noqa: ARG003
        file_secret_settings: PydanticBaseSettingsSource,  # noqa: ARG003
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Priority: init > env > (toml injected at load time via init)
        return (init_settings, env_settings)

    @classmethod
    def load(cls, config_path: Path | None = None) -> Settings:
        """Load settings from TOML (lowest priority) then env overrides (higher)."""
        path = config_path or _default_config_path()
        toml_data = _load_toml(path) if path.exists() else {}

        # Build a flat nested dict for pydantic-settings to consume.
        # We construct spotify/yoto sub-settings from TOML first, then let
        # env vars override by creating the top-level Settings directly.
        spotify_data = toml_data.get("spotify", {})
        yoto_data = toml_data.get("yoto", {})

        # Sub-settings: TOML values as defaults, env vars at higher priority.
        spotify = SpotifySettings(**spotify_data)
        yoto = YotoSettings(**yoto_data)

        return cls(spotify=spotify, yoto=yoto)

    @property
    def token_cache_path(self) -> Path:
        return self.data_dir / "tokens.json"


KNOWN_KEYS: dict[str, tuple[str, str]] = {
    "spotify.client_id": ("spotify", "client_id"),
    "spotify.client_secret": ("spotify", "client_secret"),
    "yoto.client_id": ("yoto", "client_id"),
}

_SECRET_KEYS = {"spotify.client_secret"}


def get_default_config_path() -> Path:
    return _default_config_path()


def get_config_value(path: Path, key: str) -> str | None:
    """Return the raw string value for *key* from the TOML file, or None if unset."""
    if key not in KNOWN_KEYS:
        raise ValueError(
            f"Unknown config key '{key}'. Known keys: {', '.join(KNOWN_KEYS)}"
        )
    section, field = KNOWN_KEYS[key]
    data = _load_toml(path) if path.exists() else {}
    return data.get(section, {}).get(field)


def set_config_value(path: Path, key: str, value: str) -> None:
    """Write *value* for *key* into the TOML file at *path*, creating it if needed."""
    if key not in KNOWN_KEYS:
        raise ValueError(
            f"Unknown config key '{key}'. Known keys: {', '.join(KNOWN_KEYS)}"
        )
    section, field = KNOWN_KEYS[key]
    data = _load_toml(path) if path.exists() else {}
    data.setdefault(section, {})[field] = value
    _write_toml(path, data)


def _load_toml(path: Path) -> dict[str, Any]:
    try:
        import tomllib  # Python 3.11+
    except ImportError:
        import tomli as tomllib  # type: ignore

    with path.open("rb") as f:
        return tomllib.load(f)


def _write_toml(path: Path, data: dict[str, Any]) -> None:
    import tomli_w

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(tomli_w.dumps(data).encode())
