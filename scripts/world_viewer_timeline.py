"""Read a save's full history into what the world viewer's chat and event views show.

Spoken lines are `speech` rows on their speakers (`chat_lines` reads
them directly). Saves from before that component, with no speech rows at
all, fall back to `speech_lines`, which scrapes them from prose: they are quoted inside
check-in `outcome` prose, each planned line followed by its syllable
count ("..." (21 syllables, ...)), the only reliable marker of a line
actually started. The same line is retold in other fighters' check-ins,
so its speaker is decided by a vote across every retelling, and what
was really heard (a line cut off by the speaker's next line or a stop)
comes from the fragments the outcomes quote with a dash ("Th—").
Speech runs at about 4.5 syllables per second, as the outcomes assume.
Text-chat messages (instant proximity text chat, no speaking duration)
are quoted as 'Text-chat message from NAME (thread "TOPIC"; ...) sent at
... (world W s): "words"', naming their sender, so they need no vote; they
are read with no syllables and no duration, and keep their thread topic.

Components
----------
- how: How does the world viewer turn a save's history into a conversation and a change log?
- how_parent: scripts.build_world_viewer.build
"""

from __future__ import annotations

import base64
import gzip
import json
import re
from collections import Counter


SYLLABLES_PER_S = 4.5
LINE = re.compile(r'"([^"]{2,3000}?)"\s*\((\d+) syllables?')  # a 184-syllable line runs past 700 characters
CHAT = re.compile(r'[Tt]ext-chat message from ((?:[Tt]he )?\w+) \(thread "([^"]+)"[^"]{0,200}?: "([^"]{1,600}?)"')
FRAGMENT = re.compile(r'"([^"]{1,80}?)—"|stopped after "([^"]{1,40})"')


def _patterns(people: list[str]) -> tuple[re.Pattern, re.Pattern, re.Pattern, re.Pattern]:
    """The prose patterns for these speakers' names: a speaking verb's subject, who a passage is about, a bare name,
    and the quote mark closing a first-person choice (followed by third-person narration)."""
    who = "|".join(map(re.escape, sorted(people, key=len, reverse=True)))
    subject = re.compile(rf"\b({who}|[Tt]he player|[Tt]he newcomer|[Hh]e|[Ss]he|[Tt]hey)\b"
                         r"(?=(?:(?!\. |[\";]).){0,160}?\b(?:begins?|began|starts?|speaks?|says?|said|saying|stopped)\b)")
    # Who a stretch of outcome prose is about: a person opening a sentence, or one whose choice it turns to.
    topic = re.compile(rf"(?:^|[.:;!?] |\(simultaneous poll\): )(?:Then,? |After [^,]{{0,40}}, )?({who}|[Tt]he newcomer|[Tt]he player)\b(?!'s (?!own|choice))"
                       rf"|\b({who}|newcomer|player)'s (?:own )?(?:t = [\d.]+ s )?choice")
    own_end = re.compile(rf'"(?=\)|\s+(?:They|She|He|From|After|Her|His|Their|The|{who})\b)')
    return subject, topic, re.compile(rf"\b({who})\b"), own_end


def _final_outcome(rows: list[dict]) -> str:
    """The outcome row that stands: one that says it supersedes the others, else the last."""
    outs = [str(r["outcome"].get("value") or "") for r in rows if isinstance(r.get("outcome"), dict)]
    return ([o for o in outs if "supersedes" in o[:200]] or outs or [""])[-1]


def _mask_own_words(text: str, own_end: re.Pattern) -> str:
    """Blank out each first-person choice quoted "in X's own words", so names inside it aren't read as narration.

    The quote nests the spoken line in its own quotes, so it ends at the first
    quote mark followed by third-person narration, not at the next quote mark.
    """
    out = text
    for m in re.finditer(r'own words: "', text):
        end = own_end.search(text, m.end())
        if end:
            out = out[:m.end()] + " " * (end.start() - m.end()) + out[end.start():]
    return out


def speech_lines(history: dict[str, list[dict]], world: dict, names: dict[str, str], bout_start: float = 0.0) -> list[dict]:
    """Return every spoken line and text-chat message found in check-in outcomes: speaker, world start time, words, what was heard.

    `names` maps each possible speaker's id to the name the prose calls them
    by (the player is also "the newcomer"); `bout_start` is the world time
    of bout t = 0, which outcomes count their times from. A line with no
    world time beside it starts at its speaker's own check-in. A text-chat
    message is marked `chat` with its thread `topic`, and lasts no time; two
    senders' identical messages ("7") stay separate.

    Components
    ----------
    - how: How are spoken lines, with who said them, when, and how much was heard, read from check-in outcomes?
    """
    pron = {a: str((c.get("gender") or {}).get("pronouns") or "they/them").split("/")[0].lower() for a, c in world.items()}
    ids = {n.lower(): a for a, n in names.items()} | {"newcomer": "player", "player": "player"}
    SUBJECT, TOPIC, NAME, OWN_END = _patterns([n for a, n in names.items() if a != "player"])
    checkins = []
    for a, rows in history.items():
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict)]
        owner = a.split("_check_in_")[0] if "_check_in_" in a else None
        text = _final_outcome(rows)
        if ev and text and owner in names:
            checkins.append((float(ev[-1].get("start_time") or 0) + float(ev[-1].get("duration") or 0), a, owner, text))
    checkins.sort()

    def who_is(word: str) -> str | None:
        return ids.get(word.lower().removeprefix("the "))

    def resolve(text: str, at: int, owner: str) -> tuple[str | None, int]:
        """Who speaks the line quoted at `at`, and how sure (3 named as the subject, 1 by pronoun)."""
        before = text[:at]
        subj = list(SUBJECT.finditer(before[-320:]))
        if not subj:
            return None, 0
        word = subj[-1].group(1)
        if who_is(word):
            return who_is(word), 3
        # A pronoun. Before the outcome first turns to someone else's choice, it is the check-in's own
        # fighter's; after, the latest person it fits who opens a sentence or whose choice it turned to.
        topics = [(m.start(), who_is(m.group(1) or m.group(2)), bool(m.group(2))) for m in TOPIC.finditer(_mask_own_words(before, OWN_END))]
        cues = [p for p, _, cue in topics if cue]
        fits = lambda a: a and pron.get(a) == word.lower()
        if not cues and fits(owner):
            return owner, 1
        for p, a, _ in reversed(topics):
            if p >= (cues[-1] if cues else 0) and fits(a):
                return a, 1
        return (owner, 1) if fits(owner) else (None, 0)

    found: dict[str, dict] = {}
    for t, cid, owner, text in checkins:
        for m in LINE.finditer(text):
            words, syl = m.group(1).strip(), int(m.group(2))
            who, sure = resolve(text, m.start(), owner)
            tail = text[max(0, m.start() - 200):m.start()]
            world_t = re.findall(r"world ([\d.]+) s\)?[^\"]{0,120}$", tail)
            rec = found.setdefault(words, {"words": words, "syllables": syl, "votes": Counter(), "times": [], "seen": []})
            if who:
                rec["votes"][who] += sure
            if world_t:
                rec["times"].append(float(world_t[-1]))
            rec["seen"].append((t, owner))
        for m in CHAT.finditer(text):
            who, words = who_is(m.group(1)), m.group(3).strip()
            world_t = re.findall(r"world ([\d.]+) s\)", m.group(0))
            if who:
                rec = found.setdefault(f"chat|{who}|{words}", {"words": words, "syllables": 0, "votes": Counter({who: 3}),
                                                              "times": [], "seen": [], "topic": m.group(2)})
                rec["times"] += [float(world_t[-1])] if world_t else []
                rec["seen"].append((t, owner))
    out = []
    for words, rec in found.items():
        words = rec["words"]
        if not rec["votes"]:
            continue
        who = rec["votes"].most_common(1)[0][0]
        own = [t for t, o in rec["seen"] if o == who]
        start = Counter(round(v, 4) for v in rec["times"]).most_common(1)[0][0] if rec["times"] else min(own or [rec["seen"][0][0]])
        out.append({"who": who, "name": names.get(who, who), "t": start, "words": words, "syllables": rec["syllables"],
                    "dur": round(rec["syllables"] / SYLLABLES_PER_S, 3), "heard": None,
                    **({"chat": True, "topic": rec["topic"]} if "topic" in rec else {})})
    _mark_cutoffs(out, [(c[0], c[3]) for c in checkins], ids, NAME, bout_start)
    out.sort(key=lambda r: (r["t"], r["name"]))
    return out


def chat_lines(history: dict[str, list[dict]], world: dict, names: dict[str, str], bout_start: float = 0.0) -> list[dict]:
    """Return the save's lines from its `speech` rows, in the shape speech_lines gives; with none, speech_lines' own reading.

    A row's owner is its speaker; a row with no duration is an older text-chat
    message (`chat`, its thread as `topic`), lasting no time; a row of
    type whisper gets its recipients (heard_by but the speaker) as `to`;
    one of type shout gets `shout` set.

    Components
    ----------
    - how: How does the viewer read spoken lines from the speech component, falling back to prose for older saves?
    - how_parent: scripts.build_world_viewer.timeline
    """
    out = []
    for who, rows in history.items():
        for r in rows:
            sp = r.get("speech")
            if not isinstance(sp, dict) or sp.get("start_time") is None:
                continue
            dur = sp.get("duration")
            line = {"who": who, "name": names.get(who, who), "t": float(sp["start_time"]), "words": str(sp.get("text") or ""),
                    "syllables": round(float(dur or 0) * SYLLABLES_PER_S), "dur": float(dur or 0), "heard": sp.get("heard")}
            if dur is None:
                line |= {"chat": True, "topic": sp.get("thread")}
            elif sp.get("thread"):
                line["topic"] = sp["thread"]
            if sp.get("type") == "whisper":
                line["to"] = [a for a in str(sp.get("heard_by") or "").split() if a != who]
            elif sp.get("type") == "shout":
                line["shout"] = True
            out.append(line)
    if not out:
        return speech_lines(history, world, names, bout_start)
    out.sort(key=lambda r: (r["t"], r["name"]))
    return out


def player_view(lines: list[dict], names: dict[str, str], player: str = "player") -> list[dict]:
    """Return the lines the player may see: open ones, and whispers to or from them, labelled.

    A whisper the player is party to gets `whisper` set to "whisper to X"
    (their own) or "whisper from X"; whispers between others are dropped.

    Components
    ----------
    - how: How does the viewer show only the player's own whispers?
    - how_parent: scripts.build_world_viewer.timeline
    """
    out = []
    for line in lines:
        to = line.get("to")
        if to is not None:
            if line["who"] == player:
                line = line | {"whisper": "whisper to " + ", ".join(names.get(a, a) for a in to)}
            elif player in to:
                line = line | {"whisper": "whisper from " + line["name"]}
            else:
                continue
        out.append(line)
    return out


def private_thought(alias: str, component: str, value) -> bool:
    """Whether a row is what another character thinks, or has made a memory of in play (that one has a time). No tab shows it, not even Debug.

    Components
    ----------
    - how: How do other characters' private thoughts stay out of the viewer?
    - how_parent: scripts.build_world_viewer.timeline
    """
    kind = component.split()[0]
    return alias != "player" and isinstance(value, dict) and (kind == "thought" or kind == "memory" and value.get("time") is not None)


def kept_from_player(alias: str, component: str, value) -> bool:
    """Whether the player may not read this row: a paused turn's stored answers (choices not yet
    played), a whisper the player neither sent nor received, another character's private thought, or the host's note on an enemy's turn, which tells what it was after and could not pay for.

    Components
    ----------
    - how: How do other characters' whispers and unplayed choices stay out of the viewer?
    - how_parent: scripts.build_world_viewer.timeline
    """
    if component.split()[0] in ("pending_resolution", "turn_state"):
        return True
    if private_thought(alias, component, value):
        return True
    if component.split()[0] == "outcome" and alias.startswith("enemy_") and "_check_in_" in alias:
        return True
    return (isinstance(value, dict) and value.get("type") == "whisper" and alias != "player"
            and "player" not in str(value.get("heard_by") or "").split())


# An amount of energy in prose ("600 -> 134 J"), or a quoted line, which is left alone.
_JOULES = re.compile(r'"[^"]*"|\d[\d.]*(?:\s*(?:->|to|of)\s*\d[\d.]*)*\s*J\b')

# A strike's figures in prose, from which its energy follows ("moving mass 4.024 kg ... landing at world 494.7388 s").
_STRIKE_FIGURES = re.compile(r"\(?moving mass [^\"]*?landing (?:at world |[\d.]+ s later at world )[\d.]+ s")


def without_offense(rows: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The rows with other characters' offense taken out: what they have in store and what they put into an action.

    Their `character_energy` keeps the binding, which is open to see, and
    loses `store` and `capacity`; amounts in joules in the prose of their
    check-ins become "? J", except in quoted speech, and the mass, speed
    and landing time given for a strike go too. An action of theirs
    still under way is left out, since its exact landing time tells its
    energy; it appears once it is over.

    Components
    ----------
    - how: How does another character's offense stay out of the viewer?
    - how_parent: scripts.build_world_viewer.timeline
    """
    def own(alias: str) -> bool:
        return alias == "player" or alias.startswith("player_")

    def cleaned(alias: str, component: str, value):
        if not isinstance(value, dict) or own(alias):
            return value
        if component == "character_energy":
            return {k: v for k, v in value.items() if k not in ("store", "capacity")}
        if "_check_in_" in alias and component in ("outcome", "description") and isinstance(value.get("value"), str):
            value = value | {"value": _STRIKE_FIGURES.sub("its speed and landing time not shown", value["value"])}
            return value | {"value": _JOULES.sub(lambda m: m[0] if m[0][0] == '"' else "? J", value["value"])}
        return value

    def under_way(alias: str, rs: list[dict]) -> bool:
        states = [r["event_state"].get("value") for r in rs if isinstance(r.get("event_state"), dict)]
        return not own(alias) and "_check_in_" not in alias and bool(states) and "planned" in states and not (
            {"complete", "interrupted"} & set(states))

    return {a: [{c: cleaned(a, c, v) for c, v in r.items()} for r in rs] for a, rs in rows.items() if not under_way(a, rs)}


def _mark_cutoffs(lines: list[dict], texts: list[tuple[float, str]], ids: dict[str, str], name: re.Pattern, bout_start: float) -> None:
    """Set each line's `heard` to the fragment the outcomes say was all that was heard, if it was cut off.

    A fragment belongs to a line it opens that is quoted shortly before it
    ('began to say "The first is paid." ... only "Th—" was heard') or, failing
    that, to one whose speaker the same clause names ('Owzek stopped after
    "I'll"'), among lines already started by the time of that check-in.
    """
    for when, text in texts:
        for m in FRAGMENT.finditer(text):
            frag = m.group(1) or m.group(2)
            pre, post = text[max(0, m.start() - 40):m.start()], text[m.end():m.end() + 16]
            cut = m.group(2) or re.search(r"only|stop|heard", pre + post)
            if not cut or not frag.strip() or post.startswith(" (planned"):  # a line still under way, not cut
                continue
            cands = [r for r in lines if r["words"].startswith(frag) and len(frag) < len(r["words"]) and r["t"] <= when + 0.25]
            near = text[max(0, m.start() - 700):m.start()]
            quoted = sorted((near.rfind('"' + r["words"] + '"'), id(r), r) for r in cands)
            quoted = [quoted[-1][2]] if quoted and quoted[-1][0] >= 0 else []
            if not quoted:  # the line each named speaker had most recently begun
                clause = re.split(r"[;:]|\. ", text[max(0, m.start() - 160):m.start()])[-1]
                named = {ids.get(n.lower()) for n in name.findall(clause)}
                said = re.findall(r"t = ([\d.]+) s", text[max(0, m.start() - 160):m.start()])  # when they stopped
                by = float(said[-1]) + bout_start + 1e-3 if said else when + 0.25
                latest = {}
                for r in cands:
                    if r["who"] in named and r["t"] <= by and r["t"] >= latest.get(r["who"], {"t": -1})["t"]:
                        latest[r["who"]] = r
                quoted = list(latest.values())
            for r in quoted:
                if r["heard"] is None or len(frag) < len(r["heard"]):
                    r["heard"] = frag


EPS = 1e-4  # world times are written with float noise (104.30300000000001 vs 104.303)


def event_spans(history: dict[str, list[dict]]) -> dict[str, tuple[float, float, set[str], set[str]]]:
    """Return each event's world-time span (start, start + duration), the entities it involves, and those its rows name.

    A check-in (`NAME_check_in_N`) also involves its owner, whose rows its
    resolution writes, whether or not an `involved_entity` row names them.
    Named entities are the other entity ids written in the event's own rows
    (its description, outcome, resolution notes), such as a thing it made.

    Components
    ----------
    - how: How does the viewer know when each event ran and which entities it touched?
    - how_parent: scripts.world_viewer_timeline.registry_log
    """
    ids, spans = set(history), {}
    for alias, rows in history.items():
        ev = [r["event"] for r in rows if isinstance(r.get("event"), dict) and r["event"].get("start_time") is not None]
        if not ev:
            continue
        start = float(ev[-1]["start_time"])
        involved = {r["involved_entity"] for r in rows if isinstance(r.get("involved_entity"), str)}
        if "_check_in_" in alias:
            involved.add(alias.split("_check_in_")[0])
        named = (set(re.findall(r"[A-Za-z0-9_]+", json.dumps(rows, default=str))) & ids) - involved - {alias}
        spans[alias] = (start, start + float(ev[-1].get("duration") or 0), involved, named)
    return spans


def owning_event(alias: str, t: float | None, spans: dict[str, tuple[float, float, set[str], set[str]]]) -> str | None:
    """Return the event a row of `alias` at world time `t` belongs to, or None if none can be told.

    The rule, best key first:
    1. A row on an event entity is that event's own: the one explicit link
       the save records (no other row names the event that wrote it).
    2. Else an event that involves the row's entity and whose span holds its
       time (to within EPS): the one ending at that time first (a check-in's
       resolution writes its rows at its end, when the next only begins),
       then the shortest (a check-in rather than the bout around it), then
       by id.
    3. Else the same among events whose own rows name the entity's id (a
       thing a check-in made, which it doesn't list as involved).
    4. Else, if the time falls in a gap between events involving the entity,
       the last of them to end before it: its resolution laid out what
       happens until the entity's next event (a hop's positions between
       polls).
    A row with no time, or none of these, is None (the Unplaced card).

    Components
    ----------
    - how: How is each registry row matched to the event that wrote it?
    - how_parent: scripts.world_viewer_timeline.registry_log
    """
    if alias in spans:
        return alias
    if t is None:
        return None
    for k in (2, 3):
        hits = [(abs(end - t) > EPS, end - start, e) for e, (start, end, *sets) in spans.items()
                if alias in sets[k - 2] and start - EPS <= t <= end + EPS]
        if hits:
            return min(hits)[2]
    mine = [(start, end, e) for e, (start, end, inv, _) in spans.items() if alias in inv]
    before = [(end, e) for start, end, e in mine if end < t]
    if before and any(start > t for start, _, _ in mine):
        return max(before)[1]
    return None


def current_value_types(world: dict[str, list[dict]], history: dict[str, list[dict]]) -> list[str]:
    """Return the component types the save's collapsed export cuts to one current row per entity, as the Data tab does.

    A type is a current value (time_dimension'd) exactly when some entity
    has more of its rows in world_history/ than in the collapsed world/;
    any other type keeps every row in both, so cutting it would be wrong,
    and a time_dimension'd type no entity has restated needs no cutting.
    Read from the two exports rather than the schema, so it needs no
    registry and always matches what world/ shows at the latest time.

    Components
    ----------
    - how: How does the Data tab know which components show only their latest row?
    - how_parent: scripts.build_world_viewer.timeline
    """
    def counts(rows: dict[str, list[dict]]) -> Counter:
        return Counter((alias, comp) for alias, rs in rows.items() for r in rs for comp in r)
    now, ever = counts(world), counts(history)
    return sorted({comp for (alias, comp), k in ever.items() if k > now.get((alias, comp), 0)})


def page_row(alias: str, comp: str, v) -> list:
    """Return a history row as the page lists it: [entity, component, time or None, fields].

    Components
    ----------
    - how: How is one registry row written for the page?
    - how_parent: world_viewer_timeline.registry_log
    """
    if comp == "sprite" and isinstance(v, dict):
        v = {k: (f"{len(str(x).split())} rows of pixels" if k in ("pixels", "left", "side", "back") else x) for k, x in v.items()}
    t = v.get("start_time" if comp == "speech" else "time") if isinstance(v, dict) else None
    fields = {k: x for k, x in v.items() if k != "time"} if isinstance(v, dict) else {"value": v}
    return [alias, comp, None if t is None else round(float(t), 6), fields]


def registry_log(history: dict[str, list[dict]], gone: dict[str, list[dict]] | None = None) -> str:
    """Return every history row as [entity, component, time or None, fields, event or None], gzipped and base64'd for the page.

    The retracted rows, `gone`, follow with a sixth item, 1. They may
    belong to an event itself retracted; the others never do.

    The page inflates it with the browser's own DecompressionStream, which
    keeps the page several times smaller than the rows as plain JSON.
    Sprite pixel grids are replaced by their size, being unreadable as text.
    Each row's event is the one `owning_event` places it in, which the
    Events tab shows it under.

    Components
    ----------
    - how: How does the viewer carry every registry row, with its world time and its event, in one page?
    """
    spans = event_spans(history)
    gone_spans = {**event_spans(gone), **spans} if gone else {}
    rows = []
    for alias, rs, own, mark in [*((a, rs, spans, []) for a, rs in history.items()), *((a, rs, gone_spans, [1]) for a, rs in (gone or {}).items())]:
        for r in rs:
            for comp, v in r.items():
                row = page_row(alias, comp, v)
                rows.append([*row, owning_event(alias, row[2], own), *mark])
    data = json.dumps(rows, separators=(",", ":"), default=str).encode()
    return base64.b64encode(gzip.compress(data, 9, mtime=0)).decode()
