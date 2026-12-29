"""Looks as a creative process: draw hair, skin, build, clothes and more at random, rate each look, keep one.

The same draw/rate/select steps as `personality.PersonalityEntity`, fed from
the one data file ``data/appearance/parts.yaml``. A look is one choice per
part, written as a short code such as ``hair=curls,hairc=copper,...``. It
holds both a set of rags and a set of formal wear, so the same person can be
shown in either. ``apps/appearance`` is the page for browsing looks and
copying a code; it paints the same pixels from the same file.

    python -m story_simulator.appearance 'hair=curls,hairc=copper,...' rags   # the components to paste into a save

Components
----------
- how: How does a new person get a face, a build and clothes?
- how_parent: story_sim_new_people
"""
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import numpy as np
import yaml
from emc2p.workflows import CreativeProcess
from emc2p.workflows.base import Step, arg
from emc2p.workflows.creative import GenerateArgs, SelectArgs

DATA = yaml.safe_load((Path(__file__).parents[1] / "data" / "appearance" / "parts.yaml").read_text())
PARTS = DATA["parts"]
OUTFITS = [k for k, p in PARTS.items() if p.get("outfit")]


def draw_look(rng: np.random.Generator, keep: dict | None = None) -> dict:
    """One choice per part, by the parts' weights; the parts in ``keep`` stay as given.

    Components
    ----------
    - how: How is each feature of one person picked at random?
    - how_parent: appearance.AppearanceEntity.make_options
    """
    look = {}
    for part, spec in PARTS.items():
        weights = np.array([c.get("weight", 1) for c in spec["choices"].values()], float)
        look[part] = (keep or {}).get(part) or str(rng.choice(list(spec["choices"]), p=weights / weights.sum()))
    return look


def to_code(look: dict) -> str:
    """The look as text, e.g. ``hair=curls,hairc=copper,...``.

    Components
    ----------
    - how: How is a look written down in one short line?
    """
    return ",".join(f"{part}={look[part]}" for part in PARTS)


def from_code(code: str) -> dict:
    """The look a code stands for; ValueError on a part or choice that doesn't exist, or a missing part.

    Components
    ----------
    - how: How is a look got back from the line written down for the look?
    - how_parent: appearance.to_code
    """
    look = dict(p.strip().split("=", 1) for p in code.strip().split(","))
    bad = [p for p in {*look, *PARTS} if look.get(p) not in PARTS.get(p, {"choices": {}})["choices"]]
    if bad:
        raise ValueError(f"no such choice, or none given, for: {', '.join(sorted(bad))}")
    return {part: look[part] for part in PARTS}


def choices(look: dict) -> dict:
    """Each part's chosen entry of the data file.

    Components
    ----------
    - how: How are a look's names turned into drawings and colours?
    - how_parent: appearance.paint
    """
    return {part: PARTS[part]["choices"][look[part]] for part in PARTS}


def describe(look: dict) -> str:
    """The look in plain words, both outfits included.

    Components
    ----------
    - how: How is a look told to somebody listening?
    """
    c = {k: v["text"] for k, v in choices(look).items()}
    lines = [c["body"], f"{c['skin']} and {c['eyes']}", f"{c['hair']}; hair colour {c['hairc']}", c["extra"],
             f"in rags: {c['rags']}", f"in formal wear: {c['formal']}", f"clothes in {c['colour']}, faded in the rags"]
    return " ".join(t[0].upper() + t[1:] + "." for t in lines)


def picture_prompt(look: dict, wear: str) -> str:
    """What an image model is asked to draw: the look in one outfit, in the game's pixel-art style.

    Components
    ----------
    - how: How is a look asked of an image model?
    - how_parent: appearance.AppearanceEntity.picture_prompt
    """
    if wear not in OUTFITS:
        raise ValueError(f"wear must be one of {OUTFITS}, got {wear!r}")
    c = {k: v["text"] for k, v in choices(look).items()}
    extra = "" if look["extra"] == "none" else f"{c['extra']}; "  # image models tend to draw what they are told is absent
    return (f"Pixel art character sprite. One person, full body, standing, facing the viewer: {c['body']}; {c['skin']}, "
            f"{c['eyes']}; {c['hair']}, hair colour {c['hairc']}; {extra}wearing {c[wear]}; clothes in {c['colour']}"
            f"{', faded' if wear == 'rags' else ''}. Large square pixels, a small palette, flat colours, a crisp outline, "
            "plain white background.")


def _resize(row: str, drop: list, repeat: list) -> str:
    """One row with columns taken out or doubled; each half moves towards or away from the middle."""
    half = len(row) // 2
    cells = ["" if i in drop else ch * 2 if i in repeat else ch for i, ch in enumerate(row)]
    left, right = "".join(cells[:half]), "".join(cells[half:])
    return left.rjust(half, ".")[-half:] + right.ljust(half, ".")[:half]


def paint(look: dict, wear: str, view: str) -> list[str]:
    """One view (front, side, left or back) of the look in its rags or formal wear, as rows of letters.

    Components
    ----------
    - how: How are the pieces of a look layered into one figure?
    - how_parent: appearance.compose
    """
    size, chosen = DATA["canvas"], choices(look)
    grid = [["."] * size["width"] for _ in range(size["height"])]
    for layer in (DATA["base"], chosen[wear], chosen["hair"], chosen["extra"]):
        flip = view == "left" and "left" not in layer
        for y, row in layer.get("side" if flip else view, {}).items():
            for x, ch in enumerate(row[::-1] if flip else row):
                if ch != ".":
                    grid[y][x] = ch
    body, last = chosen["body"], size["width"] - 1
    def columns(kind):
        """The build's columns of one kind, mirrored for the left view."""
        cols = body.get(kind, {}).get("side" if view == "left" else view, [])
        return [last - x for x in cols] if view == "left" else cols
    out = []
    for y, row in enumerate("".join(r) for r in grid):
        if y >= size["body_from"]:
            row = _resize(row, columns("drop_columns"), columns("repeat_columns"))
        out += [row] * (0 if y in body.get("drop_rows", []) else 2 if y in body.get("repeat_rows", []) else 1)
    return (["." * size["width"]] * size["height"] + out)[-size["height"]:]


def compose(look: dict, wear: str) -> dict:
    """The look's ``sprite`` component: palette, pixels (front), side, left and back.

    Components
    ----------
    - how: How does a look become the picture a save holds?
    - how_parent: appearance.components
    """
    if wear not in OUTFITS:
        raise ValueError(f"wear must be one of {OUTFITS}, got {wear!r}")
    views = {name: "\n".join(paint(look, wear, view)) for name, view in
             (("pixels", "front"), ("left", "left"), ("side", "side"), ("back", "back"))}
    colours = DATA["base"]["palette"] | {k: v for part, c in choices(look).items() if part not in OUTFITS or part == wear
                                         for k, v in c.get("palette", {}).items()}
    used = set("".join(views.values()))
    return {"palette": " ".join(f"{k}={v}" for k, v in colours.items() if k in used), **views}


def components(look: dict, wear: str) -> dict:
    """What the look sets on a person: sprite, mass (kg) and height (m).

    Components
    ----------
    - how: How are a look's picture, weight and height given together?
    """
    body = choices(look)["body"]
    return {"sprite": compose(look, wear), "mass": {"value": body["mass"]}, "dimensions": {"z": body["height"]}}


@dataclass(kw_only=True)
class AppearanceGenerateArgs(GenerateArgs):
    """How many looks to draw, and what to keep the same in all of them.

    Components
    ----------
    - how: How are the parts to keep given before a new draw of looks?
    - how_parent: appearance.AppearanceEntity.make_options
    """

    keep: dict | None = arg("Parts that stay as given, e.g. {hair: curls}.", None)


@dataclass(kw_only=True)
class AppearanceSelectArgs(SelectArgs):
    """Which look is kept, for whom, and what they have on now.

    Components
    ----------
    - how: How is the kept look given an owner?
    - how_parent: appearance.AppearanceEntity.apply_selection
    """

    entity_id: str = arg("The entity receiving the look.")
    wear: str = arg("What they have on now: rags or formal.", "rags")


@dataclass(kw_only=True)
class AppearancePictureArgs:
    """Which looks to have drawn by an image model, and in which outfit.

    Components
    ----------
    - how: How are the outfit and the looks to picture given?
    - how_parent: appearance.AppearanceEntity.picture_prompt
    """

    picture_ids: list = arg("Ids of the looks to make a picture of, e.g. [o1, o4]. Each picture costs money.")
    wear: str = arg("What they have on in the picture: rags or formal.", "rags")
    again: bool = arg("True to make a new picture of a look that has one, e.g. in the other outfit.", False)
    run_id: str | None = arg("The run the looks came from; omit for the latest run.", None)


class AppearanceEntity(CreativeProcess):
    """Give an entity its looks: random combinations of parts, rated for fit, one kept.

    With an ``image_maker`` and a ``picture_dir`` (`emc2p.workflows.images`)
    an image model can draw chosen looks before they are rated. The sprite
    itself is always painted from the parts.

    Components
    ----------
    - how: How are random looks turned into one fitting look?
    """

    name: ClassVar[str] = "appearance_entity"
    scoring: ClassVar[str] = "pros_cons"
    purpose: ClassVar[str] = "Give an entity its looks: draw hair, skin, build and clothes, rate each look, keep the best."
    steps = (
        CreativeProcess.steps[0].with_args(AppearanceGenerateArgs),
        CreativeProcess.steps[1],
        CreativeProcess.steps[2].with_args(AppearanceSelectArgs),
    )

    picture_step: ClassVar[Step] = Step(
        "picture", "Optional: have an image model draw chosen looks, to look at them before rating.",
        AppearancePictureArgs, "picture", "run_id, pictures (option id, path of the file, provider, model, prompt), next")

    def picture_prompt(self, option: dict, args) -> str:
        """Ask for the look in one outfit.

        Components
        ----------
        - how: How is a drawn look shown as an illustration before one is kept?
        """
        return picture_prompt(from_code(option["code"]), args.wear)

    def make_options(self, rng, args) -> list[dict]:
        """Draw each look, with its code and its words."""
        looks = [draw_look(rng, args.keep) for _ in range(args.count)]
        return [{"code": to_code(look), "text": describe(look)} for look in looks]

    def rating_guidelines(self) -> list[str]:
        """What makes a look a good one."""
        return [
            "pro: suits who they are, in rags and in formal wear alike; con: works against it for no reason",
            "pro: you would pick them out of a crowd by outline alone; con: could be anyone",
            "pro: easy to tell from the people already there; con: easily mistaken for one of them",
        ]

    def apply_selection(self, run: dict, option: dict, args) -> dict:
        """Say whose look it is, and the components it sets."""
        return {"entity_id": args.entity_id, "run_id": run["run_id"], "code": option["code"],
                "components": components(from_code(option["code"]), args.wear)}


if __name__ == "__main__":
    yaml.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))
    print(yaml.dump([{k: v} for k, v in components(from_code(sys.argv[1]), *(sys.argv[2:] or ["rags"])).items()], sort_keys=False))
