"""How long lines take to say, what was heard of them, and when.

Saying a line out loud takes `speaking_time`. Everyone in reach hears it
word by word (`so_far`) and has heard it once it is over, which is when
they notice it (all at once instead with `config.instant_speech`). Its
speaker can't start another until then
(`time_speech`). The player and the model-driven characters follow the
same rule.

A `speech` row's duration is filled in as it is written, so rows from
before this rule (no duration) are heard at once.

Components
----------
- how: How is talk put on the world's clock?
- how_parent: story_sim_talk_takes_time
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

import yaml

from story_simulator.config import instant_speech

SYLLABLES_PER_S = 4.5
# What that rate comes to in the characters' own lines, for the prompt.
WORDS_PER_S = 3.7


class Spoken(NamedTuple):
    """When a line's speaker is free to start another, the words heard, and whether it was cut off.

    Components
    ----------
    - how: How is a line that was cut off told from a whole one?
    """

    end: float
    text: str
    cut: bool


def syllables(text: str) -> int:
    """About how many syllables `text` has: vowel groups per word, less a silent e; one per digit.

    Components
    ----------
    - how: How is the length of a line counted?
    """
    count = 0
    for word in re.findall(r"[a-z]+(?:'[a-z]+)?|\d", text.lower()):
        groups = len(re.findall(r"[aeiouy]+", word))
        if groups > 1 and re.search(r"[^aeiouyl]e$", word):
            groups -= 1
        count += max(1, groups)
    return count


def speaking_time(text: str) -> float:
    """Seconds saying `text` takes, at SYLLABLES_PER_S.

    Components
    ----------
    - how: How long does a line take to say?
    """
    return round(syllables(text) / SYLLABLES_PER_S, 4)


def so_far(text: str, part: float) -> str:
    """The whole words of `text` said once `part` (0 to 1) of its time has passed.

    Components
    ----------
    - how: What has been heard of a line that is still being said?
    """
    words, whole, count = text.split(), speaking_time(text), 0
    while count < len(words) and speaking_time(" ".join(words[:count + 1])) <= part * whole + 1e-6:
        count += 1
    return " ".join(words[:count])


def spoken(row: dict) -> Spoken:
    """How speech `row` came out.

    A row with no duration keeps its speaker busy for no time. One with a
    recorded `heard` (a line spoken aloud in an old bout) was cut off there;
    nothing else cuts a line off.

    Components
    ----------
    - how: How is it known when a speaker is free to talk again?
    """
    start, text = float(row["start_time"]), str(row.get("text") or "")
    duration = float(row.get("duration") or 0.0)
    if row.get("heard"):
        heard = str(row["heard"])
        return Spoken(start + min(duration, speaking_time(heard)), heard, True)
    return Spoken(start + duration, text, False)


def heard_at(row: dict) -> float:
    """When its hearers have heard speech `row`: once it is over, or at its start with `config.instant_speech`.

    Components
    ----------
    - how: When has a line reached those who hear it?
    """
    return float(row["start_time"]) if instant_speech() else spoken(row).end


def time_speech(yaml_text: str, said: list[dict]) -> str:
    """`yaml_text` with a duration on each new `speech` row that lacks one.

    `said` is the registry's speech rows so far (each with its
    `alias`). Raises ValueError if a new line starts while its speaker is
    still saying another, or would still be going when a recorded one
    starts: nothing is written then, so the writer can leave it out or
    start it later. A line sent again (same speaker, start and text) keeps
    its recorded duration, so it stays one row. Text with nothing to fill in comes back
    unchanged.

    Components
    ----------
    - how: How is a speaker kept to one line at a time?
    """
    if "speech" not in yaml_text:
        return yaml_text
    entities = yaml.safe_load(yaml_text)
    if not isinstance(entities, dict):
        return yaml_text
    new, changed = [], False
    for alias, components in entities.items():
        found = [c.get("speech") for c in (components if isinstance(components, list) else [components]) if isinstance(c, dict)]
        for line in [x for f in found for x in (f if isinstance(f, list) else [f])]:
            if not isinstance(line, dict) or line.get("start_time") is None or line.get("text") in (None, ""):
                continue
            recorded = next((
                r for r in said
                if r["alias"] == alias and str(r.get("text")) == str(line["text"]) and r.get("start_time") is not None
                and math.isclose(float(r["start_time"]), float(line["start_time"]), abs_tol=1e-6)
            ), None)
            if recorded is not None:
                if line.get("duration") is None and recorded.get("duration") is not None:
                    line["duration"], changed = float(recorded["duration"]), True
                continue
            if line.get("duration") is None:
                line["duration"], changed = speaking_time(str(line["text"])), True
            new.append({"alias": alias, **line})
    new.sort(key=lambda r: float(r["start_time"]))
    lines = [r for r in said if r.get("start_time") is not None]
    for row in new:
        start, done = float(row["start_time"]), spoken(row).end
        for other in lines:
            if other["alias"] != row["alias"]:
                continue
            end, began = spoken(other).end, float(other["start_time"])
            if start < began < done - 1e-6:
                raise ValueError(
                    f"{row['alias']} would still be saying the line from {start:g} s when their recorded one starts at "
                    f"{began:g} s. Nothing was written: leave the new line out, or start it at {end:g} s or later."
                )
            if began <= start < end - 1e-6:
                raise ValueError(
                    f"{row['alias']} is still speaking until world time {end:g} s, so can't start another line at "
                    f"{start:g} s. Nothing was written: leave the new line out, or start it once that one is done."
                )
        lines.append(row)
    return yaml.safe_dump(entities, sort_keys=False, allow_unicode=True) if changed else yaml_text
