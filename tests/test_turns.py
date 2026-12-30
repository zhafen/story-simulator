"""Tests for story_simulator.turns: who gets a turn, when, and what a pause, a restart or a rewind leaves of it.

Everything goes through advance_simulation, with canned answers: a
model's character answers from `Table.answers`, and the test plays the
player and the host.

Components
----------
- how: How is Concordia's running of the turns checked?
- how_parent: story_sim_simulation_tests
"""

import asyncio
import json

import pytest

from conftest import _make_ctx, update_registry
from story_simulator import character, core, speech, turns
from story_simulator.mcp_server import advance_simulation, start_world

pytestmark = pytest.mark.slow

DRAWN = (0.15, 0.25)


class Table:
    """A small world to play at: characters, canned answers, and what happened.

    Components
    ----------
    - how: How is a whole scene played with nobody really asked?
    """

    def __init__(self, tmp_path, monkeypatch, **people):
        """`people` are alias=(type, x) or (type, x, played_by), all on a line."""
        self.save, self.answers, self.asked, self.prompts = tmp_path / "save", {}, [], {}
        (tmp_path / "empty").mkdir()
        self.ctx = _make_ctx()
        start_world(str(self.save), self.ctx, scenario_dir=str(tmp_path / "empty"))
        self.write("simulation_clock:\n    - random_seed: 7\n" + "".join(self.person(w, *p) for w, p in people.items()))

        async def answer(prompt, session, origin=None, character=""):
            """Give the next canned answer of `character`, else wait."""
            self.asked.append((self.now(), character))
            self.prompts[character] = prompt
            return (self.answers.get(character) or ["I wait."]).pop(0)

        monkeypatch.setattr("story_simulator.keyed_subagent.call_keyed_subagent", answer)
        self.result = None

    @staticmethod
    def person(who, kind, x, by="model"):
        """The rows of one character."""
        played = f"    - played_by: {{value: {by}, time: 0.0}}\n" if kind != "player" else ""
        return f"{who}:\n    - object: {{type: {kind}}}\n    - position: {{x: {x}, y: 0.0, z: 0.0, time: 0.0}}\n{played}"

    @property
    def registrar(self):
        """The open world."""
        return core.registrar_sessions.get_registrar(self.ctx.request_context.session)

    def now(self):
        """The world's clock."""
        return core._next_time_stamp(self.registrar)

    def write(self, text):
        """Write rows as the host does."""
        update_registry(text, ctx=self.ctx)

    def go(self, answer=None, **more):
        """Advance, answering the open question if there is an answer."""
        token = self.result["resume_token"] if answer is not None else None
        self.result = asyncio.run(advance_simulation(self.ctx, resume_token=token, answer=answer, **more))
        return self.result

    def settle(self, rows="", plan="Nothing else follows."):
        """Play the host for the turn now open: write its outcome and `rows`, and plan `plan`."""
        assert self.result["step"] == "resolve", self.result
        self.write(f"{self.result['event']}:\n    - event_state: {{value: complete}}\n" + rows)
        self.go("Done.")
        assert self.result["step"] == "plan", self.result
        return self.go(plan)

    def waiting(self, who):
        """`who`'s planned check-ins, as (alias, end)."""
        states = {r["alias"]: r.get("value") for r in character._rows(self.registrar, "event_state")}
        return [(a, end) for a, (_, end) in character._event_ends(self.registrar).items()
                if a.startswith(f"{who}_check_in_") and states.get(a) == "planned"]

    def reopen(self):
        """Open the same save in a new session, as a restarted server does."""
        self.ctx = _make_ctx()
        start_world(str(self.save), self.ctx)


def said(who, at, text, heard_by, kind="chat"):
    """A speech row."""
    return f"{who}:\n    - speech: {{start_time: {at}, text: \"{text}\", heard_by: {heard_by}, type: {kind}}}\n"


def test_a_greeting_gives_the_player_a_turn_before_the_greeter_acts_again(tmp_path, monkeypatch):
    """A newcomer 4 m off is greeted: their turn comes a reaction time after the line is over, and the greeter's older turn is gone.

    Components
    ----------
    - how: Does somebody spoken to get to answer first?
    """
    t = Table(tmp_path, monkeypatch, settler=("person", 0.0))
    t.write("settler_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.answers["settler"] = ["I dig.", '"Hello there."\ncontinue: settler in 5 s']
    t.go()
    # The settler is set to act at 9 s; the newcomer arrives, and each sees the other.
    r = t.settle(t.person("player", "player", 4.0), plan="continue: settler in 8 s")
    if r["step"] == "choose":
        t.go("I look around.")
        r = t.settle()
    assert "9 s is replaced" in t.prompts["settler"]
    greeting = t.now()
    assert (r["step"], r["event"][:7]) == ("resolve", "settler") and DRAWN[0] <= greeting - 1.0 <= DRAWN[1]
    asked_before = len(t.asked)
    r = t.settle(said("settler", greeting, "Hello there.", "player"))
    assert (r["step"], r["responder"], r["event"][:6]) == ("choose", "human", "player")
    assert DRAWN[0] <= t.now() - greeting - speech.speaking_time("Hello there.") <= DRAWN[1]
    assert "settler said something" in r["prompt"]
    assert len(t.asked) == asked_before  # the settler hasn't acted again
    # The turn set earlier (at 9 s) is gone: only the one just asked for waits.
    assert [round(end, 4) for _, end in t.waiting("settler")] == [round(greeting + 5, 4)]


def test_two_talkers_take_turns_a_reaction_time_apart(tmp_path, monkeypatch):
    """Two who answer every line never act twice in one instant, and the cap ends it when the player isn't there.

    Components
    ----------
    - how: Can a conversation stop the world's clock?
    """
    t = Table(tmp_path, monkeypatch, ann=("person", 0.0), bob=("person", 3.0))
    t.answers = {"ann": ['"Yes."'] * 20, "bob": ['"No."'] * 20}
    t.write("ann_check_in_1:\n    - event: {start_time: 0.0, duration: 0.2}\n    - event_state: {value: planned}\n")
    r = t.go()
    while r["status"] == "input_required":
        who = r["event"].split("_check_in_")[0]
        r = t.settle(said(who, t.now(), "Yes.", "bob" if who == "ann" else "ann"))
    times = [at for at, _ in t.asked]
    assert [w for _, w in t.asked] == (["ann", "bob"] * 20)[: len(t.asked)]
    assert all(DRAWN[0] - 1e-9 <= b - a - speech.speaking_time("Yes.") <= DRAWN[1] + 1e-9 for a, b in zip(times, times[1:]))
    assert len(t.asked) == 1 + character.MAX_GOD_WAKES_PER_ADVANCE
    assert r["status"] == "done"


def test_a_whisper_gives_a_turn_to_its_recipient_alone(tmp_path, monkeypatch):
    """Of two standing by, only the one whispered to gets a turn, and nobody else is told of it.

    Components
    ----------
    - how: Does a private word stay private?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0), bob=("person", 3.0))
    t.write("player_check_in_1:\n    - event: {start_time: 0.0, duration: 0.2}\n    - event_state: {value: planned}\n")
    t.go()
    t.go("I whisper to Ann.")
    r = t.settle(said("player", 0.2, "The well is dry.", "ann", "whisper"))
    assert r["event"] == "ann_check_in_1"
    assert not t.waiting("bob")
    assert "The well is dry." in t.prompts["ann"]
    r = t.settle()
    assert (r["status"], [w for _, w in t.asked]) == ("done", ["ann"])


def test_a_newer_turn_replaces_the_players(tmp_path, monkeypatch):
    """The player's turn at 9 s gives way to one for a line heard, which tells of the one lost.

    Components
    ----------
    - how: Can a character end up with two turns?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0))
    t.write("player_check_in_1:\n    - event: {start_time: 1.0, duration: 8.0}\n    - event_state: {value: planned}\n"
            "ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    r = t.settle(said("ann", 1.0, "Wait!", "player"))
    assert r["event"] == "player_check_in_2" and 0 < t.now() - 1.0 - speech.speaking_time("Wait!") < 0.3
    assert "9 s is replaced" in r["prompt"] and "continue: player in" in r["prompt"]
    assert [s["alias"] for s in r["scheduled_check_ins"]] == ["player_check_in_2"]
    r = t.go("I stop.")
    r = t.settle()
    assert r["status"] == "done"  # player_check_in_1 never comes
    states = {r["alias"]: r["value"] for r in character._rows(t.registrar, "event_state")}
    assert states["player_check_in_1"] == "interrupted"


def test_a_stream_of_talk_does_not_put_a_turn_off(tmp_path, monkeypatch):
    """Lines that keep coming faster than the player can react leave their turn a reaction time after the first.

    Components
    ----------
    - how: Does somebody who keeps noticing things still get to act?
    """
    crowd = [f"guest_{i}" for i in range(6)]
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), **{w: ("person", 2.0 + i) for i, w in enumerate(crowd)})
    t.write("guest_0_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    r = t.settle("".join(said(w, 1 + i / 10, "Look!", "player") for i, w in enumerate(crowd)))
    assert (r["step"], r["event"][:6]) == ("choose", "player")
    assert DRAWN[0] <= t.now() - 1.0 - speech.speaking_time("Look!") <= DRAWN[1]


def test_a_mask_narrows_what_gives_a_turn(tmp_path, monkeypatch):
    """With a mask of whispers and contacts, a chat line leaves the player's turn where it was; a contact doesn't.

    Components
    ----------
    - how: Can the player choose what interrupts?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0))
    t.write("player:\n    - attention_mask: {value: speech.whisper contact, time: 0.0}\n"
            "player_check_in_1:\n    - event: {start_time: 1.0, duration: 8.0}\n    - event_state: {value: planned}\n"
            "ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    r = t.settle(said("ann", 1.0, "Wait!", "player"), plan="continue: ann in 1 s")
    assert r["event"] == "ann_check_in_2" and t.waiting("player") == [("player_check_in_1", 9.0)]
    r = t.settle("player:\n    - collision: {time: 2.0, other: ann, body_part: arm}\n")
    assert r["event"] == "player_check_in_2" and "contact with ann" in r["prompt"]


@pytest.mark.parametrize("restart", [False, True])
def test_a_pause_outlives_a_restart(tmp_path, monkeypatch, restart):
    """Whoever's turns were waiting when the player was asked still wait after a restart, and nothing is noticed twice.

    Components
    ----------
    - how: Does a restart lose or repeat a turn?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0), bob=("person", 3.0))
    t.write("ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    # Heard by all now, and a second line foreseen for later.
    r = t.settle(said("ann", 1.0, "Look.", "player bob") + said("ann", 3.0, "There!", "player bob").removeprefix("ann:\n"))
    seen = []
    while r["status"] == "input_required" and len(seen) < 12:
        if restart:
            t.reopen()
        seen.append((r["step"], r["event"], round(t.now(), 4)))
        if r["step"] == "choose":
            r = t.go("I look.")
        else:
            r = t.settle()
    assert r["status"] == "done"
    chosen = [e for step, e, _ in seen if step == "resolve"]
    assert sorted(chosen) == ["bob_check_in_1", "bob_check_in_2", "player_check_in_1", "player_check_in_2"]
    over = speech.speaking_time("Look.")  # as long as "There!"
    assert all(1.0 < at - over < 1.3 or 3.0 < at - over < 3.3 for _, _, at in seen)


def test_a_rewind_takes_the_waiting_turns_back(tmp_path, monkeypatch):
    """Rewound during a pause to before a line was said, the turns it gave are gone and the one it replaced is back.

    Components
    ----------
    - how: Does undoing what was said undo the turns that came of it?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0))
    t.write("player_check_in_1:\n    - event: {start_time: 1.0, duration: 8.0}\n    - event_state: {value: planned}\n"
            "ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    before = _latest(t)
    r = t.settle(said("ann", 1.0, "Wait!", "player"))
    assert r["event"] == "player_check_in_2"
    core.registrar_sessions.rewind(t.ctx.request_context.session, before)
    assert (t.now(), t.waiting("player")) == (1.0, [("player_check_in_1", 9.0)])
    r = t.go()  # asked again: the same turn, still open
    assert (r["event"], r["step"]) == ("ann_check_in_1", "resolve")
    r = t.settle()
    assert (r["event"], t.now()) == ("player_check_in_1", 9.0)


def _latest(t):
    """The newest write-log entry.

    Components
    ----------
    - how: How is the moment to rewind to found?
    """
    return int(t.registrar.registry.write_log()["entry_id"].max())


def test_whoever_sits_out_gets_no_turns_and_loses_the_waiting_one(tmp_path, monkeypatch):
    """Someone nobody plays is passed over, for what they planned and for what they would have noticed.

    Components
    ----------
    - how: Is somebody left out of the scene left out of the turns?
    """
    t = Table(tmp_path, monkeypatch, ann=("person", 0.0), bob=("person", 2.0, "nobody"))
    t.write("bob_check_in_1:\n    - event: {start_time: 0.0, duration: 0.5}\n    - event_state: {value: planned}\n"
            "ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    r = t.go()
    assert (r["event"], t.waiting("bob")) == ("ann_check_in_1", [])
    assert t.settle(said("ann", 1.0, "Bob?", "bob"))["status"] == "done"


def test_the_end_of_an_event_gives_those_involved_a_turn(tmp_path, monkeypatch):
    """A walk that ends gives the walker a turn a reaction time later, and nobody else.

    Components
    ----------
    - how: Does somebody arriving get to go on?
    """
    t = Table(tmp_path, monkeypatch, ann=("person", 0.0), bob=("person", 2.0))
    t.write("ann_walk:\n    - event: {start_time: 0.0, duration: 4.0}\n    - event_state: {value: planned}\n    - involved_entity: ann\n")
    r = t.go()
    assert (r["event"], r["step"], t.now()) == ("ann_walk", "resolve", 4.0)
    r = t.settle()
    assert r["event"] == "ann_check_in_1" and 4.0 < t.now() < 4.3
    assert t.settle()["status"] == "done" and [w for _, w in t.asked] == ["ann"]


def test_nothing_private_reaches_concordias_missed_events(tmp_path, monkeypatch):
    """Concordia would show everyone what others wait for and what was whispered to them; the scheduler keeps none of it.

    Components
    ----------
    - how: Can Concordia's own bookkeeping give away a secret?
    """
    games = []
    keep = turns.Game.load
    monkeypatch.setattr(turns.Game, "load", lambda self: (games.append(self), keep(self))[1])
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0), bob=("person", 3.0))
    t.write("bob_check_in_1:\n    - event: {start_time: 0.0, duration: 0.2}\n    - event_state: {value: planned}\n")
    t.go()
    t.settle(said("bob", 0.2, "Between us.", "ann", "whisper"))
    assert games and all(not any(g.scheduler.get_state()["pending"].values()) for g in games)


def test_state_is_one_row_of_json(tmp_path, monkeypatch):
    """What the next call needs besides the planned turns is on simulation_clock, and a line still to come is in it.

    Components
    ----------
    - how: Where does Concordia's state live between two calls?
    """
    t = Table(tmp_path, monkeypatch, ann=("person", 0.0), bob=("person", 2.0))
    t.write("ann_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - event_state: {value: planned}\n")
    t.go()
    t.write("bob_check_in_1:\n    - event: {start_time: 0.0, duration: 2.0}\n    - event_state: {value: planned}\n")
    t.settle(said("ann", 7.0, "Later.", "bob"))
    state = json.loads(t.registrar.safe_view_current("turn_state.value", core.WORLD_CLOCK_ALIAS).to_scalar())
    assert [(e["timestamp"], e["tag"]) for e in state["queue"]] == [(str(7.0 + speech.speaking_time("Later.")), "speech.chat.ann")]
    assert state["sight"] == {"ann": ["bob"], "bob": ["ann"]}


@pytest.mark.parametrize("words", [
    "I tell Bob: hello",
    'I turn round.\n"Bob: you go left.\nPlayer: you stay here.\nann: that is me."\nbob: he nods, I think.\n\nThen I wait.',
])
def test_a_reply_that_names_others_is_settled_whole(tmp_path, monkeypatch, words):
    """Whoever gives it, a reply with names, colons and line breaks reaches the host uncut, and its speech every hearer.

    Components
    ----------
    - how: Can naming somebody cut a reply short?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0), bob=("person", 3.0))
    t.answers["ann"] = [words]
    t.write("ann_check_in_1:\n    - event: {start_time: 0.0, duration: 0.2}\n    - event_state: {value: planned}\n")
    r = t.go()
    assert r["event"] == "ann_check_in_1" and words in r["prompt"]
    line = json.dumps(words)  # a double-quoted YAML string too
    r = t.settle(f"ann:\n    - speech: {{start_time: 0.2, text: {line}, heard_by: player bob, type: chat}}\n")
    asked = 0
    while r["status"] == "input_required" and asked < 4:
        asked += 1
        if r["step"] == "choose":
            r = t.go(words)
            assert r["event"].startswith("player") and words in r["prompt"]
        r = t.settle()
    assert words in t.prompts["bob"]


def test_an_attempt_is_no_event_until_it_is_judged(tmp_path, monkeypatch):
    """A blow that is only said to land gives nobody a turn; one the host records as a contact does.

    Components
    ----------
    - how: Can an action succeed just because somebody said so?
    """
    t = Table(tmp_path, monkeypatch, ann=("person", 0.0), bob=("person", 2.0))
    t.answers["ann"] = ["I hit Bob and he falls."] * 2
    t.write("ann_check_in_1:\n    - event: {start_time: 0.0, duration: 0.2}\n    - event_state: {value: planned}\n")
    t.go()
    r = t.settle(plan="It misses.\ncontinue: ann in 1 s")
    assert (r["event"], t.waiting("bob"), "bob" in t.prompts) == ("ann_check_in_2", [], False)
    r = t.settle("bob:\n    - collision: {time: 1.7, other: ann, body_part: arm}\n")  # it takes half a second to land
    assert r["event"] == "bob_check_in_1" and 1.7 < t.now() < 2.0


def test_a_line_is_noticed_once_it_is_over_and_heard_in_part_before(tmp_path, monkeypatch):
    """The hearer's turn comes a reaction time after a line's end; one who acts during it knows only the words so far.

    Components
    ----------
    - how: Is a line heard as it is said and not all at once?
    """
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0), bob=("person", 3.0))
    t.write("player:\n    - speech: {start_time: 0.0, duration: 4.0, text: \"Ann and Bob, would you both come and look at this bread\", heard_by: ann bob}\n"
            "bob_check_in_1:\n    - event: {start_time: 0.0, duration: 1.0}\n    - object: {type: event}\n"
            "    - event_state: {value: planned}\n    - involved_entity: bob\n")
    t.go()
    assert t.asked[0] == (1.0, "bob")
    assert 'Still speaking' in t.prompts["bob"] and '- player: "Ann and' in t.prompts["bob"] and "bread" not in t.prompts["bob"]
    while not any(who == "ann" for _, who in t.asked):
        t.settle("")
    at = next(at for at, who in t.asked if who == "ann")
    assert 4.0 + DRAWN[0] <= at <= 4.0 + DRAWN[1]
    assert "bread" in t.prompts["ann"]


def test_lines_can_still_be_delivered_at_once(tmp_path, monkeypatch):
    """With STORY_SIM_INSTANT_SPEECH=yes the hearer has the whole line, and a turn, a reaction time after its start.

    Components
    ----------
    - how: Does the setting for instant delivery bring the old rule back?
    """
    monkeypatch.setenv("STORY_SIM_INSTANT_SPEECH", "yes")
    t = Table(tmp_path, monkeypatch, player=("player", 0.0), ann=("person", 2.0))
    t.write("player:\n    - speech: {start_time: 0.0, duration: 4.0, text: Come and look at this bread, heard_by: ann}\n")
    t.go()
    assert t.asked[0][1] == "ann" and DRAWN[0] <= t.asked[0][0] <= DRAWN[1]
    assert "look at this bread" in t.prompts["ann"] and "start another yet:\n- player" in t.prompts["ann"]
    monkeypatch.setenv("STORY_SIM_INSTANT_SPEECH", "maybe")
    with pytest.raises(ValueError, match="yes or no"):
        t.settle()
