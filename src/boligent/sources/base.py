from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import httpx

from boligent.config import SearchConfig
from boligent.models import Listing


@dataclass(slots=True)
class SourceResult:
    source: str
    listings: list[Listing] = field(default_factory=list)
    error: str | None = None
    status_code: int | None = None


class BaseSource(ABC):
    """Abstract base class for every Copenhagen rental source adapter."""

    name: str
    display_name: str
    home_url: str
    kind: str  # "portal" or "direct_landlord"

    @abstractmethod
    def fetch(
        self,
        client: httpx.Client,
        search: SearchConfig,
        *,
        max_pages: int = 3,
    ) -> list[Listing]:
        """Fetch raw listings from the source and normalize them into Listing objects."""
