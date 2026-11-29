"""The page opens on the Files & media tab, and the static markup says so consistently.

js/app.js only reacts to clicks and arrow keys; the tab that is visible on load is
whatever index.html marks up. A half-moved default (button selected but its pane
still hidden, or two panes visible) renders without any error, so it is checked here.
"""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TAB = "tab-btn-file"


class _Tabs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tabs: dict[str, dict[str, str | None]] = {}
        self.panes: dict[str, dict[str, str | None]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get("role") == "tab":
            self.tabs[a["id"]] = a
        elif a.get("role") == "tabpanel":
            self.panes[a["id"]] = a


def _parse() -> _Tabs:
    p = _Tabs()
    p.feed((ROOT / "index.html").read_text(encoding="utf-8"))
    return p


def _classes(a: dict[str, str | None]) -> set[str]:
    return set((a.get("class") or "").split())


def test_exactly_one_tab_is_selected_and_it_is_files() -> None:
    p = _parse()
    selected = [i for i, a in p.tabs.items() if a.get("aria-selected") == "true"]
    assert selected == [DEFAULT_TAB]


def test_tab_and_pane_state_agree() -> None:
    p = _parse()
    assert len(p.tabs) == len(p.panes) == 3
    for tab_id, a in p.tabs.items():
        on = tab_id == DEFAULT_TAB
        pane = p.panes[a["aria-controls"]]
        assert pane.get("aria-labelledby") == tab_id
        assert ("active" in _classes(a)) is on, tab_id
        assert a.get("aria-selected") == ("true" if on else "false"), tab_id
        # roving tabindex: only the selected tab is in the tab order
        assert ("tabindex" in a) is (not on), tab_id
        if not on:
            assert a["tabindex"] == "-1", tab_id
        assert ("active" in _classes(pane)) is on, pane["id"]
        assert ("hidden" in pane) is (not on), pane["id"]
