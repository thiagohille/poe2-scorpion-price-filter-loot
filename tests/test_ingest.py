from __future__ import annotations

from poe2loot.ingest.clipboard import ClipboardReader


class FakeClock:
    def __init__(self, start: float = 10.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class FakeClipboard:
    def __init__(self, *, sequence: int = 5, text: str = "") -> None:
        self.sequence = sequence
        self.text = text

    def get_sequence(self) -> int:
        return self.sequence

    def get_text(self) -> str:
        return self.text


def test_clipboard_reader_returns_new_text() -> None:
    clock = FakeClock()
    clip = FakeClipboard(sequence=5, text="antigo")
    reader = ClipboardReader(
        get_sequence=clip.get_sequence,
        get_text=clip.get_text,
        timeout_ms=1000,
        poll_ms=50,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    def trigger() -> None:
        clip.sequence = 6
        clip.text = "  Item Class: Rings\nRarity: Rare\n  "

    result = reader.read_after(trigger)
    assert result == "Item Class: Rings\nRarity: Rare"
    assert clock.sleeps == []
    assert clock.now == 10.0


def test_clipboard_reader_polls_until_change_then_returns() -> None:
    clock = FakeClock()
    clip = FakeClipboard(sequence=1, text="x")
    calls = {"n": 0}

    def trigger() -> None:
        calls["n"] += 1

    # A sequência só muda depois de 2 polls: simula com get_sequence customizado.
    original = clip.get_sequence

    def get_sequence() -> int:
        if len(clock.sleeps) >= 2:
            clip.text = "novo texto"
            return original() + 1
        return original()

    reader2 = ClipboardReader(
        get_sequence=get_sequence,
        get_text=clip.get_text,
        timeout_ms=1000,
        poll_ms=100,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )
    assert reader2.read_after(trigger) == "novo texto"
    assert calls["n"] == 1
    assert clock.sleeps == [0.1, 0.1]


def test_clipboard_reader_timeout_returns_none() -> None:
    clock = FakeClock()
    clip = FakeClipboard(sequence=1, text="antigo")
    reader = ClipboardReader(
        get_sequence=clip.get_sequence,
        get_text=clip.get_text,
        timeout_ms=250,
        poll_ms=100,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )
    assert reader.read_after(lambda: None) is None
    assert clock.now >= 10.25
    assert len(clock.sleeps) >= 3


def test_clipboard_reader_empty_text_is_ignored() -> None:
    clock = FakeClock()
    clip = FakeClipboard(sequence=1, text="antigo")
    reader = ClipboardReader(
        get_sequence=clip.get_sequence,
        get_text=clip.get_text,
        timeout_ms=200,
        poll_ms=50,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    def trigger() -> None:
        clip.sequence = 2
        clip.text = "   "

    assert reader.read_after(trigger) is None
