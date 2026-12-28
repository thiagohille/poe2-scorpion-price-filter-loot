"""Adaptadores do Windows para leitura passiva do clipboard (importados somente em execução live).

O assistente é 100% passivo: NÃO existe aqui nenhum envio de mouse/teclado ao jogo.
"""

from __future__ import annotations

import time


def get_clipboard_sequence() -> int:
    import ctypes

    return int(ctypes.windll.user32.GetClipboardSequenceNumber())


def get_clipboard_text() -> str:
    import win32clipboard
    import win32con

    for _ in range(5):
        try:
            win32clipboard.OpenClipboard()
            break
        except Exception:  # noqa: BLE001 - clipboard momentaneamente travado por outro processo
            time.sleep(0.02)
    else:
        return ""
    try:
        if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
            return str(win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT))
        return ""
    except Exception:  # noqa: BLE001
        return ""
    finally:
        try:
            win32clipboard.CloseClipboard()
        except Exception:  # noqa: BLE001
            pass


def set_clipboard_text(text: str) -> None:
    """Usado apenas por scripts de teste/diagnóstico - o app nunca escreve no clipboard."""
    import win32clipboard
    import win32con

    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
    finally:
        win32clipboard.CloseClipboard()
