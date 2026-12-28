"""Live smoke test: one god answers one check-in choice through the real
character model (DeepSeek by default), on a scratch copy of the allsides
save -- never the live save. The scratch schema is dropped afterwards.

Components
----------
- how: How is a god's live choice smoke-tested?
- how_parent: story_sim_judgment_tests
"""

import asyncio
import json
import shutil
import time
from pathlib import Path
from unittest.mock import MagicMock

import psycopg
import psycopg.sql
import pytest

from story_simulator import character, core, keyed_subagent
from story_simulator.config import registry_schema_name, resolve_database_dsn

pytestmark = [pytest.mark.live, pytest.mark.slow]

ALLSIDES = Path(__file__).parent.parent / "data" / "allsides"


def test_one_god_answers_one_check_in(tmp_path):
    """Anhes answers its latest check-in in character, through one tool-less call.

    Components
    ----------
    - how_parent: story_sim_judgment_tests
    """
    save_dir = tmp_path / "allsides_scratch"
    shutil.copytree(ALLSIDES, save_dir)
    session = MagicMock()
    try:
        core.start_world(session, str(save_dir))
        registrar = core.registrar_sessions.get_registrar(session)
        check_ins = sorted(
            (a for a in core._event_aliases(registrar) if a.startswith("anhes_check_in_")),
            key=lambda a: int(a.rsplit("_", 1)[1]),
        )
        alias = check_ins[-1]
        now = core._next_time_stamp(registrar)
        character.configure(session, ["anhes"])
        started = time.monotonic()
        answer = asyncio.run(character.choose(registrar, session, "anhes", alias, now, core.TurnReplay()))
        latency = time.monotonic() - started
        print(f"\n{alias} at t {now:g}: {answer!r}\nlatency {latency:.2f} s")
        usage = keyed_subagent.USAGE_LOG_PATH.read_text().splitlines()[-1]
        print("usage", json.loads(usage))
        assert answer.strip()
    finally:
        with psycopg.connect(resolve_database_dsn(), autocommit=True) as con:
            con.execute(
                psycopg.sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(
                    psycopg.sql.Identifier(registry_schema_name(save_dir))
                )
            )
