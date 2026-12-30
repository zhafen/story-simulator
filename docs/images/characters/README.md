# Characters, in a vector style

Which model made each, with its whole prompt: `data/assets/catalog.yaml` (`uv run python scripts/assets.py list`).

Pictures, not real vector shapes: front, side facing right, and back in a row.
Keep them as they are; edit no more than needed.

- `player.png`: the player's look. Drawn by ChatGPT from `base.png` and the user's own portrait (not kept here),
  with only the moon on the skirt changed, to a leaf in angle brackets.
- `player_original_with_moon.png`: the same, exactly as ChatGPT drew it.
- `base.png`: the base body for new characters. By Gemini, made a little thinner by ChatGPT.
- `montague_shirt_sleeves.png`: Montague at work on their home, coat, waistcoat, bow tie and cuffs off: drawn by Gemini after `montague_silver_chatgpt_1.png`.
- `montague_plain_trousers.png`: Montague before the striped trousers: `montague_gemini_1.png`, its cuffs shaded the same way.
- `montague.png`: Montague's look in the formal wear, before the silver hair: `montague_gemini_2.png` with only the white cuffs shaded
  a little, so that they aren't cut away with the paper.
- `montague_silver_chatgpt_1.png`, `montague_silver_chatgpt_2.png`, `montague_silver_gemini_1.png`, `montague_silver_gemini_2.png`:
  the same with the long silver hair, black ribbon and black shoes Anhes made next, each drawn from `montague.png`. ChatGPT's first is Montague's look now.
- `montague_chatgpt_1.png`, `montague_chatgpt_2.png`, `montague_gemini_1.png`, `montague_gemini_2.png`: Montague (the settler) in the
  formal wear Anhes made, each drawn from `base.png` by one prompt. Gemini's second was chosen. In `montague_gemini_1.png` the trousers
  came out grey.
- `settler_rags_gemini.png`, `settler_rags_chatgpt.png`: earlier pixel drafts of the settler, none chosen.

Montague has a `picture` row for each look, dated to when it changed; the World Viewer shows the one of the slider's time and
fades it into the next over 2 s.

The World Viewer shows them for whoever has a `picture` row (the file and the box of each view in it, see
`manifest/builtins.yaml`): it cuts the figure off the white paper when the page is built, and mirrors the side view for the
other side. The paper has to be near white, with nothing in the figure as light as it.
