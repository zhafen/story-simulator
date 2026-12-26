"""Tests for the MCP server's tools against real opened worlds.

Components
----------
- how: How are the tools checked against real worlds?
- how_parent: story_sim_tool_surface_tests
"""

import shutil

import pytest

from conftest import _make_ctx, update_registry
from story_simulator import core
from story_simulator.config import LIVING_WORLD_DIR
from story_simulator.mcp_server import server, start_world

_registrar_sessions = core.registrar_sessions


def view_registry(component_type: str, ctx) -> str:
    """Test shim calling the mounted view_registry tool for this ctx's session.

    Components
    ----------
    - how_parent: story_sim_mcp_test_helpers
    """
    return _registrar_sessions.view_registry(ctx.request_context.session, component_type)


def view_entity(entity_id: str, ctx) -> str:
    """Test shim calling the mounted view_entity tool for this ctx's session.

    Components
    ----------
    - how_parent: story_sim_mcp_test_helpers
    """
    return _registrar_sessions.view_entity(ctx.request_context.session, entity_id)


# MCP tool registration smoke tests


class TestMcpToolRegistration:
    """Every expected tool is registered on the server."""
    def _tool_names(self):
        """Names of the tools registered on the server."""
        return {t.name for t in server._tool_manager.list_tools()}

    def test_all_tools_are_registered(self):
        """All tools are registered."""
        expected = {
            "start_world",
            "view_registry",
            "view_entity",
            "update_registry",
            "advance_simulation",
        }
        assert expected <= self._tool_names()
        # perceive/generate_terrain/resolve_physics/advance_npc_turn moved
        # out to shelved/ along with the rest of the optional-module code.
        assert not {"perceive", "generate_terrain", "resolve_physics", "advance_npc_turn"} & self._tool_names()

    def test_open_registry_is_not_mounted(self):
        """start_world already covers opening/tracking the world registrar
        -- mounting emc2p's own open_registry too would let a client
        silently swap it out for an unrelated one mid-session."""
        assert "open_registry" not in self._tool_names()

    def test_view_registry_view_entity_update_registry_are_mounted_from_registrar_sessions(self):
        """Mounted directly from `core.registrar_sessions`, not reimplemented here.

        Descriptions carry over from that instance's own methods, so a
        match confirms the same mount -- see mcp_server.py's own docstring.

        Components
        ----------
        - tests:
              value: story_sim_registry_tools_mount
        """
        tools = {t.name: t for t in server._tool_manager.list_tools()}
        assert tools["view_registry"].description == _registrar_sessions.view_registry.__doc__
        assert tools["view_entity"].description == _registrar_sessions.view_entity.__doc__
        assert tools["update_registry"].description == _registrar_sessions.update_registry.__doc__


# start_world


class TestStartWorld:
    """start_world's seeding and session bookkeeping."""
    pytestmark = pytest.mark.slow

    def test_returns_confirmation_string(self, tmp_path):
        """Returns confirmation string.

        Components
        ----------
        - how_parent: story_sim_start_world_session_tests
        """
        ctx = _make_ctx()
        result = start_world(str(tmp_path / "save"), ctx)
        assert "World opened" in result

    def test_seeds_from_default_world_by_default(self, tmp_path):
        """Seeds from default world by default.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_seeding_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert "position" in registrar.registry.component_types

    def test_seeds_from_given_scenario_dir(self, tmp_path):
        """Seeds from given scenario dir.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_seeding_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx, scenario_dir=str(LIVING_WORLD_DIR))
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        positions = registrar.view("position").to_pandas()
        assert "journaling_desk.journal" in positions["entity_id.display_alias"].values

    def test_stores_registrar_and_save_dir_for_session(self, tmp_path):
        """Stores registrar and save dir for session.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_session_tests
        """
        ctx = _make_ctx()
        save_dir = tmp_path / "save"
        start_world(str(save_dir), ctx)
        session = ctx.request_context.session
        assert _registrar_sessions.get_registrar(session) is not None
        assert _registrar_sessions._export_dirs[session] == save_dir

    def test_client_trace_path_is_recorded_when_given(self, tmp_path):
        """single_shared_trace_file: a connected client's own trace_path,
        threaded through so keyed_subagent can append to that same file.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_session_tests
        """
        ctx = _make_ctx()
        save_dir = tmp_path / "save"
        trace_path = tmp_path / "session_trace.jsonl"
        start_world(str(save_dir), ctx, client_trace_path=str(trace_path))
        session = ctx.request_context.session
        assert _registrar_sessions.get_trace_path(session) == trace_path

    def test_no_trace_path_recorded_when_omitted(self, tmp_path):
        """No trace path recorded when omitted.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_session_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        assert _registrar_sessions.get_trace_path(ctx.request_context.session) is None

    def test_does_not_reseed_an_already_populated_save_dir(self, tmp_path):
        """Does not reseed an already populated save dir.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_seeding_tests
        """
        save_dir = tmp_path / "save"
        ctx = _make_ctx()
        start_world(str(save_dir), ctx)
        update_registry("custom_entity:\n    - object:\n        type: thing\n", ctx=ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        n_objects = registrar.get("object").count().execute()

        ctx2 = _make_ctx()
        start_world(str(save_dir), ctx2)
        registrar = _registrar_sessions.get_registrar(ctx2.request_context.session)
        assert registrar.get("object").count().execute() == n_objects  # seed not merged again

    def test_first_open_loads_only_world_history_dir_when_present(self, tmp_path):
        """world_history/, world/, and the seed are all redundant with each
        other -- loading more than one at once risks silently discarding data.

        (YAML's last-key-wins on duplicate top-level keys replaces
        rather than merges.) world_history/ is the fullest, so it wins
        alone. Each directory can hold more than one yaml file (a
        save's author is free to split it up), so the loader must
        recurse into whichever it picks.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_loading_tests
        """
        save_dir = tmp_path / "save"
        save_dir.mkdir()
        (save_dir / "scenario.yaml").write_text("seed_only:\n    - object:\n        type: thing\n")
        (save_dir / "world").mkdir()
        (save_dir / "world" / "world.yaml").write_text("world_only:\n    - object:\n        type: thing\n")
        (save_dir / "world_history").mkdir()
        (save_dir / "world_history" / "a.yaml").write_text("history_a:\n    - object:\n        type: thing\n")
        (save_dir / "world_history" / "nested").mkdir()
        (save_dir / "world_history" / "nested" / "b.yaml").write_text(
            "history_b:\n    - object:\n        type: thing\n"
        )

        ctx = _make_ctx()
        start_world(str(save_dir), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert registrar.get_entity_id("history_a") is not None
        assert registrar.get_entity_id("history_b") is not None
        assert registrar.get_entity_id("world_only") is None
        assert registrar.get_entity_id("seed_only") is None

    def test_first_open_loads_only_world_dir_when_no_history_dir(self, tmp_path):
        """First open loads only world dir when no history dir.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_loading_tests
        """
        save_dir = tmp_path / "save"
        save_dir.mkdir()
        (save_dir / "scenario.yaml").write_text("seed_only:\n    - object:\n        type: thing\n")
        (save_dir / "world").mkdir()
        (save_dir / "world" / "world.yaml").write_text("world_only:\n    - object:\n        type: thing\n")

        ctx = _make_ctx()
        start_world(str(save_dir), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert registrar.get_entity_id("world_only") is not None
        assert registrar.get_entity_id("seed_only") is None

    def test_first_open_falls_back_to_recursive_glob_when_neither_dir_exists(self, tmp_path):
        """A pristine, never-yet-exported scenario_dir may be organized
        across several files at arbitrary depth -- everything under save_dir should still load.

        Components
        ----------
        - tests:
              value: core.start_world
        - how_parent: story_sim_start_world_loading_tests
        """
        save_dir = tmp_path / "save"
        save_dir.mkdir()
        (save_dir / "scenario.yaml").write_text("seed_a:\n    - object:\n        type: thing\n")
        (save_dir / "locations").mkdir()
        (save_dir / "locations" / "field.yaml").write_text("seed_b:\n    - object:\n        type: thing\n")

        ctx = _make_ctx()
        start_world(str(save_dir), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert registrar.get_entity_id("seed_a") is not None
        assert registrar.get_entity_id("seed_b") is not None


# view_registry / view_entity / update_registry


class TestRegistryTools:
    """The mounted registry tools against a real opened world."""
    pytestmark = pytest.mark.slow

    def test_get_registrar_errors_before_start_world(self):
        """Get registrar errors before start world.

        Components
        ----------
        - how_parent: story_sim_registry_view_tests
        """
        ctx = _make_ctx()
        with pytest.raises(ValueError, match="start_world"):
            _registrar_sessions.get_registrar(ctx.request_context.session)

    def test_view_registry_before_start_world_names_start_world_not_open_registry(self):
        """view_registry's instance is constructed with open_tool_name="start_world" (core.py).

        So the error it raises must point at start_world, the tool this
        server actually has, not emc2p's own open_registry (not mounted here).

        Components
        ----------
        - how_parent: story_sim_registry_view_tests
        """
        ctx = _make_ctx()
        with pytest.raises(ValueError, match="start_world") as exc_info:
            view_registry("position", ctx)
        assert "open_registry" not in str(exc_info.value)

    def test_view_registry_returns_markdown_table_of_positions(self, tmp_path):
        """View registry returns markdown table of positions.

        Components
        ----------
        - how_parent: story_sim_registry_view_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = view_registry("position", ctx)
        assert "player" in result

    def test_view_registry_delegates_to_registrar_view(self, tmp_path):
        """Not a reimplementation -- the same Registrar.view call
        iacs's own view_component tool wraps too.

        Components
        ----------
        - how_parent: story_sim_registry_view_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert view_registry("position", ctx) == (
            registrar.view("position").to_pandas().fillna("null").to_markdown()
        )

    def test_update_registry_merges_new_entity(self, tmp_path):
        """Update registry merges new entity.

        Components
        ----------
        - how_parent: story_sim_registry_write_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        n_before = registrar.get("object").count().execute()
        result = update_registry("new_thing:\n    - object:\n        type: thing\n", ctx=ctx)
        assert "Merged" in result
        assert registrar.get("object").count().execute() == n_before + 1

    def test_update_registry_rejects_bare_mapping_components(self, tmp_path):
        """A component written without the required leading `- ` (a bare
        mapping instead of a list) is silently ignored by iacs's own ETL.

        No error, no invalid_field row, no data merged -- a responder's
        write could appear to succeed while leaving the registry
        untouched, so update_registry raises instead of reporting
        success for it.

        Components
        ----------
        - how_parent: story_sim_write_shape_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        with pytest.raises(ValueError, match="car_a"):
            update_registry("car_a:\n    mass: 1500\n", ctx=ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert "mass" not in registrar.registry.component_types

    def test_update_registry_rejects_invented_component_type(self, tmp_path):
        """The recurring live-test bug this mechanically backstops: a weak
        model invents a plausible name (parked_at) instead of the real, declared one (position).

        Components
        ----------
        - how_parent: story_sim_write_type_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        with pytest.raises(ValueError, match="parked_at"):
            update_registry("car_a:\n    - parked_at: parking_spot_1\n", ctx=ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert "parked_at" not in registrar.registry.component_types

    def test_update_registry_suggests_close_match_for_typo(self, tmp_path):
        """Update registry suggests close match for typo.

        Components
        ----------
        - how_parent: story_sim_write_type_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        with pytest.raises(ValueError, match="positon.*position"):
            update_registry("car_a:\n    - positon:\n        x: 10\n        y: 0\n", ctx=ctx)

    def test_update_registry_allows_declared_but_previously_unused_component_type(self, tmp_path):
        """A real component type nothing has written to yet (declared in
        manifest/builtins.yaml, e.g. `mass`) must not be rejected as unknown.

        component_types alone only reflects data-bearing types -- checking
        only that would wrongly reject a declared-but-unused type (see
        iacs's own known_component_types).

        Components
        ----------
        - how_parent: story_sim_write_type_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = update_registry("car_a:\n    - mass:\n        value: 1500\n", ctx=ctx)
        assert "Merged" in result

    def test_update_registry_allows_unknown_type_defined_in_the_same_write(self, tmp_path):
        """Overriding the check is allowed, but only by actually defining the
        new component type inline -- the same shape builtins.yaml's own definitions use.

        Components
        ----------
        - how_parent: story_sim_write_type_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = update_registry(
            "brand_new_component:\n"
            "    - description: A freshly-declared component type.\n"
            "    - component_type\n"
            "    - field:\n"
            "        value:\n"
            "            description: Its one field.\n"
            "            type: str\n"
            "\n"
            "car_a:\n"
            "    - brand_new_component:\n"
            "        value: hello\n",
            ctx=ctx,
        )
        assert "Merged" in result

    def test_update_registry_accepts_legitimate_nested_entities(self, tmp_path):
        """A dict value isn't always the bare-mapping mistake.

        A nested entity (each sub-key its own child entity, e.g.
        tests/data/scenarios/move/scenario.yaml's journaling_desk) is
        a dict too, and must still be accepted.

        Components
        ----------
        - how_parent: story_sim_write_shape_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = update_registry(
            "desk:\n"
            "    data:\n"
            "        - note: just documentation, never its own entity\n"
            "    journal:\n"
            "        - object:\n"
            "            type: journal\n",
            ctx=ctx,
        )
        assert "Merged" in result
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert registrar.get_entity_id("desk.journal") is not None

    def test_update_registry_rejects_component_name_used_as_nested_entity_key(self, tmp_path):
        """The live-test bug this backstops: a component name used as a
        nested dict key (missing the leading `- ` that would make it a list item).

        Parses as "car_b has a nested child entity named position",
        not "attach a position component to car_b" -- structurally
        identical to
        test_update_registry_accepts_legitimate_nested_entities'
        genuine nesting, distinguished only by `position` being a
        real, already-declared component type.

        Components
        ----------
        - how_parent: story_sim_write_shape_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        with pytest.raises(ValueError, match="position"):
            update_registry("car_b:\n    position:\n        - x: 10\n          y: 0\n", ctx=ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert registrar.get_entity_id("car_b.position") is None

    def test_update_registry_accepts_correct_list_form_for_known_component(self, tmp_path):
        """Sanity check alongside the rejection above: the correct list
        form for the same component (`position` as a list item) must not be caught by the new check.

        Components
        ----------
        - how_parent: story_sim_write_shape_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = update_registry(
            "car_b:\n"
            "    - object:\n"
            "        type: car\n"
            "    - position:\n"
            "        x: 10\n"
            "        y: 0\n",
            ctx=ctx,
        )
        assert "Merged" in result

    def test_update_registry_records_a_speech_row_on_its_speaker(self, tmp_path):
        """A spoken line is a `speech` row on its speaker, declared in
        manifest/builtins.yaml, and every line stays in the collapsed export.

        Components
        ----------
        - how_parent: story_sim_registry_write_tests
        """
        ctx = _make_ctx()
        save_dir = tmp_path / "save"
        start_world(str(save_dir), ctx)
        for t, words in ((1.5, "Hello."), (2.5, "Over here.")):
            result = update_registry(
                f"player:\n    - speech:\n        start_time: {t}\n        text: {words}\n"
                f"        duration: 0.5\n        heard_by: owzek dolris\n", ctx=ctx)
            assert "Merged" in result
        world_text = (save_dir / "world" / "session.yaml").read_text()
        assert "Hello." in world_text and "Over here." in world_text

    def test_update_registry_records_a_material_and_what_is_made_of_it(self, tmp_path):
        """A material's restitution and stiffness live on its own entity
        (`material`), and a body or weapon names it through `made_of`, both
        declared in manifest/builtins.yaml.

        Components
        ----------
        - how_parent: story_sim_registry_write_tests
        """
        ctx = _make_ctx()
        save_dir = tmp_path / "save"
        start_world(str(save_dir), ctx)
        result = update_registry(
            "steel:\n    - material:\n        restitution: 0.85\n        stiffness: 5.0e6\n"
            "sword:\n    - made_of: steel\n", ctx=ctx)
        assert "Merged" in result
        world_text = (save_dir / "world" / "session.yaml").read_text()
        assert "restitution: 0.85" in world_text and "made_of" in world_text

    def test_instructions_ask_for_a_speech_row_per_line(self):
        """The server's instructions tell the host to record each line said as a `speech` row.

        Components
        ----------
        - how_parent: story_sim_registry_write_tests
        """
        assert "`speech` row" in server.instructions

    def test_update_registry_writes_collapsed_and_full_history_yaml(self, tmp_path):
        """Update registry writes collapsed and full history yaml.

        Components
        ----------
        - how_parent: story_sim_registry_write_tests
        """
        ctx = _make_ctx()
        save_dir = tmp_path / "save"
        start_world(str(save_dir), ctx)
        update_registry("door:\n    - description: first\n", ctx=ctx)
        update_registry("door:\n    - description: second\n", ctx=ctx)

        world_text = (save_dir / "world" / "session.yaml").read_text()
        assert "second" in world_text
        assert "first" not in world_text

        history_text = (save_dir / "world_history" / "session.yaml").read_text()
        assert "second" in history_text
        assert "first" in history_text

    def test_view_entity_returns_known_component_data(self, tmp_path):
        """View entity returns known component data.

        Components
        ----------
        - how_parent: story_sim_entity_view_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = view_entity("player", ctx)
        assert "object" in result

    def test_view_entity_reports_unknown_entity(self, tmp_path):
        """View entity reports unknown entity.

        Components
        ----------
        - how_parent: story_sim_entity_view_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        result = view_entity("nonexistent_xyz", ctx)
        assert "No data found" in result

    def test_view_entity_delegates_to_iacs_registrar_view_entity(self, tmp_path):
        """Not a reimplementation -- the same Registrar.view_entity call
        iacs's own view_entity tool wraps too.

        Components
        ----------
        - how_parent: story_sim_entity_view_tests
        """
        ctx = _make_ctx()
        start_world(str(tmp_path / "save"), ctx)
        registrar = _registrar_sessions.get_registrar(ctx.request_context.session)
        assert view_entity("player", ctx) == registrar.view_entity("player", format="markdown")


# Write log, retract, rewind


class TestTakingWritesBack:
    """The write log's own tools, on a real Postgres-backed save.

    Components
    ----------
    - how: How is taking a wrong write back checked, through to a reload of the save's files?
    - how_parent: story_sim_tool_surface_tests
    """

    def test_the_write_log_tools_are_mounted(self):
        """view_write_log, retract and rewind come from emc2p's sessions, and the instructions say when to use them."""
        tools = {t.name: t.description for t in server._tool_manager.list_tools()}
        for name in ("view_write_log", "retract", "rewind"):
            assert tools[name] == getattr(_registrar_sessions, name).__doc__
            assert name in server.instructions

    @pytest.mark.slow
    def test_a_rewind_winds_the_clock_back_and_survives_a_reload(self, tmp_path):
        """A rewound write leaves the views and the clock; a fresh schema loaded from the save's files agrees."""
        ctx = _make_ctx()
        session = ctx.request_context.session
        start_world(str(tmp_path / "save"), ctx)
        update_registry(f"{core.WORLD_CLOCK_ALIAS}:\n    - world_clock:\n        value: 5.0\n", ctx=ctx)
        registrar = _registrar_sessions.get_registrar(session)
        kept = int(registrar.write_log()["entry_id"].max())
        update_registry(
            f"{core.WORLD_CLOCK_ALIAS}:\n    - world_clock:\n        value: 9.0\n"
            "player:\n    - description: Turned to stone.\n    - mass:\n        value: null\n", ctx=ctx)
        assert core._next_time_stamp(registrar) == 9.0
        _registrar_sessions.rewind(session, kept, author="player")
        assert core._next_time_stamp(registrar) == 5.0
        assert "Turned to stone." not in view_entity("player", ctx)

        shutil.copytree(tmp_path / "save", tmp_path / "copy")
        fresh = _make_ctx()
        start_world(str(tmp_path / "copy"), fresh)
        reloaded = _registrar_sessions.get_registrar(fresh.request_context.session)
        log = registrar.write_log()["active"].tolist()
        assert reloaded.write_log()["active"].tolist() == [*log, True]  # start_world's own schema write follows
        assert core._next_time_stamp(reloaded) == 5.0
        assert "Turned to stone." not in view_entity("player", fresh)
        _registrar_sessions.retract(fresh.request_context.session, entries=[kept + 2])
        assert core._next_time_stamp(reloaded) == 9.0
        assert "Turned to stone." in view_entity("player", fresh)
