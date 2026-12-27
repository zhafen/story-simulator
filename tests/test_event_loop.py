"""Tests for the event-driven simulation: advance_simulation resolving
`event` entities one at a time.

Via two separate responder calls per event -- resolve, then plan --
each by responder="host" (default) or "subagent" (STORY_SIM_RESPONDER).

These are the kind of scenario this loop can resolve without any detailed
physics: a chain of events that needs walking through step by step, where
"what happens next" is a plausible narrative judgment rather than a
calculation -- a Rube Goldberg machine (ball -> domino -> lever -> switch)
being the canonical example. There's no next_due_in convention anymore:
"what happens next" means the plan step creating a new `event` entity via
update_registry, the same direct tool-calling pattern a real responder
uses -- these tests do that by hand, simulating what a real host would do
in response to each prompt, since resolve_event/plan_events don't apply
anything on the responder's behalf (see core.py's own docstrings).

Components
----------
- how: How is the full resolve/plan loop checked?
- how_parent: story_sim_simulation_tests
"""

import asyncio

import pytest

from conftest import _make_ctx, update_registry
from story_simulator.mcp_server import advance_simulation, start_world

# Every test here opens a real (db-backed) world and drives the event loop
# through it -- individually a few seconds, and there are only a handful
# of pure-logic tests elsewhere to offset that.
pytestmark = pytest.mark.slow


def _world(tmp_path, name="save"):
    """Open a save seeded from nothing -- no player, no default scenario,
    no characters at all.

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    ctx = _make_ctx()
    scenario_dir = tmp_path / "empty_scenario"
    scenario_dir.mkdir(exist_ok=True)
    start_world(str(tmp_path / name), ctx, scenario_dir=str(scenario_dir))
    return ctx


def _schedule_event(ctx, alias: str, start_time: float, duration: float) -> None:
    """Create a new, already-planned event entity, the way a scenario or
    a plan step would.

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    update_registry(
        f"{alias}:\n"
        f"    - event:\n"
        f"        start_time: {start_time}\n"
        f"        duration: {duration}\n"
        f"    - event_state:\n"
        f"        value: planned\n",
        ctx=ctx,
    )


def _mark_resolved(ctx, alias: str, progress: str = "complete") -> None:
    """Simulate what a real host records on a resolve prompt: the event's
    own outcome and its own lifecycle transition, both via update_registry.

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    update_registry(
        f"{alias}:\n"
        f"    - outcome:\n"
        f"        progress: {progress}\n"
        f"        value: {alias} resolved.\n"
        f"    - event_state:\n"
        f"        value: {progress}\n",
        ctx=ctx,
    )


def test_nothing_scheduled_returns_done_immediately(tmp_path):
    """Nothing scheduled returns done immediately.

    Components
    ----------
    - tests:
          value: mcp_server.advance_simulation
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    result = asyncio.run(advance_simulation(ctx))
    assert result == {"status": "done", "narration": "Nothing scheduled."}


def test_responder_defaults_to_host(tmp_path):
    """No STORY_SIM_RESPONDER override -- "host" is config.event_responder()'s
    default, asked once an event's end_time is reached.

    Components
    ----------
    - tests:
          value: config.event_responder
    - how_parent: story_sim_loop_responder_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)
    result = asyncio.run(advance_simulation(ctx))
    assert result["status"] == "input_required"
    assert result["responder"] == "host"
    assert "gizmo_event's end_time" in result["prompt"]


def test_resolve_prompt_asks_for_a_speech_row_per_line_said(tmp_path):
    """A resolution that includes someone speaking records each line as a
    `speech` row on its speaker, not only quoted in outcome prose.

    Components
    ----------
    - tests:
          value: core.resolve_event
    - how_parent: story_sim_loop_responder_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)
    result = asyncio.run(advance_simulation(ctx))
    assert "`speech` row" in result["prompt"]


def test_responder_can_be_configured_to_subagent(tmp_path, monkeypatch):
    """STORY_SIM_RESPONDER=subagent makes an event's resolve step ask via
    responder="subagent" instead.

    With a prompt that tells the connected host to delegate rather than
    answer inline -- see story_simulator.resolve._frame_for_responder.

    Components
    ----------
    - tests:
          value: config.event_responder
    - tests:
          value: resolve._frame_for_responder
    - how_parent: story_sim_loop_responder_tests
    """
    monkeypatch.setenv("STORY_SIM_RESPONDER", "subagent")
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)
    result = asyncio.run(advance_simulation(ctx))
    assert result["status"] == "input_required"
    assert result["responder"] == "subagent"
    assert "own subagent mechanism" in result["prompt"]
    assert "gizmo_event's end_time" in result["prompt"]


def test_invalid_responder_env_var_raises(tmp_path, monkeypatch):
    """Invalid responder env var raises.

    Components
    ----------
    - tests:
          value: config.event_responder
    - how_parent: story_sim_loop_responder_tests
    """
    monkeypatch.setenv("STORY_SIM_RESPONDER", "orchestrator")
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)
    with pytest.raises(ValueError, match="STORY_SIM_RESPONDER"):
        asyncio.run(advance_simulation(ctx))


def test_one_event_pauses_for_both_resolve_and_plan_before_finishing(tmp_path):
    """A single event goes through two separate pauses -- resolve, then
    plan -- before the loop reports done, even with nothing new scheduled.

    Components
    ----------
    - tests:
          value: core.process_event
    - how_parent: story_sim_loop_continuity_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)

    result = asyncio.run(advance_simulation(ctx))
    assert result["status"] == "input_required"
    assert "gizmo_event's end_time" in result["prompt"]

    _mark_resolved(ctx, "gizmo_event")
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Gizmo did its thing.")
    )
    assert result["status"] == "input_required"
    assert "gizmo_event just resolved" in result["prompt"]

    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Nothing new needed.")
    )
    assert result == {"status": "done", "narration": "Nothing scheduled."}


def test_plan_step_creates_a_new_event_that_gets_picked_up_next(tmp_path):
    """The plan step's own update_registry call (simulating what a real
    responder does) is what schedules a follow-up.

    There's no next_due_in line to parse anymore -- a brand-new event
    created there is exactly as poppable as one pre-planned from the start.

    Components
    ----------
    - tests:
          value: core._run_event_loop
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "ball_event", 0, 0)

    result = asyncio.run(advance_simulation(ctx))
    _mark_resolved(ctx, "ball_event")
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="The ball rolls into the domino.")
    )
    assert "ball_event just resolved" in result["prompt"]

    # Simulate the responder scheduling a follow-up event during planning.
    _schedule_event(ctx, "domino_event", 1, 0)
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Scheduled domino_event next.")
    )
    assert result["status"] == "input_required"
    assert "domino_event's end_time" in result["prompt"]

    _mark_resolved(ctx, "domino_event")
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="The domino topples the lever.")
    )
    assert "domino_event just resolved" in result["prompt"]
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Nothing new needed.")
    )
    assert result == {"status": "done", "narration": "Nothing scheduled."}


def test_world_time_persists_across_a_reconnect(tmp_path):
    """World time must survive a reconnect: a fresh session opening the
    same save_dir sees world time where the old session left it, not back
    at 0.0, even across an idle-triggered MCP disconnect (which CLAUDE.md
    documents as routine, not just a crash) -- because the world itself
    (Postgres) has already moved forward regardless of any one process's
    own in-memory state.

    Components
    ----------
    - tests:
          value: core._next_time_stamp
    - how_parent: story_sim_loop_continuity_tests
    """
    from story_simulator import core
    from story_simulator.core import _next_time_stamp

    save_dir = tmp_path / "save"
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 10, 5)  # end_time = 15

    result = asyncio.run(advance_simulation(ctx))
    _mark_resolved(ctx, "gizmo_event")
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Gizmo did its thing.")
    )
    asyncio.run(advance_simulation(ctx, resume_token=result["resume_token"], answer="Nothing new needed."))

    assert _next_time_stamp(core.registrar_sessions.get_registrar(ctx.request_context.session)) == 15.0

    ctx2 = _make_ctx()
    start_world(str(save_dir), ctx2)
    assert _next_time_stamp(core.registrar_sessions.get_registrar(ctx2.request_context.session)) == 15.0


def _drive_loop_recording_order(ctx, result, on_plan) -> list[tuple[str, str]]:
    """Drive advance_simulation to completion, recording (step, alias)
    for every pause.

    "resolve" answered by marking the event resolved, "plan" answered
    by calling on_plan(alias) for test-specific behavior (e.g.
    scheduling a follow-up) and always finishing with "nothing new".

    Components
    ----------
    - how_parent: story_sim_loop_test_helpers
    """
    order: list[tuple[str, str]] = []
    while result["status"] == "input_required":
        # The prompt is framed with responder="host" instructions ahead of the
        # actual body -- pull the alias from before its own marker phrase.
        if "'s end_time" in result["prompt"]:
            who = result["prompt"].split("'s end_time")[0].rsplit("\n\n", 1)[-1]
            order.append(("resolve", who))
            _mark_resolved(ctx, who)
            answer = f"{who} resolves."
        else:
            # "...\n\nGiven how {alias} just resolved..." -- alias is the last
            # whitespace-separated token before the marker phrase.
            who = result["prompt"].split(" just resolved")[0].split()[-1]
            order.append(("plan", who))
            answer = on_plan(who)
        result = asyncio.run(advance_simulation(ctx, resume_token=result["resume_token"], answer=answer))
    assert result == {"status": "done", "narration": "Nothing scheduled."}
    return order


def test_multi_event_interleaves_by_end_time(tmp_path):
    """Two independently-scheduled events must interleave by their actual
    end_time, not exhaust one before ever touching the other.

    Components
    ----------
    - tests:
          value: core.pop_event
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "chain_a_event", 0, 0)
    _schedule_event(ctx, "chain_b_event", 5, 0)

    result = asyncio.run(advance_simulation(ctx))
    order = _drive_loop_recording_order(ctx, result, on_plan=lambda who: "Nothing new needed.")

    assert order == [
        ("resolve", "chain_a_event"),
        ("plan", "chain_a_event"),
        ("resolve", "chain_b_event"),
        ("plan", "chain_b_event"),
    ]


def test_multi_event_handoff_to_a_new_event_slots_in_by_end_time(tmp_path):
    """A mid-chain handoff (chain_a_ball_event's plan step schedules
    chain_a_domino_event, whose end_time comes sooner than chain_b_ball_event's).

    Must slot into the loop's ordering correctly, not just append to the end.

    Components
    ----------
    - tests:
          value: core.pop_event
    - how_parent: story_sim_loop_ordering_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "chain_a_ball_event", 0, 0)
    _schedule_event(ctx, "chain_b_ball_event", 5, 0)

    def on_plan(who):
        """Scripted plan answers: chain_a's ball event schedules a domino event; nothing else plans anything."""
        if who == "chain_a_ball_event":
            _schedule_event(ctx, "chain_a_domino_event", 1, 0)
            return "Scheduled chain_a_domino_event, end_time sooner than chain_b_ball_event."
        return "Nothing new needed."

    result = asyncio.run(advance_simulation(ctx))
    order = _drive_loop_recording_order(ctx, result, on_plan=on_plan)

    assert order == [
        ("resolve", "chain_a_ball_event"),
        ("plan", "chain_a_ball_event"),
        ("resolve", "chain_a_domino_event"),
        ("plan", "chain_a_domino_event"),
        ("resolve", "chain_b_ball_event"),
        ("plan", "chain_b_ball_event"),
    ]


def test_plan_answer_can_leave_check_in_timing_to_code(tmp_path):
    """Through advance_simulation alone: a plan answer that creates the
    next check-in with no event row gets it timed by code (start_time =
    now, duration drawn from the seed), while one with explicit times keeps them.

    Components
    ----------
    - tests:
          value: core.schedule_untimed_check_ins
    - how_parent: story_sim_loop_ordering_tests
    """
    from story_simulator import core

    ctx = _world(tmp_path)
    update_registry("simulation_clock:\n    - random_seed:\n        value: 11\n", ctx=ctx)
    _schedule_event(ctx, "ann_check_in_1", 0, 0.2)

    def on_plan(who):
        """ann polls twice by code timing, then once with explicit timing."""
        n = int(who.rsplit("_", 1)[-1])
        if n < 3:
            update_registry(
                f"ann_check_in_{n + 1}:\n    - object:\n        type: event\n"
                f"    - event_state:\n        value: planned\n    - involved_entity: ann\n",
                ctx=ctx,
            )
        elif n == 3:
            _schedule_event(ctx, "ann_check_in_4", 50.0, 1.0)
        return "Continue polling."

    result = asyncio.run(advance_simulation(ctx))
    order = _drive_loop_recording_order(ctx, result, on_plan=on_plan)
    assert [a for step, a in order if step == "resolve"] == [f"ann_check_in_{i}" for i in range(1, 5)]

    registrar = core.registrar_sessions.get_registrar(ctx.request_context.session)
    d2 = core.check_in_duration(registrar, "ann", 2)
    d3 = core.check_in_duration(registrar, "ann", 3)
    events = registrar.view_current(["event.start_time", "event.duration"]).to_pandas()
    timing = {
        r["entity_id.display_alias"]: (r["event.start_time"], r["event.duration"])
        for _, r in events.dropna(subset=["event.start_time", "event.duration"]).iterrows()
    }
    assert timing["ann_check_in_2"] == pytest.approx((0.2, d2))
    assert timing["ann_check_in_3"] == pytest.approx((0.2 + d2, d3))
    assert timing["ann_check_in_4"] == (50.0, 1.0)
    assert 0.15 <= d2 <= 0.25 and 0.15 <= d3 <= 0.25


def test_result_says_whether_the_pause_is_resolve_or_plan(tmp_path):
    """Every input_required result names its step ("resolve" or "plan")
    and the event it is about, so the host needn't parse the prompt.

    Components
    ----------
    - tests:
          value: core._wrap_loop_result
    - how_parent: story_sim_loop_continuity_tests
    """
    ctx = _world(tmp_path)
    _schedule_event(ctx, "gizmo_event", 0, 0)
    result = asyncio.run(advance_simulation(ctx))
    assert (result["step"], result["event"]) == ("resolve", "gizmo_event")
    _mark_resolved(ctx, "gizmo_event")
    result = asyncio.run(advance_simulation(ctx, resume_token=result["resume_token"], answer="Done."))
    assert (result["step"], result["event"]) == ("plan", "gizmo_event")


def test_continue_line_creates_the_next_check_in_and_reports_its_times(tmp_path):
    """A plan answer saying `continue: ann` makes code create
    ann_check_in_<n+1> (description, planned, involving ann) timed from now
    with a drawn duration, and the result reports the times it drew.

    Components
    ----------
    - tests:
          value: core.process_event
    - tests:
          value: core.continue_characters
    - how_parent: story_sim_loop_ordering_tests
    """
    from story_simulator import core

    ctx = _world(tmp_path)
    update_registry(
        "simulation_clock:\n    - random_seed:\n        value: 11\n"
        "ann:\n    - object:\n        type: character\n",
        ctx=ctx,
    )
    _schedule_event(ctx, "ann_check_in_1", 0, 0.2)
    result = asyncio.run(advance_simulation(ctx))
    assert "scheduled_check_ins" not in result
    _mark_resolved(ctx, "ann_check_in_1")
    result = asyncio.run(advance_simulation(ctx, resume_token=result["resume_token"], answer="Ann looks."))
    assert result["step"] == "plan"
    result = asyncio.run(
        advance_simulation(ctx, resume_token=result["resume_token"], answer="Ann keeps watching.\ncontinue: ann")
    )

    registrar = core.registrar_sessions.get_registrar(ctx.request_context.session)
    d2 = core.check_in_duration(registrar, "ann", 2)
    assert (result["step"], result["event"]) == ("resolve", "ann_check_in_2")
    assert result["scheduled_check_ins"] == [
        {"alias": "ann_check_in_2", "who": "ann", "start_time": 0.2, "duration": d2}
    ]
    assert registrar.view_current("event_state.value", "ann_check_in_2").to_scalar() == "planned"
    assert registrar.view_current("description.value", "ann_check_in_2").to_scalar()
    involved = registrar.view_current("involved_entity.value", "ann_check_in_2").to_scalar()
    assert involved in ("ann", registrar.get_entity_id("ann"))


def test_plan_step_check_ins_reach_the_exported_save(tmp_path):
    """A check-in the plan step creates in code is in the save's exported
    world/ and world_history/ as soon as the call returns, not only after
    the next update_registry write.

    Components
    ----------
    - tests:
          value: core.schedule_next_check_in
    - tests:
          value: core._update_and_export
    - how_parent: story_sim_loop_ordering_tests
    """
    from story_simulator.mcp_server import advance_until

    ctx = _world(tmp_path)
    update_registry(
        "simulation_clock:\n    - random_seed:\n        value: 11\n"
        "ann:\n    - object:\n        type: character\n",
        ctx=ctx,
    )
    _schedule_event(ctx, "ann_check_in_1", 0, 0.2)
    result = asyncio.run(advance_until(ctx, until_time=0.2))
    _mark_resolved(ctx, "ann_check_in_1")
    result = asyncio.run(
        advance_until(ctx, until_time=0.2, resume_token=result["resume_token"], answer="Ann looks.")
    )
    assert result["step"] == "plan"
    result = asyncio.run(
        advance_until(
            ctx, until_time=0.2, resume_token=result["resume_token"], answer="Ann keeps watching.\ncontinue: ann"
        )
    )
    # Stopped before ann_check_in_2 started: the plan step's own writes
    # were the last ones, with no update_registry after them.
    assert (result["status"], result["next_event"]) == ("reached", "ann_check_in_2")
    for sub in ("world", "world_history"):
        text = "".join(f.read_text() for f in (tmp_path / "save" / sub).glob("*.yaml"))
        assert "ann_check_in_2" in text, sub


def test_a_turn_answered_in_one_go_takes_few_writes_and_leaves_the_same_save(tmp_path, monkeypatch):
    """Answers given ahead (`then`) end where answering step by step does, in fewer registry updates; nothing stays held.

    Components
    ----------
    - tests:
          value: core.held_writes
    - tests:
          value: core.advance_simulation
    - how_parent: story_sim_loop_ordering_tests
    """
    from story_simulator import core

    def play(name, together):
        """One check-in played to the next; its times, clock and states, and the updates it took."""
        ctx = _world(tmp_path, name)
        session = ctx.request_context.session
        update_registry("simulation_clock:\n    - random_seed:\n        value: 11\nann:\n    - object:\n        type: character\n", ctx=ctx)
        _schedule_event(ctx, "ann_check_in_1", 0, 0.2)
        result = asyncio.run(core.advance_simulation(session))
        _mark_resolved(ctx, "ann_check_in_1")
        registrar, updates = core.registrar_sessions.get_registrar(session), []
        real = type(registrar).update
        with monkeypatch.context() as patched:
            patched.setattr(type(registrar), "update", lambda self, *a, **kw: (updates.append(1), real(self, *a, **kw))[1])
            answers = ["Ann looks.", "Ann keeps watching.\ncontinue: ann"]
            if together:
                result = asyncio.run(core.advance_simulation(session, result["resume_token"], answers[0], answers[1:]))
            else:
                for answer in answers:
                    result = asyncio.run(core.advance_simulation(session, result["resume_token"], answer))
        assert id(registrar) not in core._held and id(registrar) not in core._holding
        event = registrar.view_current(["event.start_time", "event.duration"], "ann_check_in_2").to_pandas().iloc[0]
        state = [registrar.view_current(f, a).to_scalar() for f, a in (
            ("event_state.value", "ann_check_in_1"), ("event_state.value", "ann_check_in_2"), ("description.value", "ann_check_in_2"))]
        exported = (tmp_path / name / "world_history" / "session.yaml").read_text()
        assert "ann_check_in_2" in exported
        return (result["step"], result["event"], event["event.start_time"], event["event.duration"],
                core._next_time_stamp(registrar), state), len(updates)

    apart, many = play("apart", together=False)
    at_once, few = play("at_once", together=True)
    assert at_once == apart and at_once[:2] == ("resolve", "ann_check_in_2")
    assert few < many


def test_an_error_mid_step_still_writes_what_was_held(tmp_path):
    """Rows held back when a step fails are written before the error reaches the caller.

    Components
    ----------
    - tests:
          value: core.held_writes
    - how_parent: story_sim_loop_ordering_tests
    """
    from story_simulator import core

    ctx = _world(tmp_path)
    registrar = core.registrar_sessions.get_registrar(ctx.request_context.session)
    with pytest.raises(RuntimeError), core.held_writes(registrar):
        core._update_and_export(registrar, "rock:\n    - description:\n        value: A grey rock.\n", 4.0)
        assert id(registrar) in core._held
        raise RuntimeError
    row = registrar.view_current(["description.value", "description.time"], "rock").to_pandas().iloc[0]
    assert (row["description.value"], row["description.time"]) == ("A grey rock.", 4.0)
