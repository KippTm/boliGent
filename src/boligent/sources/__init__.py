from __future__ import annotations

from boligent.sources.balder import BalderSource
from boligent.sources.base import BaseSource, SourceResult
from boligent.sources.boligportal import BoligPortalSource
from boligent.sources.edc import EdcSource
from boligent.sources.heimstaden import HeimstadenSource
from boligent.sources.kereby import KerebySource
from boligent.sources.lejebolig import LejeboligSource

SOURCE_REGISTRY: dict[str, type[BaseSource]] = {
    BoligPortalSource.name: BoligPortalSource,
    HeimstadenSource.name: HeimstadenSource,
    BalderSource.name: BalderSource,
    KerebySource.name: KerebySource,
    EdcSource.name: EdcSource,
    LejeboligSource.name: LejeboligSource,
}


def get_sources(enabled: list[str]) -> list[BaseSource]:
    return [SOURCE_REGISTRY[name]() for name in enabled if name in SOURCE_REGISTRY]


__all__ = ["BaseSource", "SourceResult", "SOURCE_REGISTRY", "get_sources"]
