# Reference data for testing a port

`tools/export_reference.py` writes known-correct cases for the game's
rules to `reference/port/`, as JSON. A port can load them in its own
tests and compare case by case. The C# classes for Unity are in
`tools/generated/PidReference.cs`.

```
python tools/export_reference.py            # needs data/ and out/a5_image.bin, not Ghidra
python tools/check_claims.py reference      # replays a sample through the game's code
```

**Why the cases can be trusted.** Each file comes from a model in
`tools/check_claims.py`. Every model is matched against the game's own
68020 code in the emulator by its check (named below). The
`reference` check also replays a sample of six of the files through
the code: creature paths, seen-map floods, magazine picks, mouse
steering, player steps and creature reverts.

**Not committed.** The output is derived from your game copy, so
`reference/port/` is git-ignored, like the rest of `reference/`'s
generated folders. Re-run the exporter after changing a model.

**Format.** Each file is one JSON object with `source`, `doc`, `note`
and a `cases` array. Arrays are flat, because Unity's `JsonUtility`
cannot read nested arrays. Values are the game's raw integers: 1024 per
cell, 512 per turn, 16-bit colour channels, ticks of 1/60 s. Fixed
seeds make every run identical.

| file | cases | rule | check |
|---|---|---|---|
| `weapon_damage` | 81 | damage by weapon, magazine, rank and range (CODE 7 @17570) | `weapon_damage` |
| `creature_paths` | 1000 | JT 16 routes on all 25 levels with random doors and creatures | `creature_path`, `reference` |
| `automap_flood` | 300 | cells marked seen on entering a cell (CODE 7 @10116) | `automap`, `reference` |
| `automap_tiles` | 25 | tile per map cell, and the centring shift | `automap` |
| `palette_build` | 27 | the working palette for each tint / flash / amount / alive setting | `palette` |
| `palette_fade` | 7 | every palette a fade shows | `palette` |
| `damage_flash` | 18 | damage class → flash type and amount, with and without the shield | `palette` |
| `view_rows` | 200 | view triangle → cell rows the walk may visit | `renderer` |
| `cell_walk` | 200 | every cell and face the walk hands the drawers, in order | `renderer` |
| `occlusion` | 200 | span trimming behind nearer walls (JT 196) | `renderer` |
| `wall_texture` | 24 | texture column per screen column for walls in view | `wall_texture` |
| `sound_mix` | 1408 | loudness and left / right by distance and angle | `sound_mix` |
| `labyrinth` | 7 | the generated level 13 for seven seeds (`$B400` is the stored one) | `labyrinth` |
| `autoload` | 200 | which magazine autoload picks | `autoload_pick`, `reference` |
| `mouse_steering` | 2872 | arrow keys held by pointer position, two window sizes | `mouse_steering`, `reference` |
| `keys` | 1056 | one poll of the default key table: turns, glances, steps, fire and crystal | `keys` |
| `player_step` | 3000 | a step stopped by doors, pillars and a Sentinel, on all 25 levels | `player_step`, `reference` |
| `creature_revert` | 3000 | a step undone for ending under 340 from an awake creature, and nearer | `door_500`, `reference` |
| `statistics` | 150 | the Body Count, Damage and Score value columns | `statistics` |
| `scri_similarity` | 461 | the corpse-conversation keyword score | `scri_interpreter` |

Field meanings are in each file's `note` and in the comments in
`PidReference.cs`. A few points need care:

- **Inputs carry the state the rule reads.** For example, a creature
  path case includes all 15 door states and the active creatures'
  cells, and an automap case includes the doors. A port test sets
  those up on the named level before running its own code.
- **The view triangle's corners are inputs.** They come from trig
  tables of `round(1024 cos)` / `round(1024 sin)` per 512th. The
  game's own tables are built with SANE (JT 147) and may differ by a
  unit, so compare rows against the given corners, not against
  corners the port computes.
- **Some files describe original quirks on purpose.** One-sided sprite
  trimming (`occlusion`), the accuracy bonus starting at 60 %
  (`statistics`) and autoload emptying a spare gun (`autoload`) all
  belong to the original. A port that departs from them should fail
  those cases knowingly.

A minimal Unity EditMode test:

```csharp
using NUnit.Framework;
using Pid.Reference;

public class SoundMixReference
{
    [Test]
    public void MatchesOriginal()
    {
        var file = PidReferenceData.Load<SoundMixFile>("path/to/reference/port", "sound_mix");
        foreach (var c in file.cases)
        {
            var (loud, left, right) = MyPort.Sound.Mix(c.distance, c.angle, c.stereo); // your code
            Assert.AreEqual(c.loudness, loud, $"distance {c.distance} angle {c.angle}");
        }
    }
}
```
