"""Rebuild the world viewer page after every save export, when asked to.

Opt-in, by environment variable; unset, nothing here runs:

- ``STORY_SIM_VIEWER_OUT``: the page to write, e.g. ``/path/world_viewer.html``.
- ``STORY_SIM_VIEWER_ARGS`` (optional): the rest of
  ``scripts/build_world_viewer.py``'s options, shell-quoted, e.g.
  ``--towers /path/tower.html --art relere_commons=/path/commons.png@24,48``.
  Relative paths are read from the sim's working directory.

After each export the page is rebuilt for the save just exported, every
tab at once (Scene, Chat, Events), and a stamp is written beside
it (``<out>.stamp.json``): the latest world time on the slider, the
number of history rows the Events tab carries, a hash of the exported history, and
the build's time. The sim cannot publish a Claude artifact itself, so
whoever orchestrates it publishes the page; the stamp says it is fresh.
An export whose history and options match the stamp's is not rebuilt.
A failed rebuild is logged as a warning and never fails the write.

Components
----------
- how: How does the sim keep the world viewer page current as the event loop runs?
- how_parent: story_sim_world_viewer
"""

from __future__ import annotations

import hashlib
import importlib
import json
import logging
import os
import shlex
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from emc2p.mcp_server import RETRACTED_FILENAME, RegistrarSessions

from story_simulator.debug_log import Span, timed
from story_simulator.speech import time_speech

logger = logging.getLogger(__name__)

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
OUT_ENV, ARGS_ENV = "STORY_SIM_VIEWER_OUT", "STORY_SIM_VIEWER_ARGS"


def stamp_path(out: Path) -> Path:
    """Return the stamp file written beside the viewer page.

    Components
    ----------
    - how: Where does the sim say the viewer page is fresh?
    - how_parent: story_simulator.world_viewer_refresh.refresh_viewer
    """
    return out.with_name(out.name + ".stamp.json")


def history_hash(save_dir: Path) -> str:
    """Return a hash of the save's exported history and which of its rows are retracted, which every tab is built from.

    Components
    ----------
    - how: How does the sim tell whether an export changed what the viewer shows?
    - how_parent: story_simulator.world_viewer_refresh.refresh_viewer
    """
    h = hashlib.sha256()
    for sub in ("world", "world_history"):
        for f in sorted((save_dir / sub).glob("*.yaml")):
            h.update(f.name.encode())
            h.update(f.read_bytes())
    retracted = save_dir / RETRACTED_FILENAME
    if retracted.is_file():
        h.update(retracted.read_bytes())
    return h.hexdigest()


def refresh_viewer(save_dir: str | Path) -> dict | None:
    """Rebuild the viewer page for save_dir if STORY_SIM_VIEWER_OUT is set; return the stamp written, or None.

    Never raises: a failed rebuild is logged as a warning and returns None,
    so a registry write never fails because of the viewer.

    Components
    ----------
    - how: How is the viewer rebuilt after an export without ever breaking a turn?
    - how_parent: story_simulator.world_viewer_refresh
    """
    out = os.environ.get(OUT_ENV)
    if not out:
        return None
    try:
        save_dir, out = Path(save_dir), Path(out)
        if str(SCRIPTS_DIR) not in sys.path:
            sys.path.insert(0, str(SCRIPTS_DIR))
        bwv = importlib.import_module("build_world_viewer")
        extra = os.environ.get(ARGS_ENV, "")
        args = bwv.arg_parser().parse_args([str(save_dir), str(out), *shlex.split(extra)])
        digest = history_hash(save_dir)
        stamp_file = stamp_path(out)
        if out.exists() and stamp_file.exists():
            old = json.loads(stamp_file.read_text())
            if old.get("history_sha256") == digest and old.get("args") == extra and old.get("save_dir") == str(save_dir):
                return old
        began = time.monotonic()
        with Span("call", "write_viewer"):
            shown = bwv.write_viewer(save_dir, out, args.towers, bwv.parse_art(args.art), args.ppm, args.angle)
        stamp = {"out": str(out), "save_dir": str(save_dir), "args": extra, **shown, "history_sha256": digest,
                 "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "seconds": round(time.monotonic() - began, 3)}
        stamp_file.write_text(json.dumps(stamp, indent=1) + "\n")
        return stamp
    except BaseException as e:  # noqa: BLE001 -- argparse exits with SystemExit on bad options; a turn must not end there
        if isinstance(e, KeyboardInterrupt):
            raise
        logger.warning("world viewer rebuild failed (%s=%s): %r", OUT_ENV, out, e)
        return None


class ViewerRefreshingSessions(RegistrarSessions):
    """emc2p's RegistrarSessions, rebuilding the world viewer after each export of a save.

    Components
    ----------
    - how: How does every registry write in the event loop reach the viewer?
    - how_parent: story_simulator.world_viewer_refresh
    """

    def update_registry(self, session, yaml_string: str | None = None, *args, **kwargs) -> str:
        """Write `yaml_string` as emc2p does, each new line in it given the time saying it takes (`speech.time_speech`).

        Components
        ----------
        - how: How does every spoken line get a length?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        registrar = self._registrars.get(session)
        if registrar is not None and "speech" in (yaml_string or ""):
            from story_simulator.character import _rows

            said, hits = (_rows(registrar, c, current=False) for c in ("speech", "collision"))
            yaml_string = time_speech(yaml_string, said, hits)
        return super().update_registry(session, yaml_string, *args, **kwargs)

    # The tools a client (or an in-process agent) calls, timed; between a pause and its resume these are the host's own.
    update_registry, view_registry, view_entity, retract, rewind = (
        timed("call", save_dir=lambda self, session, *_, **__: self.export_dir(session))(tool)
        for tool in (update_registry, RegistrarSessions.view_registry, RegistrarSessions.view_entity,
                     RegistrarSessions.retract, RegistrarSessions.rewind)
    )

    def export_dir(self, session) -> Path | None:
        """Return the save directory `session` has open, or None.

        Components
        ----------
        - how: How does a client's call find which save to time into?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        return self._export_dirs.get(session)

    # While `one_export` runs: how many are open, and the exports held back, by save directory.
    _holding = 0
    _held: dict = {}

    @contextmanager
    def one_export(self):
        """Hold back every export made inside, and make one per save at the end (also after an error).

        An export writes the whole save, and an advance of the event loop
        writes the registry several times. Postgres has every write at
        once; only the exported files wait.

        Components
        ----------
        - how: How is a save written out once per advance instead of after every write?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        self._holding += 1
        try:
            yield
        finally:
            self._holding -= 1
            if not self._holding:
                held, self._held = self._held, {}
                for export_dir, registrar in sorted(held.items()):
                    self._export_now(registrar, export_dir)

    def _export_registry(self, registrar, export_dir: Path) -> None:
        """Export the save now, or at the end of the `one_export` under way.

        Components
        ----------
        - how: How does an export know to wait?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        if self._holding:
            self._held = {**self._held, export_dir: registrar}
        else:
            self._export_now(registrar, export_dir)

    def _export_now(self, registrar, export_dir: Path) -> None:
        """Export the save as emc2p does, then rebuild the viewer for it (if STORY_SIM_VIEWER_OUT is set).

        Components
        ----------
        - how: How does an export trigger the viewer's rebuild?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        with Span("call", "_export_registry"):
            super()._export_registry(registrar, export_dir)
            refresh_viewer(export_dir)

    def export_registrar(self, registrar) -> None:
        """Re-export every save `registrar` is open as, the way update_registry does after its merge.

        For registry writes code makes itself (the event loop's world clock,
        check-in scheduling, paused-turn state), which hold the registrar
        but not the session: without this they reach Postgres but not the
        save's world/ and world_history/ until the next update_registry.

        Components
        ----------
        - how: How do the event loop's own writes reach the exported save?
        - how_parent: story_simulator.world_viewer_refresh.ViewerRefreshingSessions
        """
        dirs = {
            self._export_dirs[session]
            for session, open_registrar in list(self._registrars.items())
            if open_registrar is registrar and session in self._export_dirs
        }
        for export_dir in sorted(dirs):
            self._export_registry(registrar, export_dir)
