"""Leitura robusta do clipboard após o hotkey de cópia do item (Ctrl+Alt+C)."""

from __future__ import annotations

import time
from collections.abc import Callable


class ClipboardReader:
    """Dispara o hotkey e aguarda a sequência do clipboard mudar; retorna o texto ou None no timeout."""

    def __init__(
        self,
        *,
        get_sequence: Callable[[], int],
        get_text: Callable[[], str],
        timeout_ms: int = 1500,
        poll_ms: int = 40,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._get_sequence = get_sequence
        self._get_text = get_text
        self._timeout_s = max(1, timeout_ms) / 1000.0
        self._poll_s = max(1, poll_ms) / 1000.0
        self._monotonic = monotonic
        self._sleep = sleep

    def read_after(self, trigger: Callable[[], None]) -> str | None:
        """Executa `trigger` (ex.: hotkey) e retorna o novo texto do clipboard, ou None se não mudar."""
        before = self._get_sequence()
        trigger()
        deadline = self._monotonic() + self._timeout_s
        while True:
            if self._get_sequence() != before:
                try:
                    text = self._get_text().strip()
                except Exception:  # noqa: BLE001 - clipboard ocupado por outro processo; tenta de novo
                    text = ""
                if text:
                    return text
            if self._monotonic() >= deadline:
                return None
            self._sleep(self._poll_s)
