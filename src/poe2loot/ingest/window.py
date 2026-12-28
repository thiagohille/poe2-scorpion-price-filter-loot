"""Sonda passiva da janela do jogo (posição/tamanho da área cliente) via Win32.

Somente leitura de informações de janela: não envia input, não acessa memória e não altera o jogo.
"""

from __future__ import annotations

import ctypes
from pathlib import Path


class Win32WindowProbe:
    """Acesso real à API Win32 (pywin32 + ctypes). Importado apenas em execução live."""

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    def __init__(self) -> None:
        self._ensure_dpi_awareness()

    @staticmethod
    def _ensure_dpi_awareness() -> None:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        except Exception:  # noqa: BLE001
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:  # noqa: BLE001
                pass

    def _process_exe(self, pid: int) -> str | None:
        if pid <= 0:
            return None
        handle = ctypes.windll.kernel32.OpenProcess(self.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return None
        try:
            buffer = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_uint(1024)
            ok = ctypes.windll.kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size))
            return Path(buffer.value).name if ok else None
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    def find_game_window(self, process_name: str, title: str | None = None) -> int | None:
        import win32gui
        import win32process

        found: list[int] = []

        def callback(hwnd: int, _extra: object) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            try:
                window_title = win32gui.GetWindowText(hwnd)
                _thread_id, pid = win32process.GetWindowThreadProcessId(hwnd)
                exe = self._process_exe(int(pid)) or ""
            except Exception:  # noqa: BLE001
                return True
            if exe.lower() != process_name.lower():
                return True
            if title and title.lower() not in window_title.lower():
                return True
            found.append(hwnd)
            return False

        try:
            win32gui.EnumWindows(callback, None)
        except Exception:  # noqa: BLE001 - pywin32 pode levantar ao interromper a enumeração
            pass
        return found[0] if found else None

    @staticmethod
    def client_size(hwnd: int) -> tuple[int, int]:
        import win32gui

        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        return int(right - left), int(bottom - top)

    @staticmethod
    def client_screen_rect(hwnd: int) -> tuple[int, int, int, int]:
        import win32gui

        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        screen_x, screen_y = win32gui.ClientToScreen(hwnd, (0, 0))
        return int(screen_x), int(screen_y), int(right - left), int(bottom - top)
