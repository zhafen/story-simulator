# Party: four Cairn 2e characters

Four fresh characters made exactly by Cairn 2e's character-creation
procedure (`second-edition/players-guide/character-creation.md` and the
background pages in `second-edition/backgrounds/`; CC-BY-SA 4.0, Yochai
Gal; see ATTRIBUTION.md). Every die below is real, drawn from a seeded
generator, so the whole party can be reproduced.

| PC | Background | Age | STR | DEX | WIL | HP | Armor | Gold | Sheet |
|---|---|---|---|---|---|---|---|---|---|
| Patch | Barber-Surgeon | 25 | 10 | 6 | 17 | 5 | 0 | 15gp | [character_patch.md](character_patch.md) |
| Mireille | Beast Handler | 25 | 13 | 13 | 13 | 1 | 0 | 12gp | [character_mireille.md](character_mireille.md) |
| Ebon | Bonekeeper | 46 | 12 | 13 | 15 | 4 | 0 | 14gp | [character_ebon.md](character_ebon.md) |
| Hester | Kettlewright | 23 | 14 | 14 | 8 | 6 | 0 | 11gp | [character_hester.md](character_hester.md) |

## Procedure followed

1. **Background:** d20 on the Backgrounds table. A repeat of a background
   already in the party was rerolled, because the four must differ. PC4
   needed three rerolls.
2. **Name:** d10 on the background's ten-name list. The rules say
   "choose"; it was rolled here instead.
3. **Starting gear:** each background's full starting gear list, with
   **3d6 gold pieces** rolled.
4. **Background tables:** one roll on each of the background's two d6
   tables, taking every listed item and ability.
5. **Attributes:** 3d6 each for STR, DEX and WIL, in order. Cairn allows
   swapping any two; **no character swapped**. Patch keeps WIL 17 for
   surgery and nerve. Mireille's three scores are equal. Ebon's and
   Hester's best scores already suit their trades.
6. **Hit Protection:** 1d6.
7. **Traits:** d10 each on Physique, Skin, Hair, Face, Speech, Clothing,
   Virtue and Vice.
8. **Bond:** d20.
9. **Age:** 2d20+10.
10. **Omen:** the youngest character (Hester, 23) rolled d20 on Omens. It
    is read aloud to all players.

The four backgrounds' introductions carry no extra instructions (only
Fieldwarden, Foundling, Mountebank and Outrider add rolls), and none of
the results called for Marketplace picks.

## The Omen (read aloud to all players)

> **17.** An ancient tree at the heart of a sleepy village has suddenly
> withered and died, despite showing no signs of disease. After its trunk
> was cut, a bloody hand was found in its core.

The Warden works it into the setting as they see fit.

## Seed and every roll

**Seed: 20261221.** Python `random.Random(20261221)`; each die is
`randint(1, sides)`, drawn in the order listed. Replaying the seed in
that order reproduces every result. This was verified, including the
oddity in rolls 25–27, where Mireille's STR, DEX and WIL each came up
5, 6, 2. That is what the generator produced, and it was kept as rolled.

| # | Roll | Dice | Result(s) | Total | Outcome |
|---|---|---|---|---|---|
| 1 | PC1 background (d20) | 1d20 | 2 | 2 | barber-surgeon |
| 2 | PC1 name (d10 on the background's name list) | 1d10 | 2 | 2 | Patch |
| 3 | Patch gold (3d6) | 3d6 | 6, 4, 5 | 15 | 15gp |
| 4 | Patch: How have you "improved" yourself? | 1d6 | 1 | 1 | eye |
| 5 | Patch: What rare tool is essential to your work? | 1d6 | 2 | 2 | Graftgrub |
| 6 | Patch STR (3d6, in order) | 3d6 | 2, 2, 6 | 10 |  |
| 7 | Patch DEX (3d6, in order) | 3d6 | 1, 2, 3 | 6 |  |
| 8 | Patch WIL (3d6, in order) | 3d6 | 6, 6, 5 | 17 |  |
| 9 | Patch HP (1d6) | 1d6 | 5 | 5 |  |
| 10 | Patch Physique (d10) | 1d10 | 4 | 4 | Lanky |
| 11 | Patch Skin (d10) | 1d10 | 10 | 10 | Webbed |
| 12 | Patch Hair (d10) | 1d10 | 2 | 2 | Braided |
| 13 | Patch Face (d10) | 1d10 | 3 | 3 | Chiseled |
| 14 | Patch Speech (d10) | 1d10 | 9 | 9 | Stuttering |
| 15 | Patch Clothing (d10) | 1d10 | 7 | 7 | Frumpy |
| 16 | Patch Virtue (d10) | 1d10 | 1 | 1 | Ambitious |
| 17 | Patch Vice (d10) | 1d10 | 7 | 7 | Nervous |
| 18 | Patch bond (d20) | 1d20 | 17 | 17 | bond 17 |
| 19 | Patch age (2d20+10) | 2d20 | 9, 6 | 15 | age 25 |
| 20 | PC2 background (d20) | 1d20 | 3 | 3 | beast-handler |
| 21 | PC2 name (d10 on the background's name list) | 1d10 | 3 | 3 | Mireille |
| 22 | Mireille gold (3d6) | 3d6 | 4, 2, 6 | 12 | 12gp |
| 23 | Mireille: What creature is your specialty? | 1d6 | 5 | 5 | Rodents |
| 24 | Mireille: What have you learned from the creatures of the wild? | 1d6 | 4 | 4 | specialty |
| 25 | Mireille STR (3d6, in order) | 3d6 | 5, 6, 2 | 13 |  |
| 26 | Mireille DEX (3d6, in order) | 3d6 | 5, 6, 2 | 13 |  |
| 27 | Mireille WIL (3d6, in order) | 3d6 | 5, 6, 2 | 13 |  |
| 28 | Mireille HP (1d6) | 1d6 | 1 | 1 |  |
| 29 | Mireille Physique (d10) | 1d10 | 10 | 10 | Towering |
| 30 | Mireille Skin (d10) | 1d10 | 1 | 1 | Birthmarked |
| 31 | Mireille Hair (d10) | 1d10 | 5 | 5 | Frizzy |
| 32 | Mireille Face (d10) | 1d10 | 3 | 3 | Chiseled |
| 33 | Mireille Speech (d10) | 1d10 | 2 | 2 | Booming |
| 34 | Mireille Clothing (d10) | 1d10 | 4 | 4 | Filthy |
| 35 | Mireille Virtue (d10) | 1d10 | 6 | 6 | Honorable |
| 36 | Mireille Vice (d10) | 1d10 | 3 | 3 | Craven |
| 37 | Mireille bond (d20) | 1d20 | 20 | 20 | bond 20 |
| 38 | Mireille age (2d20+10) | 2d20 | 10, 5 | 15 | age 25 |
| 39 | PC3 background (d20) | 1d20 | 4 | 4 | bonekeeper |
| 40 | PC3 name (d10 on the background's name list) | 1d10 | 2 | 2 | Ebon |
| 41 | Ebon gold (3d6) | 3d6 | 4, 4, 6 | 14 | 14gp |
| 42 | Ebon: What did you take from the dead? | 1d6 | 3 | 3 | Blood Pail |
| 43 | Ebon: What tool was invaluable in your work? | 1d6 | 3 | 3 | Pulley |
| 44 | Ebon STR (3d6, in order) | 3d6 | 3, 6, 3 | 12 |  |
| 45 | Ebon DEX (3d6, in order) | 3d6 | 2, 6, 5 | 13 |  |
| 46 | Ebon WIL (3d6, in order) | 3d6 | 6, 3, 6 | 15 |  |
| 47 | Ebon HP (1d6) | 1d6 | 4 | 4 |  |
| 48 | Ebon Physique (d10) | 1d10 | 7 | 7 | Short |
| 49 | Ebon Skin (d10) | 1d10 | 9 | 9 | Weathered |
| 50 | Ebon Hair (d10) | 1d10 | 10 | 10 | Wispy |
| 51 | Ebon Face (d10) | 1d10 | 8 | 8 | Sharp |
| 52 | Ebon Speech (d10) | 1d10 | 10 | 10 | Whispery |
| 53 | Ebon Clothing (d10) | 1d10 | 3 | 3 | Elegant |
| 54 | Ebon Virtue (d10) | 1d10 | 3 | 3 | Courageous |
| 55 | Ebon Vice (d10) | 1d10 | 7 | 7 | Nervous |
| 56 | Ebon bond (d20) | 1d20 | 13 | 13 | bond 13 |
| 57 | Ebon age (2d20+10) | 2d20 | 18, 18 | 36 | age 46 |
| 58 | PC4 background (d20) | 1d20 | 4 | 4 | bonekeeper: already taken, reroll (backgrounds must differ) |
| 59 | PC4 background (d20) | 1d20 | 2 | 2 | barber-surgeon: already taken, reroll (backgrounds must differ) |
| 60 | PC4 background (d20) | 1d20 | 3 | 3 | beast-handler: already taken, reroll (backgrounds must differ) |
| 61 | PC4 background (d20) | 1d20 | 14 | 14 | kettlewright |
| 62 | PC4 name (d10 on the background's name list) | 1d10 | 5 | 5 | Hester |
| 63 | Hester gold (3d6) | 3d6 | 1, 5, 5 | 11 | 11gp |
| 64 | Hester: What is your trade? | 1d6 | 6 | 6 | Donkey |
| 65 | Hester: What never fails to get you out of trouble? | 1d6 | 1 | 1 | Fire Eggs |
| 66 | Hester STR (3d6, in order) | 3d6 | 5, 5, 4 | 14 |  |
| 67 | Hester DEX (3d6, in order) | 3d6 | 6, 2, 6 | 14 |  |
| 68 | Hester WIL (3d6, in order) | 3d6 | 4, 2, 2 | 8 |  |
| 69 | Hester HP (1d6) | 1d6 | 6 | 6 |  |
| 70 | Hester Physique (d10) | 1d10 | 1 | 1 | Athletic |
| 71 | Hester Skin (d10) | 1d10 | 5 | 5 | Scarred |
| 72 | Hester Hair (d10) | 1d10 | 2 | 2 | Braided |
| 73 | Hester Face (d10) | 1d10 | 4 | 4 | Elongated |
| 74 | Hester Speech (d10) | 1d10 | 1 | 1 | Blunt |
| 75 | Hester Clothing (d10) | 1d10 | 8 | 8 | Livery |
| 76 | Hester Virtue (d10) | 1d10 | 4 | 4 | Disciplined |
| 77 | Hester Vice (d10) | 1d10 | 5 | 5 | Greedy |
| 78 | Hester bond (d20) | 1d20 | 12 | 12 | bond 12 |
| 79 | Hester age (2d20+10) | 2d20 | 9, 4 | 13 | age 23 |
| 80 | Hester omen (d20; youngest PC, age 23) | 1d20 | 17 | 17 | omen 17 |

### Roller script

```python
import random
rng = random.Random(20261221)
def d(sides, count=1):
    return [rng.randint(1, sides) for _ in range(count)]
# Order per PC: background d20 (reroll repeats), name d10, gold 3d6,
# each background table d6 (in page order), STR/DEX/WIL 3d6 each, HP d6,
# eight trait d10s (Physique, Skin, Hair, Face, Speech, Clothing, Virtue,
# Vice), bond d20, age 2d20(+10). Then the youngest PC's omen d20.
```

The Bonds table is Cairn's stock list. "The Wood" in a bond means
whatever deep forest the Warden places nearby; the Stone Forest in Twin
Lakes suits.
