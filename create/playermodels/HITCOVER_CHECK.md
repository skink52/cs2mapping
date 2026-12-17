# Hit cover check (17 Dec 2026, second pass)

Every model in the library (2,007) was run through `fit_hitboxes.py --cover --force --compile` after skink52's in-game tests:
the hit boxes now sit on CS2's own joints (the server misplaced boxes on the gm_ joints), and the head, chest and stomach boxes
grow until 95% of that part of the skin is inside them, with no more than 1.5 u x scale of box outside the body; where that can't
reach 80%, the air bound is loosened (x1.5, x2, x3). Details: `docs/creation/gmod-playermodels.md`, "Hit cover, second pass".

| result | models |
|---|---|
| every part at 95% or more | 1,138 |
| every part at 80% or more | 852 |
| a part under 80% (below) | 17 |
| compile failures | 0 |

The old first-hit lists (head and limb area taken by the grown boxes) were measured on the first pass and no longer apply.

## Short of 80%

"air": growing further would put too much box outside the body (thin or oddly shaped torsos: the snack-bag and soda-can skins,
Baymax's chest). "caps": the radius (x2.5) or length (x1.8) limit was reached.

| model | head | chest | stomach | short part (reason) |
|---|---|---|---|---|
| baymax_player | 95% | 80% | 95% | chest (air) |
| cool_ranch | 80% | 46% | 80% | chest (air) |
| deathclaw | 98% | 80% | 83% | chest (caps) |
| deathclaw_albino | 98% | 80% | 83% | chest (caps) |
| customritos | 80% | 46% | 80% | chest (air) |
| heatwave | 80% | 48% | 80% | chest (air) |
| g_stages_1_2_3 | 100% | 80% | 95% | chest (caps) |
| halo3elite | 93% | 80% | 94% | chest (caps) |
| kitty_vrchat | 96% | 80% | 95% | chest (caps) |
| killer_bean | 95% | 74% | 95% | chest (air) |
| lays | - | 71% | 82% | chest (air) |
| nachocheese | 80% | 48% | 80% | chest (air) |
| p2_p_body | 100% | 79% | 100% | chest (air) |
| pumpkintrooper | 97% | 96% | 76% | stomach (caps) |
| ralseideltarune | 80% | 74% | 95% | chest (air) |
| scott | 88% | 71% | 96% | chest (air) |
| warhammer2player | 95% | 77% | 99% | chest (air) |

## Batches 18 and 19 (18 Dec 2026, converted with the same rules)

993 models (975 Workshop picks less 1 dropped in review, plus 18 Fortnite exports): 600 at 95% or more, 383 at 80% or more, 10 short:

| model | head | chest | stomach |
|---|---|---|---|
| satan_pm | 95% | 68% | 96% |
| bloody | 100% | 77% | 95% |
| derp | - | - | 71% |
| chimera2 | 95% | 45% | 95% |
| danboard | - | - | 76% |
| enderman_pm | 95% | 71% | 100% |
| beeg_yoshi | 62% | 85% | 95% |
| chaos_lord | 96% | 74% | 97% |
| rgdy_ann1977_pm | 82% | 42% | 80% |
| terence | 95% | 74% | 95% |
