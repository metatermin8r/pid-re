// Classes for the reference data written by tools/export_reference.py.
// Keep in step with that script by hand; docs/REFERENCE_DATA.md describes each file.
//
// Every file is one JSON object: source / doc / note strings and a `cases` array.
// Arrays are flat (JsonUtility cannot read nested arrays); each class says how to unpack.
// All values are the game's raw integers: 1024 per cell, 512 per turn, 16-bit colours.
//
// Usage (Unity, e.g. in an EditMode test):
//     var paths = PidReferenceData.Load<CreaturePathsFile>(folder, "creature_paths");
//     foreach (var c in paths.cases) { /* run the port, compare with c.route */ }

using System;
using System.IO;
using UnityEngine;

namespace Pid.Reference
{
    public static class PidReferenceData
    {
        public static T Load<T>(string folder, string name)
        {
            return JsonUtility.FromJson<T>(File.ReadAllText(Path.Combine(folder, name + ".json")));
        }
    }

    // weapon_damage.json — CODE 7 @17570. damageByCells[c] = damage at c cells of range.
    [Serializable] public class WeaponDamageCase { public int weapon; public int magazine; public int rank; public int[] damageByCells; }
    [Serializable] public class WeaponDamageFile { public string source, doc, note; public WeaponDamageCase[] cases; }

    // creature_paths.json — JT 16. doors: 15 x (command, position). creatureCells: (x, y) per active
    // creature. route: direction codes 0..7 = N NE E SE NW W SW S, empty when !routed.
    [Serializable] public class CreaturePathCase { public int level, fromX, fromY, toX, toY; public int[] doors, creatureCells; public bool routed; public int[] route; }
    [Serializable] public class CreaturePathsFile { public string source, doc, note; public CreaturePathCase[] cases; }

    // automap_flood.json — CODE 7 @10116. seen: cells marked, x + 32 * y, ascending. light: 3, 5 or 7.
    [Serializable] public class AutomapFloodCase { public int level, cellX, cellY, facing, light; public int[] doors, seen; }
    [Serializable] public class AutomapFloodFile { public string source, doc, note; public AutomapFloodCase[] cases; }

    // automap_tiles.json — CODE 2 @14962 / @14786. tiles34x34[(y + 1) * 34 + (x + 1)] for x, y in -1..32.
    [Serializable] public class AutomapTilesCase { public int level; public int[] doors, seen; public int playerX, playerY, facing; public int[] tiles34x34; public int shiftX, shiftY; }
    [Serializable] public class AutomapTilesFile { public string source, doc, note; public AutomapTilesCase[] cases; }

    // palette_build.json — JT 206. truePalette, colours, stepsBack: (R, G, B) per entry.
    // flashType -1 = none (death fade), 0..4 colours, 5 two-colour ramp, 6 negative; ignored when !flashOn.
    [Serializable] public class PaletteBuildCase { public int tint; public bool flashOn; public int flashType, amount; public bool alive; public int[] colours, stepsBack; }
    [Serializable] public class PaletteBuildFile { public string source, doc, note; public int[] truePalette; public PaletteBuildCase[] cases; }

    // palette_fade.json — JT 199. frames: frameCount palettes, one per 4 ticks, each entries x (R, G, B).
    [Serializable] public class PaletteFadeCase { public bool fadeIn; public int duration, frameCount; public int[] frames; }
    [Serializable] public class PaletteFadeFile { public string source, doc, note; public int[] truePalette; public PaletteFadeCase[] cases; }

    // damage_flash.json — JT 237 -> JT 203. flashType 7 = view shake, -1 = none.
    [Serializable] public class DamageFlashCase { public int damageClass; public bool shield; public int flashType, amount, shakeTicks; }
    [Serializable] public class DamageFlashFile { public string source, doc, note; public DamageFlashCase[] cases; }

    // view_rows.json — JT 194 / 195. corners: eye, far left, far right (x, y). rowRanges: (xLo, xHi)
    // for rows yLo .. yHi - 1, xHi exclusive.
    [Serializable] public class ViewRowsCase { public int[] corners; public int yLo, yHi; public int[] rowRanges; }
    [Serializable] public class ViewRowsFile { public string source, doc, note; public ViewRowsCase[] cases; }

    // cell_walk.json — CODE 5 @12052. calls: 4 ints each, in order:
    // (0, x, y, -1) draw cell contents; (1, x, y, faceCode) draw a face.
    [Serializable] public class CellWalkCase { public int level, eyeX, eyeY, facing, light, yLo, yHi; public int[] rowRanges, calls; }
    [Serializable] public class CellWalkFile { public string source, doc, note; public CellWalkCase[] cases; }

    // occlusion.json — JT 196. spans / result: 4 ints each (type, left x, right x, mean depth),
    // nearest first; type 3 = removed.
    [Serializable] public class OcclusionCase { public int width; public int[] spans, result; }
    [Serializable] public class OcclusionFile { public string source, doc, note; public OcclusionCase[] cases; }

    // wall_texture.json — @14006 + @5708, 384-wide view, 128-texel tile, facing 0.
    [Serializable] public class WallTextureCase { public int depth1, lateral1, depth2, lateral2, xLeft, xRight; public int[] textureColumns; }
    [Serializable] public class WallTextureFile { public string source, doc, note; public WallTextureCase[] cases; }

    // sound_mix.json — CODE 2 @20580. right = -1 for mono.
    [Serializable] public class SoundMixCase { public bool stereo; public int distance, angle, loudness, left, right; }
    [Serializable] public class SoundMixFile { public string source, doc, note; public SoundMixCase[] cases; }

    // labyrinth.json — CODE 4 @6864. cells32x32[y * 32 + x]: 1 floor, 0 void.
    [Serializable] public class LabyrinthCase { public int seed; public int[] cells32x32; }
    [Serializable] public class LabyrinthFile { public string source, doc, note; public LabyrinthCase[] cases; }

    // autoload.json — JT 225. records: 4 words per record (id, state, word 2, next).
    [Serializable] public class AutoloadCase { public int[] records; public int root, weapon, pick; }
    [Serializable] public class AutoloadFile { public string source, doc, note; public AutoloadCase[] cases; }

    // mouse_steering.json — CODE 1 @1618. keys: 1 forward, 2 back, 4 turn left, 8 turn right.
    [Serializable] public class MouseSteeringCase { public int width, height, x, y, keys; }
    [Serializable] public class MouseSteeringFile { public string source, doc, note; public MouseSteeringCase[] cases; }

    // keys.json — CODE 1 @998. keyTable: the default table, 26 x (Mac key code, action bit), checked in order.
    // pressed: Mac key codes held. moves: JT 145 calls in order, as (speed, angle) pairs.
    [Serializable] public class KeysCase { public int[] pressed; public bool running; public int facing, glance, facingOut, glanceOut; public int[] moves; public bool fire, crystal; }
    [Serializable] public class KeysFile { public string source, doc, note; public int[] keyTable; public KeysCase[] cases; }

    // player_step.json — CODE 7 @11560. doors: 15 x (command, position). sentinelX/Y = -1 when none.
    // out is the point after this clip only; the void keep-out (CODE 7 @11914) is not applied.
    [Serializable] public class PlayerStepCase { public int level; public int[] doors; public int sentinelX, sentinelY, oldX, oldY, newX, newY, outX, outY; public bool shieldPanel; public int panelSide; }
    [Serializable] public class PlayerStepFile { public string source, doc, note; public PlayerStepCase[] cases; }

    // creature_revert.json — CODE 7 @3242. creatures: (x, y) per active creature, flat. out = old when reverted.
    [Serializable] public class CreatureRevertCase { public int oldX, oldY, newX, newY; public int[] creatures; public bool reverted; public int outX, outY; }
    [Serializable] public class CreatureRevertFile { public string source, doc, note; public CreatureRevertCase[] cases; }

    // statistics.json — JT 247, @16600, @16860. Value columns, lines separated by '\r'.
    [Serializable] public class StatisticsCase { public int[] kills; public int dealt, taken, points, treasure, clock; public bool escaped; public int hp, accuracy; public string bodyCountValues, damageValues, scoreValues; }
    [Serializable] public class StatisticsFile { public string source, doc, note; public StatisticsCase[] cases; }

    // scri_similarity.json — JT 21's keyword score, 0..100 (a match needs > 80).
    [Serializable] public class ScriSimilarityCase { public string a, b; public int score; }
    [Serializable] public class ScriSimilarityFile { public string source, doc, note; public ScriSimilarityCase[] cases; }
}
