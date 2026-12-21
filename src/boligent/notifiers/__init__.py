from __future__ import annotations

from boligent.config import NotificationsConfig
from boligent.notifiers.base import BaseNotifier
from boligent.notifiers.console import ConsoleNotifier
from boligent.notifiers.ntfy import NtfyNotifier
from boligent.notifiers.telegram import TelegramNotifier


def build_notifiers(cfg: NotificationsConfig) -> list[BaseNotifier]:
    notifiers: list[BaseNotifier] = []
    if cfg.console:
        notifiers.append(ConsoleNotifier())
    if cfg.ntfy.enabled:
        notifiers.append(NtfyNotifier(cfg.ntfy))
    if cfg.telegram.enabled:
        notifiers.append(TelegramNotifier(cfg.telegram))
    return notifiers


__all__ = [
    "BaseNotifier",
    "ConsoleNotifier",
    "NtfyNotifier",
    "TelegramNotifier",
    "build_notifiers",
]
