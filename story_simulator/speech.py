"""How long lines take to say, what was heard of them, and when.

Talking takes time: a line lasts as long as saying it out loud would
(`speaking_time`), the speaker can't start another until it is done
(`time_speech`), and a hit on the speaker cuts it off (`spoken`).
Listeners get the words when the line ends or is cut off. The player and
the model-driven characters follow the same rule.

A `speech` row's duration is filled in as it is written, so rows from
before this rule (text chat, no duration) stay instant.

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

SYLLABLES_PER_S = 4.5
# What that rate comes to in the characters' own lines, for the prompt.
WORDS_PER_S = 3.7


class Spoken(NamedTuple):
    """When a line stopped, the words heard, and whether it was cut off.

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


def spoken(row: dict, collisions: list[dict] = ()) -> Spoken:
    """How speech `row` came out, given the `collisions` rows (each with its `alias`).

    A row with no duration is instant. A recorded `heard` wins; otherwise
    the first contact that cost the speaker energy (damage above 0) while
    the line was being said cuts it off there, leaving the whole words
    said by then.

    Components
    ----------
    - how: How does a hit cut a line off?
    """
    start, text = float(row["start_time"]), str(row.get("text") or "")
    duration = float(row.get("duration") or 0.0)
    if row.get("heard"):
        heard = str(row["heard"])
        return Spoken(start + min(duration, speaking_time(heard)), heard, True)
    hits = [
        float(c["time"]) for c in collisions
        if c.get("alias") == row.get("alias") and c.get("time") is not None and float(c.get("damage") or 0) > 0
        and start <= float(c["time"]) < start + duration
    ]
    if not hits:
        return Spoken(start + duration, text, False)
    end, words = min(hits), text.split()
    return Spoken(end, " ".join(words[: math.floor(len(words) * (end - start) / duration)]), True)


def time_speech(yaml_text: str, said: list[dict], collisions: list[dict] = ()) -> str:
    """`yaml_text` with a duration on each new `speech` row that lacks one.

    `said` and `collisions` are the registry's rows so far (each with its
    `alias`). Raises ValueError if a new line starts while its speaker is
    still saying another: nothing is written then, so the writer can leave
    it out or start it later. A row already recorded (same speaker, start
    and text) is left as it is. Text with nothing to fill in comes back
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
        for component in components if isinstance(components, list) else [components]:
            line = component.get("speech") if isinstance(component, dict) else None
            if not isinstance(line, dict) or line.get("start_time") is None or not line.get("text"):
                continue
            if any(
                r["alias"] == alias and r.get("text") == line["text"]
                and math.isclose(float(r["start_time"]), float(line["start_time"]), abs_tol=1e-6)
                for r in said
            ):
                continue
            if line.get("duration") is None:
                line["duration"], changed = speaking_time(str(line["text"])), True
            new.append({"alias": alias, **line})
    new.sort(key=lambda r: float(r["start_time"]))
    lines = [r for r in said if r.get("start_time") is not None]
    for row in new:
        start = float(row["start_time"])
        for other in lines:
            end = spoken(other, collisions).end
            if other["alias"] == row["alias"] and float(other["start_time"]) <= start < end - 1e-6:
                raise ValueError(
                    f"{row['alias']} is still speaking until world time {end:g} s, so can't start another line at "
                    f"{start:g} s. Nothing was written: leave the new line out, or start it once that one is done."
                )
        lines.append(row)
    return yaml.safe_dump(entities, sort_keys=False, allow_unicode=True) if changed else yaml_text
