"""Tests for story_simulator/world_viewer_refresh.py: the viewer page rebuilt after each export, only when asked.

Components
----------
- how: How is the sim's automatic world viewer rebuild checked?
- how_parent: story_sim_project_tooling_tests
"""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from emc2p.registrar import Registrar

from story_simulator.config import MANIFEST_DIR
from story_simulator.world_viewer_refresh import ViewerRefreshingSessions, refresh_viewer, stamp_path

TABLET = "tablet:\n    - object:\n        type: tablet\n    - position:\n        x: 0.0\n        y: 0.0\n        z: 0.0\n        time: 1.0\n" \
         "    - dimensions:\n        x: 2.0\n        y: 1.0\n        z: 1.0\n"


def tiny_save(tmp_path: Path) -> Path:
    """A save holding one placed entity, as an export leaves it."""
    save = tmp_path / "save"
    for sub in ("world", "world_history"):
        (save / sub).mkdir(parents=True)
        (save / sub / "session.yaml").write_text(TABLET)
    return save


def test_unset_does_nothing(tmp_path, monkeypatch):
    """With STORY_SIM_VIEWER_OUT unset, no page and no stamp."""
    monkeypatch.delenv("STORY_SIM_VIEWER_OUT", raising=False)
    assert refresh_viewer(tiny_save(tmp_path)) is None
    assert list(tmp_path.glob("*.html")) == []


def test_set_writes_page_and_stamp_then_skips_an_unchanged_export(tmp_path, monkeypatch):
    """The page holds every tab's data; the stamp has the world time and row count; the same export isn't rebuilt."""
    out = tmp_path / "viewer.html"
    monkeypatch.setenv("STORY_SIM_VIEWER_OUT", str(out))
    monkeypatch.setenv("STORY_SIM_VIEWER_ARGS", "--angle 45")
    save = tiny_save(tmp_path)
    stamp = refresh_viewer(save)
    page = out.read_text()
    for key in ('"chat":', '"events":', '"log":', '"scene":'):  # Chat, Events (with each event's rows), Scene
        assert key in page
    assert stamp == json.loads(stamp_path(out).read_text())
    assert stamp["world_time"] == 1.0 and stamp["rows"] == 3 and stamp["args"] == "--angle 45"
    before = out.stat().st_mtime_ns
    assert refresh_viewer(save)["built_at"] == stamp["built_at"]
    assert out.stat().st_mtime_ns == before
    (save / "world_history" / "session.yaml").write_text(TABLET.replace("time: 1.0", "time: 2.5"))
    assert refresh_viewer(save)["world_time"] == 2.5
    (save / "retracted.json").write_text("[]\n")
    assert refresh_viewer(save)["history_sha256"] != stamp["history_sha256"]


def test_a_failed_rebuild_is_a_warning_not_an_error(tmp_path, monkeypatch, caplog):
    """Bad options or an unreadable save log a warning and return None."""
    monkeypatch.setenv("STORY_SIM_VIEWER_OUT", str(tmp_path / "viewer.html"))
    monkeypatch.setenv("STORY_SIM_VIEWER_ARGS", "--angle 0")
    assert refresh_viewer(tiny_save(tmp_path)) is None
    monkeypatch.setenv("STORY_SIM_VIEWER_ARGS", "--no-such-option")
    assert refresh_viewer(tmp_path / "save") is None
    assert "world viewer rebuild failed" in caplog.text


@pytest.mark.slow
@pytest.mark.parametrize("enabled", [True, False])
def test_an_update_registry_export_rebuilds_the_viewer_only_when_set(tmp_path, monkeypatch, enabled):
    """A real registry write's export rebuilds the page when STORY_SIM_VIEWER_OUT is set, and not when it's unset."""
    out = tmp_path / "viewer.html"
    if enabled:
        monkeypatch.setenv("STORY_SIM_VIEWER_OUT", str(out))
    else:
        monkeypatch.delenv("STORY_SIM_VIEWER_OUT", raising=False)
    monkeypatch.delenv("STORY_SIM_VIEWER_ARGS", raising=False)
    sessions = ViewerRefreshingSessions(export_dirname="world", export_history_dirname="world_history")
    registrar = Registrar()
    registrar.update(input_dirs=[str(MANIFEST_DIR)])
    session = MagicMock()
    sessions.set_registrar(session, registrar, export_dir=tmp_path / "save")
    sessions.update_registry(session, TABLET)
    assert out.exists() is enabled
    assert stamp_path(out).exists() is enabled
    if enabled:
        assert json.loads(stamp_path(out).read_text())["rows"] > 0


def test_the_built_page_carries_the_data_viewer_current_value_types_and_positions(tmp_path):
    """write_viewer inlines emc2p's registry data viewer and gives the page what its Data tab and gap line read."""
    import re
    import sys

    from emc2p.entity_graph import data_viewer_js

    sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
    from build_world_viewer import write_viewer

    save = tiny_save(tmp_path)
    (save / "world_history" / "session.yaml").write_text(TABLET + "    - position:\n        x: 1.0\n        y: 0.0\n        z: 0.0\n        time: 2.0\n")
    (save / "world" / "session.yaml").write_text(TABLET.replace("x: 0.0\n        y: 0.0\n        z: 0.0\n        time: 1.0", "x: 1.0\n        y: 0.0\n        z: 0.0\n        time: 2.0"))
    out = tmp_path / "viewer.html"
    write_viewer(save, out)
    page = out.read_text()
    assert data_viewer_js() in page and "/*DATA_VIEWER*/" not in page
    data = json.loads(re.search(r"const D=(.*?);\nconst \$", page, re.S).group(1))
    assert data["collapse"] == ["position"]
    assert next(i for i in data["items"] if i["id"] == "tablet")["pos"] == [1.0, 0.0]


def test_one_export_holds_back_exports_and_makes_one_per_save_even_after_an_error(monkeypatch):
    """Writes inside `one_export`, nested ones too, export each save once at its end; outside it, at once.

    Components
    ----------
    - how: How is a turn's many writes becoming one export checked?
    """
    from emc2p.mcp_server import RegistrarSessions

    done = []
    monkeypatch.setattr(RegistrarSessions, "_export_registry", lambda self, registrar, export_dir: done.append(export_dir.name))
    monkeypatch.delenv("STORY_SIM_VIEWER_OUT", raising=False)
    sessions = ViewerRefreshingSessions(time_provider=lambda r: 0.0)
    sessions._export_registry(None, Path("a"))
    assert done == ["a"]
    with pytest.raises(ValueError):
        with sessions.one_export():
            sessions._export_registry(None, Path("a"))
            with sessions.one_export():
                sessions._export_registry(None, Path("b"))
            sessions._export_registry(None, Path("a"))
            assert done == ["a"]
            raise ValueError
    assert done == ["a", "a", "b"]
    sessions._export_registry(None, Path("b"))
    assert done == ["a", "a", "b", "b"]
