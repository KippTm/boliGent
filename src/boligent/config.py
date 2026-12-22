from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from boligent.postcodes import DEFAULT_COPENHAGEN_POSTCODE_SPECS, parse_postcode_specs

ALL_SOURCE_NAMES = ("boligportal", "heimstaden", "balder", "kereby", "edc", "lejebolig")


class SearchConfig(BaseModel):
    max_price_dkk: int = Field(
        default=12000,
        ge=500,
        description="Maximum total monthly cost in DKK (rent + aconto).",
    )
    assumed_aconto_when_missing_dkk: int = Field(
        default=0,
        ge=0,
        description=(
            "Optional buffer added when a site does not publish aconto on search cards. "
            "Set to 0 to avoid hiding listings with unlisted aconto."
        ),
    )
    min_sqm: float = Field(default=50.0, ge=0)
    max_sqm: float | None = Field(default=None, ge=1)
    min_rooms: float | None = Field(default=None, ge=1)
    max_rooms: float | None = Field(default=None, ge=1)
    postal_codes: list[int | str] = Field(
        default_factory=lambda: list(DEFAULT_COPENHAGEN_POSTCODE_SPECS)
    )
    include_unknown_postcode: bool = Field(
        default=False,
        description="Keep listings whose postal code/district cannot be determined.",
    )
    exclude_rooms: bool = Field(default=True, description="Exclude single rooms (værelser).")
    exclude_swaps: bool = Field(default=True, description="Exclude apartment swaps (byttebolig).")
    exclude_student_housing: bool = Field(
        default=True, description="Exclude student-only housing (ungdomsbolig)."
    )
    min_rental_months: int | None = Field(
        default=12,
        ge=1,
        description="Exclude fixed-term sublets shorter than this many months (unlimited leases always pass).",
    )
    unlimited_only: bool = Field(
        default=False,
        description="If true, only include listings marked as unlimited lease (ubegrænset).",
    )
    pets_allowed: bool | None = Field(
        default=None, description="Set true to require pets allowed (only filters when site publishes it unless strict_amenities is true)."
    )
    balcony: bool | None = Field(default=None)
    elevator: bool | None = Field(default=None)
    strict_amenities: bool = Field(
        default=False,
        description="If true, drop listings when a requested amenity (pets/balcony/elevator) is unknown.",
    )
    exclude_keywords: list[str] = Field(
        default_factory=lambda: ["byttebolig", "bytte", "ungdomsbolig", "studiebolig", "værelse"],
        description="Case-insensitive keywords in title/address that reject a listing.",
    )

    @field_validator("postal_codes")
    @classmethod
    def _validate_postcodes(cls, value: list[int | str]) -> list[int | str]:
        codes = parse_postcode_specs(value)
        if not codes:
            raise ValueError("postal_codes must contain at least one valid postal code or range.")
        return value

    @model_validator(mode="after")
    def _validate_bounds(self) -> "SearchConfig":
        if self.max_sqm is not None and self.max_sqm < self.min_sqm:
            raise ValueError("max_sqm must be greater than or equal to min_sqm.")
        if (
            self.min_rooms is not None
            and self.max_rooms is not None
            and self.max_rooms < self.min_rooms
        ):
            raise ValueError("max_rooms must be greater than or equal to min_rooms.")
        return self

    def resolved_postcodes(self) -> set[int]:
        return parse_postcode_specs(self.postal_codes)


class ScheduleConfig(BaseModel):
    poll_interval_seconds: int = Field(
        default=300,
        ge=30,
        description="How often `boligent watch` checks for new listings (default 300s = 5 min).",
    )
    jitter_percent: int = Field(
        default=15,
        ge=0,
        le=50,
        description="Random +/- jitter applied to poll interval to avoid metronomic bot traffic.",
    )


class SourcesConfig(BaseModel):
    enabled: list[Literal["boligportal", "heimstaden", "balder", "kereby", "edc", "lejebolig"]] = Field(
        default_factory=lambda: list(ALL_SOURCE_NAMES)
    )
    max_pages_per_source: int = Field(default=3, ge=1, le=20)
    request_timeout_seconds: float = Field(default=20.0, ge=3.0, le=60.0)


class NtfyConfig(BaseModel):
    enabled: bool = False
    server: str = "https://ntfy.sh"
    topic: str = ""
    token: str | None = None
    priority: Literal["min", "low", "default", "high", "urgent"] = "default"

    @model_validator(mode="after")
    def _validate_enabled(self) -> "NtfyConfig":
        if self.enabled and not self.topic.strip():
            raise ValueError("notifications.ntfy.topic is required when ntfy is enabled.")
        return self


class TelegramConfig(BaseModel):
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""

    @model_validator(mode="after")
    def _validate_enabled(self) -> "TelegramConfig":
        if self.enabled:
            if not self.bot_token.strip():
                raise ValueError("notifications.telegram.bot_token is required when telegram is enabled.")
            if not str(self.chat_id).strip():
                raise ValueError("notifications.telegram.chat_id is required when telegram is enabled.")
        return self


class NotificationsConfig(BaseModel):
    console: bool = True
    notify_on_first_run: bool = Field(
        default=True,
        description="If false, the very first run seeds the database silently without sending alerts.",
    )
    notify_on_price_drop: bool = Field(
        default=True,
        description="Send an alert if a previously seen matching listing drops in monthly price.",
    )
    ntfy: NtfyConfig = Field(default_factory=NtfyConfig)
    telegram: TelegramConfig = Field(default_factory=TelegramConfig)


class StorageConfig(BaseModel):
    db_path: str = "data/boligent.db"


class AppConfig(BaseModel):
    search: SearchConfig = Field(default_factory=SearchConfig)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    sources: SourcesConfig = Field(default_factory=SourcesConfig)
    notifications: NotificationsConfig = Field(default_factory=NotificationsConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)


class ConfigError(RuntimeError):
    """Raised when the YAML config file is missing or invalid."""


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError(
            f"Config file not found: {config_path}\n"
            "Tip: Copy config.example.yml to config.yml and customize your settings."
        )
    try:
        raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Could not parse YAML in {config_path}:\n{exc}") from exc

    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError(f"Config file {config_path} must contain a YAML mapping at the top level.")

    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        lines = [f"Invalid configuration in {config_path}:"]
        for err in exc.errors():
            loc = ".".join(str(part) for part in err["loc"])
            lines.append(f"  - {loc}: {err['msg']}")
        raise ConfigError("\n".join(lines)) from exc
