# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "numpy",
#     "tiktoken",
# ]
# ///
"""Generate candidate god names by blending random words from a tokenizer's vocabulary.

Creativity, modeled crudely: combine two random concepts and keep what
fits. The "dictionary" is a tokenizer vocabulary (tiktoken's o200k_base by
default): every token that is a space followed by lowercase letters only,
six or more characters long counting the space, counts as a word. Pairs of
distinct words are drawn with a seeded NumPy RNG, and each pair is blended
as the first half of one word (at least two letters) plus the second half
of the other, capitalized.

Seed 19 with o200k_base gives the four gods of data/olympus/scenario.yaml:
owing + verzek -> Owzek, anois + cohes -> Anhes, dollars + appris ->
Dolris, instituciones + termites -> Institites. The last was then shortened
by hand to Instites, the name actually used.

Usage: uv run scripts/generate_god_names.py [--encoding o200k_base] [--seed 19] [--count 4]
(PEP 723 inline metadata: uv installs tiktoken and numpy for this script
alone, not as project dependencies. The vocabulary is downloaded on first use.)

Components
----------
- how: How were the gods' names drawn at random?
- how_parent: story_sim_olympus_scenario
"""

from __future__ import annotations

import argparse

import numpy as np
import tiktoken


def vocabulary_words(encoding: str) -> list[str]:
    """Return the whole lowercase words in a tokenizer's vocabulary, in token id order.

    Components
    ----------
    - how: How is a random-word dictionary taken from a tokenizer?
    """
    enc = tiktoken.get_encoding(encoding)
    words = []
    for i in range(enc.n_vocab):
        try:
            token = enc.decode_single_token_bytes(i).decode("ascii")
        except (KeyError, UnicodeDecodeError):
            continue
        rest = token[1:]
        if token.startswith(" ") and rest.isalpha() and rest.islower() and len(token) >= 6:
            words.append(rest)
    return words


def blend(a: str, b: str) -> str:
    """Join the first half of `a` (at least two letters) to the second half of `b`.

    Components
    ----------
    - how: How do two words become one name?
    """
    return (a[: max(2, len(a) // 2)] + b[len(b) // 2 :]).capitalize()


def main() -> None:
    """Print `count` word pairs and their blended names.

    Components
    ----------
    - how: How is a batch of candidate names printed?
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--encoding", default="o200k_base")
    parser.add_argument("--seed", type=int, default=19)
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()

    words = vocabulary_words(args.encoding)
    rng = np.random.default_rng(args.seed)
    for a, b in rng.choice(words, size=(args.count, 2), replace=False):
        print(f"{a} + {b} -> {blend(a, b)}")


if __name__ == "__main__":
    main()
