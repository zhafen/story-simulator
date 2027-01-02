# Combat rules against the host's tools

Going through [rules.md](rules.md) section by section: does the host have a tool for each rule,
and does the tool do what the rule says? The user signs off on each section before the next.
**Nothing is signed off yet** (2027-01-02): the tools are to be assembled carefully together first.
"New" marks what was decided on 2027-01-02 and isn't in `rules.md` or the code yet.

| Section | Tools | Gaps | Signed off |
|---|---|---|---|
| 1. A fighter | `spend_energy`, `plan_action` | below | |
| 2. Time | `plan_action` | New: constant power, 1500 W at most, in place of the even push. No tool says what a swing has built up partway | |
| 3. Attacks | `plan_action` strike, throw | New: at the spend rate, the refill counting, no windup; so mass and reach set the energy. Bare reach still differs for punch and kick | |
| 4. Damage | `resolve_collision` | Knockback is worked out but not written. Rawhide needs a `material` row of its own | |
| 5. Contests | `settle_contest`, `plan_action` limb | Grabbing a swinging limb needs what the swing has built up (section 2) | |
| 6. Movement | `walk`, `plan_action` step | New: constant power, which speeds up along the way; rows are straight lines at one speed. A step or dodge isn't written by any tool | |
| 7. Perception, talk | `judge_by_eye`; the loop for reactions and speech | Reactions don't scale with the store cap in play | |
| 8. Magic | `plan_action` push, stop, teleport, freeze, beam | New: constant power for teleport and flight. Nothing writes the result of a spell. The fastest refilled teleport has no tool | |
| 9. Special cases | none | Copies of a drained body are made by hand | |

## 1. A fighter

| Rule | Tool | Now |
|---|---|---|
| Store 600 J, starting full; own limits by `energy_limits` | `spend_energy`, `plan_action` | works |
| Refills at 900 W up to the cap, also during actions | same | works |
| Paid once, at the start, whether or not it works | `spend_energy` | works, if the host calls it once |
| Can't spend more than is there | `spend_energy` | works: refused, nothing written |
| Told the least energy that is in time | `plan_action` with a deadline | works |
| At 0 binding energy the fighter is beaten | `resolve_collision` lowers it | gap: a beaten fighter can still spend and walk |
| How much store and binding somebody has now | `plan_action` gives the store | gap: no tool gives both; `view_entity` shows rows, later ones too |
| One action per turn | none | the host's to keep |
| At most 1500 W into motion | none | New: comes with section 2 |

Suggested, not agreed: refuse a beaten fighter in `spend_energy` and `walk`, and add one read-only tool, `check_fighter`.
