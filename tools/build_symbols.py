"""Generate formats/symbols.tsv from doc-established facts.

Each entry names its evidence by an anchor string; the doc_ref line number
is resolved at generation time so it tracks the current docs.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "reference" / "docs" / "code" / "inventory"
DOCS = {
    "FORMAT.md": ROOT / "docs" / "FORMAT.md",
    "PID_HANDOFF.md": ROOT / "docs" / "PID_HANDOFF.md",
    "JOURNAL.md": ROOT / "docs" / "JOURNAL.md",
    "README.md": ROOT / "README.md",
    "PID_PROJECT_CONTEXT.md": ROOT / "PID_PROJECT_CONTEXT.md",
}
LINES = {k: p.read_text(encoding="utf-8").splitlines() for k, p in DOCS.items()}
FUNCS = {c: json.loads((INV / f"CODE_{c:02d}.json").read_text())["functions"] for c in range(1, 17)}
JT = {f["jump_table_entry"]: (c, f["start_offset"]) for c, fs in FUNCS.items() for f in fs
      if f["jump_table_entry"] is not None}
STARTS = {(c, f["start_offset"]) for c, fs in FUNCS.items() for f in fs}
A5 = {int(k) for k in json.loads((INV / "a5globals.json").read_text())}

errors = []


def ref(anchor, doc="FORMAT.md"):
    hits = [i for i, l in enumerate(LINES[doc], 1) if anchor in l]
    if not hits:
        errors.append(f"anchor not found in {doc}: {anchor!r}")
        return f"{doc}:?"
    return f"{doc}:{hits[0]}"


# (code, offset_or_None, jt_or_None, name, note, anchor[, doc])
F = [
    # CODE 1
    (1, 392, 8, "tick_delta", "JT 8; tick delta: doubled under TURBO, 0 if under 2 (keeps accumulating), else full count and clears", "Tick delta comes from JT 8, CODE 1 @392"),
    (1, 434, 9, "read_fire_latch", "JT 9; read-and-clear fire latch at device +$22", "The trigger is JT 9, CODE 1 @434"),
    (1, 642, None, "vbl_task", "VBL path; player step applied @642 -> @902 -> @998; @940 is the -$1BCA branch", "Player step is applied in the VBL (CODE 1 @642"),
    (1, 998, None, "vbl_key_actions", "VBL key handling (_GetKeys); action $80 writes fire latch device+$22 = 1", "VBL CODE 1 @998 writes"),
    (1, 4212, 19, "scri_decode", "JT 19; decodes a scri in place: from offset 2, byte i ^= i & $FF, for length - 2 bytes", "The decode is JT 19 (CODE 1 @4212)"),
    (1, 4260, 20, "skip_c_strings", "JT 20; returns the pointer after n NUL-terminated strings", "(JT 70). Bye (item 2) ends the conversation."),
    (1, 4290, 21, "scri_run", "JT 21; corpse-script interpreter: ops 0-5 until done", "#### Instructions (JT 21, CODE 1 @4290)"),
    (1, 4498, None, "scri_op_test", "op 0: test callback on a 4-char code, jump if true", "if test `tttt` is true, jump `oo`"),
    (1, 4540, None, "scri_op_state_jump", "op 1: jump if (state & mask) == value; mask 0 is a goto", "Mask 0 is a plain goto (@4540)"),
    (1, 4582, None, "scri_op_say", "op 2: say string ii, or one of nn strings at random", "picked with `_Random` (@4582, @18340)"),
    (1, 4636, None, "scri_op_prompt", "op 3: read input, 'bye' ends, last word scored against keywords, > 80 jumps", "keywords at string `ii + k` (@4636)"),
    (1, 4914, None, "scri_op_set_state", "op 4: state = (state & ~mask) | value", "`state = (state & ~mm)"),
    (1, 4962, None, "scri_op_event", "op 5: event callback; 'STOP' ends the conversation", "`'STOP'` ends the conversation (@4962)"),
    (1, 6056, None, "keyword_score", "matched * 200 / (len(word) + len(keyword))", "(CODE 1 @6056, `muls.w #$C8`"),
    (1, 6152, None, "ratcliff_match", "Ratcliff/Obershelp matched-character count, A-Z folded (JT 333)", "`matched` is the Ratcliff/Obershelp count (@6152)"),
    (1, 10444, 70, "p2cstr_in_place", "JT 70; Pascal string to C string in place", "converts it to a C"),
    (1, 2108, 14, "path_table_alloc", "JT 14; NewPtr $180: 12 path records x 32 bytes at A5 -$9B4", "allocated by JT 14, freed by JT 15"),
    (1, 2128, 15, "path_table_clear", "JT 15; marks all 12 path records free (length $FFFF)", "allocated by JT 14, freed by JT 15"),
    (1, None, 16, "creature_find_path", "JT 16; creature route to the player: 8x8 window, BFS, crowd cost, diagonals split, <= 28 steps; returns record or -1", "**JT 16 (CODE 1 @2164)** returns"),
    (1, 2302, 17, "path_step", "JT 17; advances a waypoint by the record's next step; frees the record at the end (returns 1)", "@7284 calls JT 17 to advance the waypoint"),
    (1, 2418, 18, "path_free", "JT 18; frees one path record", "freed by JT 15 / JT 18"),
    (1, 2444, None, "path_build_window", "8x8 window around both cells (fails if 8+ apart); void / level change / pillar / closed door blocked; door test @2688", "**Window (@2444).**"),
    (1, 2766, None, "path_count_crowding", "adds 1 per active creature standing on an open window cell", "**Crowding (@2766).**"),
    (1, 2926, None, "path_flood", "breadth-first flood N W E S NW NE SW SE, marks entry direction; crowded cells wait", "**Flood (@2926).**"),
    (1, 3776, None, "path_trace", "walks back from the target, splits diagonals into two steps, <= 28 steps, reverses into a free record", "**Trace (@3776).**"),
    # CODE 2
    (2, 17388, 92, "talk_to_corpse", "JT 92; loads scri $80+n, decodes, builds the context, DLOG 2001, runs JT 21, saves the state word at player +$1B2 + n*2", "it calls JT 92 (CODE 2"),
    (2, 18060, None, "talk_input", "op 3 callback: Speak dialog text field (40 chars) or Bye", "The input routine (CODE 2 @18060)"),
    (2, 18340, None, "talk_say", "op 2 callback: picks one of n strings with _Random and shows it", "picked with `_Random` (@4582, @18340)"),
    (2, 18394, None, "talk_event", "op 5 callback: does nothing", "**Events** (@18394) do nothing"),
    (2, 18406, None, "talk_test", "op 0 callback: 'dark' (no flashlight on), 'lock' (+$1AE running), anything else true", "**Tests** (@18406)"),
    (2, 7868, 80, "level_change", "JT 80; sets player +$54 (level), clears +$142", "on level change (JT 80, CODE 2 @7868)"),
    (2, 11054, 85, "arm_nuclear_device", "JT 85; level 24 only (else STR# 1002[8]); DLOG 2003 code and delay 0..48 h; sets +$1A2 / +$1A4", "Use (JT 214, class 5) calls JT 85"),
    (2, 12386, 91, "alert_str1002", "JT 91; STR# 1002[n] via _ParamText, _Alert 2005 (2006 with flag); true on item 1", "JT 91 (CODE 2 @12386) is the alert"),
    (2, 4, 72, "main_loop", "JT 72; main loop: calls JT 248 tick; reads player +$52 level-exit flag and runs the ending @6106", "main-loop tick via CODE 2 @4"),
    (2, 1622, None, "menu_dispatch", "MenuSelect dispatcher (jump table @2094); Actions item 3 Rest -> JT 231", "at CODE 2 @1622"),
    (2, 2174, None, "", "Contains CODE 2 @2298, cited as the startup call that rebuilds shade tables (JT 184)", "startup (CODE 2 @2298)"),
    (2, 6106, None, "run_ending", "runs the ending; reached from JT 72 when player +$52 (level exit, trigger type_addl 24) is set", "read by JT 72 to run the ending"),
    (2, None, 78, "post_credits", "JT 78; feeds six credits C-strings to the message ring (JT 112)", "in JT 78 (credits)"),
    (2, 8546, None, "load_level_and_position", "load path: save +0x0748 -> A5 -$1AD8; X/Y = cell<<10 + $200 (@8762-8788), 8-byte copy to player+$56 (@8830); no collision check", "via CODE 2 @8546"),
    (2, 9262, None, "init_save_file", "GetResource dpin 128, HLock, three FSWrite (28760; 2876 at pos 8; 227800 from dpin+2876), ReleaseResource", "CODE 2 @9262 does"),
    (2, 9638, None, "read_save_header", "FSRead Saved Games bytes [0,1780) (names + block-index table) into A5 -$1ADC", "CODE 2 @9638 / @9704"),
    (2, 9704, None, "write_save_header", "FSWrite Saved Games bytes [0,1780) from A5 -$1ADC", "CODE 2 @9638 / @9704"),
    (2, 9788, None, "read_player_record", "SetFPos k*2876 + $06F4, FSRead 2876 bytes into player buffer A5 -$1A8A", "CODE 2 @9788 / @9872"),
    (2, 9872, None, "write_player_record", "SetFPos k*2876 + $06F4, FSWrite 2876 bytes from player buffer A5 -$1A8A", "CODE 2 @9788 / @9872"),
    (2, 10066, None, "read_world_block", "SetFPos index*9112 + 30540, FSRead 9112-byte world block into A5 -$1A86", "CODE 2 @10066 `SetFPos`"),
    (2, 10174, None, "write_world_block", "FSWrite of the 9112-byte world block (matches @10066)", "CODE 2 @10174 is the matching"),
    (2, None, 84, "rest_dialog", "JT 84; DLOG 2000 rest dialog; _ModalDialog with filter @15980 until Stop (item 2)", "JT 84 (CODE 2 @10846)"),
    (2, None, 88, "cmd_check_map", "JT 88; Check Map: JT 224(0,0) for the Map, STR# 1002[7] alert if missing; Messages MAP button and Actions menu", "MENU 131 Actions: Check Map"),
    (2, 15980, None, "rest_dialog_filter", "rest dialog filter; every 60 ticks calls JT 249", "CODE 2 @15980 to"),
    (2, None, 95, "play_sound", "JT 95; play_sound(id, channel, mode, distance, angle): random variant, mix, channel interrupt rule, pitch mode", "### Playing a sound (JT 95, CODE 2 @19392)"),
    (2, 18718, None, "sound_hw_caps", "reports multichannel and stereo capability", "only if the hardware has it (@18718)"),
    (2, 18830, None, "sound_configure", "applies the channel setting and stereo flag, reopening channels on change", "### Channels (@18948, @18830)"),
    (2, 18934, 93, "set_pitch_mode", "JT 93; A5 -$1AB0 = 0 / 1 / 2 (half / normal / double rate on channels 1+)", "doubled when it is 2. JT 93 sets"),
    (2, 18948, None, "sound_open_channels", "opens or disposes 1 or 3 sampled-sound channels, mono or stereo, with fallbacks", "Each channel is `_SndNewChannel(sampledSynth,"),
    (2, 19326, 94, "sound_stop_all", "JT 94; quiets and flushes every channel", "JT 94 stops everything"),
    (2, 19916, 96, "sound_channel_busy", "JT 96; busy flag of channel n", "JT 96 asks whether a channel is busy"),
    (2, 19954, None, "sound_done_callback", "channel completion callback: clears the busy flag", "The callback (@19954)"),
    (2, 19986, None, "sound_evict_group", "releases the least recently used sound group", "least recently used group is released (@19986)"),
    (2, 20192, None, "sound_load_group", "loads snd id..id+4 (stops at the first missing) as one group", "@20192 loads"),
    (2, 20388, None, "sound_find_group", "finds a loaded sound group by id", "@20388 finds the sound group"),
    (2, 20440, None, "sound_restore_rate", "restores the sample rate patched into a channel's last sound", "sound’s rate (@20440)"),
    (2, 20496, None, "sound_quiet_channel", "quietCmd + flushCmd, clears busy", "`quietCmd` and `flushCmd` (@20496)"),
    (2, 20580, None, "sound_mix", "loudness from distance (floor 32), left / right from the angle", "### Distance, direction and mixing"),
    # CODE 3
    (3, 1338, None, "create_inventory_window", "_NewCWindow, refCon $82; window ptr A5 -$1592", "| inventory | CODE 3 @1338 |"),
    (3, None, 99, "cmd_examine", "JT 99; Examine: modal popup with item picture, bold name, STR# 1001 text; MENU 131 item 6", "Examining an item (JT 99)"),
    (3, None, 101, "cmd_drop", "JT 101; Drop command (inventory button, MENU 131 item 5)", "JT 101, Examine is JT 99"),
    (3, None, 102, "inventory_slot_selection", "JT 102; inventory slot selection", "JT 101, Examine is JT 99"),
    (3, 6304, None, "create_player_window", "_NewCWindow, refCon $83; window ptr A5 -$1596", "| player | CODE 3 @6304 |"),
    (3, None, 105, "draw_crystal_name", "JT 105; Player window ready-crystal name (slot +$192), rect 130,52,232,64", "| Crystal name | 130, 52, 232, 64 |"),
    (3, None, 107, "draw_health", "JT 107; Player window Health bar/text from player +$60/+$62 via @7964", "| Health | 6, 6, 232, 20 |"),
    (3, None, 108, "draw_power", "JT 108; Player window Power bar from +$194 vs crystal word 2 via @7964", "| Power | 6, 26, 232, 40 |"),
    (3, None, 109, "draw_proficiencies", "JT 109; Player window proficiency rows via @9462 / @8762", "| Proficiencies | @19266 per row |"),
    (3, 7964, None, "draw_stat_bar", "Health/Power bar from raw pair plus '%d of %d' / '%d.%d of %d' text (/10)", "| Health | 6, 6, 232, 20 |"),
    (3, 8762, None, "draw_player_panel_row", "per-row Player window draw: headings, Progress sentence STR# 2013[4]/[5] (level +$84 height10 /10, score of 41, treasure), proficiency rows", "CODE 3 @8762 draws it into the GrafPort"),
    (3, 9462, None, "next_proficiency_row", "walks player +$66 stride 6 skipping rank 0; returns STR# 2006 index and rank", "call @9462, which"),
    (3, 9618, None, "create_messages_window", "_NewCWindow, refCon $81; window ptr A5 -$158E; loads STR# 2010 button labels @9946 (not a JT entry)", "| messages | CODE 3 @9618 |"),
    (3, 10176, None, "messages_button_click", "Messages REST/SEARCH/MAP click: _FindControl via @18778; part 1 -> JT 231, 2 -> JT 232, 3 -> JT 88", "CODE 3 @10176"),
    (3, None, 112, "post_message", "JT 112; append to the 20x80 message ring at A5 -$1680, index -$167C", "Append is JT 112 @10276"),
    (3, None, 113, "draw_clock", "JT 113; Messages window clock: player +$06 + $113190 ticks, STR# 2009, format @10700", "JT 113 `_SetPort`s"),
    (3, 13312, None, "create_view_window", "_NewCWindow, refCon $80; window ptr A5 -$1586; view record -614/+409 stored @13656/@13664", "| view | CODE 3 @13312 |"),
    (3, 17836, None, "load_string_list", "GetResource 'STR#' (id, count, dest); used for STR# 2010 / 2011 button labels", "`jsr` @17836, which does"),
    (3, 18778, None, "find_control", "_FindControl wrapper used by the Messages button click", "calls `_FindControl` (CODE 3 @18778)"),
    (3, 24278, None, "", "JT 143; contains @24450 / @24922, cited as the level load/unload calls to JT 184", "load/unload (CODE 3 @24450 / @24922)"),
    # CODE 4
    (3, 10240, 111, "post_message_beep", "JT 111; plays 10040 on channel 2 and posts a message", "message beep (JT 111)"),
    (5, 18678, 203, "screen_flash", "JT 203; screen flash by type; type 7 also runs JT 251", "→ JT 203 → JT 251"),
    (7, 13574, 251, "damage_flash_sound", "JT 251; sound 10030 on channel 1 and a 6-tick screen effect", "→ JT 203 → JT 251"),
    (5, 5038, None, "draw_sprite", "objects, directions 0-3: per-column scale table, linear v, one shade band, texel 0 skipped", "Objects (types 1 and 2, directions 0–3) are drawn by @5038"),
    (5, 6398, None, "draw_decal_wall", "wall span whose shape has a decal layer: decal texel 0 shows the base tile", "@6398 for walls"),
    (5, 7282, None, "fill_floor_ceiling_span", "floor and ceiling above and below one wall span", "@7282 above and below each wall"),
    (5, 7536, None, "fill_floor_ceiling_gap", "floor and ceiling across x where no wall covers; reads A5 -$17FA", "@7536 for gaps"),
    (5, 7806, None, "edge_step_init", "16.16 DDA from (x0, y0) to (x1, y1) for a span's top or bottom edge", "**Span record** (`@14006`"),
    (5, 7906, None, "edge_step", "advance the edge DDA one column (rounded y)", "**Span record** (`@14006`"),
    (5, 8128, None, "wall_column_pixels", "one wall column: texel by 16.16 v, band row or next by LFSR vs fraction", "### Texture mapping: walls are perspective-correct"),
    (5, 7998, None, "wall_column_pixels_2x", "low-detail twin of @8128 (2x2 blocks)", "(@7998, @8230, @8470, @8746, @9054)"),
    (5, 8298, None, "wall_column_unshaded", "wall column with band row 0 only", "(@8298 / @8230: band row 0 only)"),
    (5, 8230, None, "wall_column_unshaded_2x", "low-detail twin of @8298", "(@8298 / @8230: band row 0 only)"),
    (5, 8346, None, "decal_column_pixels", "decal wall column: decal texel 0 falls back to the base tile", "Its pixel loops are @8346 and @8470."),
    (5, 8470, None, "decal_column_pixels_2x", "low-detail twin of @8346", "Its pixel loops are @8346 and @8470."),
    (5, 8624, None, "sprite_rows", "sprite rows through the x table; texel 0 skipped; dithered band", "Pixel loops: @8624 normally; @8908"),
    (5, 8746, None, "sprite_rows_2x", "low-detail twin of @8624", "(@7998, @8230, @8470, @8746, @9054)"),
    (5, 8908, None, "sprite_rows_translucent", "texels 1-15 remap the pixel behind (table[texel*256 + pixel]); 16+ draw", "Pixel loops: @8624 normally; @8908"),
    (5, 9054, None, "sprite_rows_translucent_2x", "low-detail twin of @8908", "(@7998, @8230, @8470, @8746, @9054)"),
    (5, 10340, 195, "build_span_list", "JT 195; walks cells (@12052) and fills the span list", "**JT 195 (@10340)** builds"),
    (5, 11164, 197, "rasterise_spans", "JT 197; sorts spans, fills floor/ceiling, draws each span", "**JT 197 (@11164)** sorts"),
    (5, 15578, None, "span_compare", "qsort comparator: type; walls by left x; objects far to near by mean depth", "**JT 197 (@11164)** sorts"),
    (5, 15682, None, "clip_face", "near plane 51 and side planes (view+$30); drops faces outside", "**Clipping (@15682).**"),
    (5, 16030, None, "clip_to_side_plane", "moves an endpoint onto a side plane; returns the fraction kept", "@16030 moves a clipped endpoint"),
    (4, 3730, 162, "play_sound_at_object", "JT 162; wrapper for JT 163", "World sounds go through JT 163 (CODE 4 @3772; JT 162 is a wrapper)"),
    (4, 3772, 163, "play_sound_at", "JT 163; distance (JT 151) and angle (arctan(player - source) - facing), then JT 95", "World sounds go through JT 163 (CODE 4 @3772; JT 162 is a wrapper)"),
    (4, 4386, 165, "arena_set_wave_type", "JT 165; level 24: monster_list[1] = wave type from A5 -$1862, frequency $100", "Above 11 it resets to 0; JT 165"),
    (4, 4428, 166, "arena_spawn_wave", "JT 166; level 24: places the wave count on x 12..16, y 14..19, skipping (14,16)", "the 5 × 6 block x 12..16"),
    (4, 4582, 167, "arena_exit_cell", "JT 167; level 24 cell (14,13): 0 floor, 1 level change to exit (+$1A8 == 12); clears +$140 / +$13A", "JT 167 (@4582) with 0 makes cell (14,13)"),
    (4, 5570, 168, "create_world_item", "JT 168; creates a world item (t2, world +$25C) of an id on a cell", "JT 168 (CODE 4 @5570) creates item 16"),
    (4, 4, None, "wrap_angle_512", "JT 144 per inventory (docs say JT 331); wraps an angle into 0..511 by adding/subtracting $200", "CODE 4 @4 (JT 144) wraps into"),
    (4, None, 145, "step_along_heading", "JT 145; delta = table[facing] * speed >> 10 added to X/Y (player, creature walk, projectiles)", "JT 145 (CODE 4 @38)"),
    (4, None, 146, "rotate_to_view", "JT 146; world point to view: depth = (cos*dx + sin*dy) >> 10, lateral = (cos*dy - sin*dx) >> 10", "Rotation: JT 146 (CODE 4 @116)"),
    (4, None, 147, "build_trig_tables", "JT 147; heap-fills the 512-word tables at A5 -$1A8E / -$1A92", "heap-filled by JT 147"),
    (4, 1028, 148, "arctan_512", "JT 148; arctangent returning 0..511 against table A5 -$1A96", "JT 148 (CODE 4 @1028, the arctangent"),
    (4, None, 149, "seed_random", "JT 149; seeds the JT 150 LFSR (A5 -$1A98) from low-memory Time ($20C)", "seeded from Mac low-memory Time"),
    (4, 1304, 150, "random", "JT 150; global RNG, 16-bit Galois LFSR taps $B400, seed A5 -$1A98", "JT 150 (CODE 4 @1304) is a 16-bit Galois LFSR"),
    (4, 1362, 151, "octile_distance", "JT 151; octile metric min + (max >> 1); player-step revert < $154", "JT 151 (CODE 4 @1362) is"),
    (4, 1466, 152, "alloc_world_buffers", "JT 152; NewPtr $2398 -> A5 -$1A86, $41C2 -> -$1A82, $0B3C -> -$1A8A", "CODE 4 @1466 (jump table entry 152)"),
    (4, 1566, 155, "cell_wall_word", "JT 155; maps dir 0..7 to a cell wall word (current/neighbour edges, corner slots)", "JT 155 (CODE 4 @1566) maps dir to word"),
    (4, None, 157, "object_insert", "JT 157; object table (world +$3D8, 500x16) insert", "Jump table entry 157"),
    (4, None, 158, "object_free", "JT 158; object table free: writes $FFFE to +$0E", "inserts, 159 updates, 158 frees"),
    (4, None, 159, "object_update", "JT 159; object table update (creature walk write path)", "inserts, 159 updates, 158 frees"),
    (4, None, 161, "door_blocks", "JT 161; door collision: blocks iff position > $200 (cmpi/bgt @3690) or command == 2", "JT 161 (CODE 4 @3690)"),
    (4, None, 164, "build_labyrinth", "JT 164; level 13 load: fill void, carve a new maze (@6864), walls (@1798), clear the world block, exits, Violet Crystal, 20 Shocking Spheres, scenery", "JT 164 (CODE 4 @3884) runs on every load of level 13"),
    (4, 1798, None, "labyrinth_walls", "pass 1 wall words from void adjacency (callback @5026); pass 2 corner table at A5 -$1A7E", "3. **Walls (@1798, callback @5026).**"),
    (4, 4752, None, "labyrinth_decorate", "5 in 8 empty floor cells get scenery $CE80 + random % 14", "**Decoration** (@4752)"),
    (4, 4900, None, "labyrinth_is_solid", "true if the cell is not floor (nibble != 1)", "callbacks @4956 (set cell) and @4900"),
    (4, 4956, None, "labyrinth_set_cell", "nibble 0 (void) or 1 (floor); object chain cleared", "@7854 sets every cell to void through @4956"),
    (4, 5026, None, "labyrinth_wall_word", "tag << 13 | $100 | (random & 1)", "3. **Walls (@1798, callback @5026).**"),
    (4, 5266, None, "labyrinth_make_exit", "nibble 3, type_addl k, exit object; sets the arrival if exit k leads back", "becomes exit 0, 1, 2, 3 (@5266"),
    (4, 5402, None, "labyrinth_spawn", "20 Shocking Spheres (type 7) on random empty floor cells", "**Creatures** (@5402)"),
    (4, 6614, 173, "step_relative", "JT 173; move a cell forward / sideways in direction 0 W, 1 S, 2 E, 3 N", "JT 173 steps forward"),
    (4, 6742, None, "on_area_border", "true if the cell is on the area's outer edge", "next cell is not on the"),
    (4, 6864, None, "labyrinth_carve", "randomised depth-first carver, own LFSR, runs of 2-3, loops 7 in 16", "2. **Carve (@6864).**"),
    (4, 7470, None, "labyrinth_open_loop", "carves the next cell if the one beyond is already floor", "@7470 carves the next cell"),
    (4, 7618, None, "labyrinth_can_carve", "next cell inside; two-ahead, its sides and the next cell all solid", "A direction is open (@7618)"),
    (4, 7854, None, "labyrinth_fill", "sets every cell of the area through the set-cell callback", "1. **Fill.** @7854"),
    (4, 7930, None, "labyrinth_push", "push a direction on the carve stack", "8 KB direction"),
    (4, 7956, None, "labyrinth_pop", "pop a direction; -1 when empty", "8 KB direction"),
    (4, 7990, None, "labyrinth_rng", "16-bit Galois LFSR, taps $B400, returns state & $7FFF", "16-bit LFSR (@7990"),
    # CODE 5
    (5, 42, 176, "copy_rect_longs", "JT 176; long-copy blit, width/4 longs per row plus dest skip; s1 overlay patch from @2030, no transparency", "blits via @42"),
    (5, 94, 177, "alloc_render_tables", "JT 177; render allocations incl. shape cache $400 (@108) and floor/ceiling table $1000 (@168)", "in JT 177 @168"),
    (5, 484, 178, "build_snapshot_remap", "JT 178; copies band 9 of A5 -$17BA and blacks out $6A..$79 in a 256-byte remap for a 2D CopyBits snapshot", "JT 178 (@484)"),
    (5, None, 179, "build_floor_ceiling_table", "JT 179; fills the A5 -$17FA scanline table (fade / black band / fade) via @4742", "Filled by JT 179"),
    (5, 1138, 184, "shape_cache_sync", "JT 184; releases/loads .256 cache slots (A5 -$17B6) via @4892; rebuilds shade tables", "Jump table entry 184 (CODE 5 @1138)"),
    (5, 1454, None, "unpack_object_descriptor", "unpacks an object/pillar shape descriptor; s1 +$8 width, +$A height, +$C lift", "@1454 (objects / pillars) unpack"),
    (5, 1618, None, "unpack_wall_descriptor", "unpacks a 16-bit wall descriptor (s1 7 bits, selector 6, tag 3); overlay blit test @2030", "CODE 5 @1618 (walls) and CODE 5"),
    (5, 2986, None, "collect_color_runs", "collects unique 6-byte RGB records of every loaded .256 into runs (shade generation)", "Runs are collected by @2986"),
    (5, 3884, None, "group_color_runs", "groups collected RGB records into runs for the shade tables", "grouped by @3884"),
    (5, 4044, None, "build_shade_table", "shade table generation: out[band][i] = i + ((N-1-off)*band)/14, band 15 forced to $0F", "Shade table generation, CODE 5 @4044"),
    (5, 4332, None, "fill_shade_bank", "fills the $1000 remap banks with a divide by 15 and a window origin", "Filled by @4332"),
    (5, 4742, None, "fade_scanline_fill", "floor/ceiling fade fill: dithered longs of $6A..$78 / $0F using A5 -$17F6", "@4742 (`4E 56 FF FE`"),
    (5, 4892, None, "load_256", ".256 resource loader (GetResource), decompresses via CODE 8 @2206", "to the `.256` loader at CODE 5 @4892"),
    (5, 5708, None, "draw_wall_span", "wall span drawer: shade band from octagonal depth, LFSR dither seeded from A5 -$17A0", "Wall span drawer @5708"),
    (5, 12052, None, "cell_walk_bfs", "per-cell walk: unbounded 4-way BFS, visited bitset A5 -$2EA; tag-0 emit gates @12188-@12336", "The per-cell walk (@12052)"),
    (5, 13440, None, "draw_wall_face", "places a wall face as a tag span on a cell edge (also @13722, chamfer @13550); secret doors drawn through it", "Drawn as normal walls via @13440"),
    (5, 14006, None, "project_face_span", "projects a face to a screen span (screen X @14178); sets span+$18 = 0, +$1C = $10000", "Emitted as **three** quads by CODE 5 @16202 via @14006"),
    (5, 16202, None, "draw_door", "nibble-2 door leaf: three quads (+256 face, +768 face, leading cap) via @14006", "Emitted as **three** quads by CODE 5 @16202 via @14006"),
    (5, 16912, None, "", "Per-cell dispatch target for sector nibble 3; role not stated", "| 3 | @16912 |"),
    (5, 17146, None, "draw_secret_door", "nibble-5 secret door, drawn as a normal wall via @13440", "| 5 | @17146 (secret door"),
    (5, 17190, None, "draw_cell_dispatch", "per-cell draw dispatcher by sector nibble, then the object chain from sector+$C; billboard extents @17522-@17650", "CODE 5 @17190 is the **per-cell draw dispatcher**"),
    (5, 17892, None, "draw_weapon_overlay", "first-person weapon overlay, descriptor $C000 | (w2 << 7) | frame, bottom-centre of the view", "Drawn by CODE 5 @17892"),
    # CODE 6
    (6, 4, 207, "is_container", "JT 207; catalog w6 > 0", "JT 207 CODE 6 @4"),
    (6, None, 208, "is_open_container", "JT 208; JT 207 AND state bit 1 (open/expanded)", "JT 208 = JT 207 (catalog w6 > 0) AND"),
    (6, 106, 209, "format_inventory_line", "JT 209; inventory line: STR# 2000 name, magazine ' (x%d)' or STR# 2008[0], class suffix", "Built by jump table entry 209, CODE 6 +106"),
    (6, 418, None, "item_treasure", "returns catalog w5 (treasure)", "CODE 6 @418 reads it"),
    (6, 448, None, "item_points", "returns catalog w2 (points)", "CODE 6 @448 reads it"),
    (6, 478, None, "item_weight", "returns catalog w3 (weight, 1/28 kg)", "CODE 6 @478 reads it"),
    (6, 508, None, "item_bulk", "returns catalog w4 (bulk); dead w1==1 branch adds record +$4", "CODE 6 @508 returns this word"),
    (6, 578, 211, "item_sprite_descriptor", "JT 211; (w0 & $7F) | $C000 sprite descriptor", "JT 211 CODE 6 @578"),
    (6, 616, None, "can_insert", "container insert gate: @794 compatibility and w6 >= fill + bulk; Cedar Box admit list", "**Container fill (CODE 6 @616).**"),
    (6, 794, None, "item_accepts", "catalog w7 compatibility: exact id, $FFFF any, $FFFA ids 53-55, $FFFB ids 58-60", "CODE 6 @794: equals"),
    (6, 898, 212, "inventory_move", "JT 212; inventory move/insert (also loads/unloads magazines); calls @616 then @7314", "JT 212 (CODE 6 @898) is the inventory move/insert"),
    (6, None, 213, "toggle_container_open", "JT 213; eor.w #2 on record state (open/expanded)", "JT 213 toggles with"),
    (6, 8056, 234, "speak_with_crystal", "JT 234; on a corpse sector (nibble 6, addl < $80) runs JT 92 for that corpse", "reaches JT 234 (CODE 6 @8056"),
    (6, 1534, 214, "use_item", "JT 214; Use by catalog w1 class: potions, Easter Egg, ready weapon/crystal, Map, Nuclear Device, Radio Beacon, Alien Pipes, worn toggles", "Use is JT 214 (CODE 6 @1534)"),
    (6, 7820, None, "take_level_change", "change level through the player's nibble-3 cell and its level_change_list entry", "calls CODE 6 @7820 to"),
    (6, None, 215, "drop_item", "JT 215; drop: @8206 with multiplier -1 (@3164)", "drop multiplier −1 at JT 215 @3164"),
    (6, None, 216, "pickup_item", "JT 216; pickup copies the t2 record; @8206 with multiplier +1 (@3686)", "pickup multiplier +1 at JT 216 @3686"),
    (6, 3870, 217, "format_weight", "JT 217; weight display: sum w3 / 28 via _FP68K, STR# 2016 '%3.2f kg'", "**Weight display (JT 217).**"),
    (6, 4240, None, "total_inventory_weight", "walks the tree from player +$33A with callback @5634 (add w3)", "@4240 walks the inventory tree"),
    (6, 4284, None, "container_fill", "current fill: sum of @508 bulk over children", "Current fill is @4284"),
    (6, 4354, None, "item_treasure_total", "accumulates w5 (children included when w6 > 0) via @5758", "CODE 6 @4354 / @5758 accumulate it"),
    (6, None, 219, "count_visible_rows", "JT 219; inventory visible-row count via callback @5788", "JT 219’s callback at CODE 6 @5788"),
    (6, None, 221, "find_parent", "JT 221; inventory find-parent (not delete)", "JT 221 is find-parent"),
    (6, None, 223, "inventory_row_depth", "JT 223; nesting depth for indent (depth+1)*18 via @5974", "JT 223 walks depth"),
    (6, 4800, 224, "find_item_by_id", "JT 224(id, flag): walk inventory for an item id; flag 1 = do not descend", "calls JT 224 (@4800)"),
    (6, 5098, 227, "cedar_box_clone", "JT 227; Cedar Box clone from player +$146/+$148 into box 8 (sibling overwrite)", "JT 227 (CODE 6 @5098) writes a newly created"),
    (6, 5590, None, "walk_inventory_from", "inventory walker entry starting at a record's +$4 child", "via walker @5590 starting at"),
    (6, 5634, None, "weight_sum_cb", "walker callback: add catalog w3", "@5634 (add w3)"),
    (6, 5690, None, "bulk_sum_cb", "walker callback: add @508 bulk over children", "CODE 6 @5690 adds that value over children"),
    (6, 5758, None, "treasure_sum_cb", "walker callback: accumulate catalog w5", "CODE 6 @4354 / @5758 accumulate it"),
    (6, 5788, None, "count_visible_row_cb", "JT 219 callback: count a visible row, stop descent unless JT 208", "JT 219’s callback at CODE 6 @5788"),
    (6, 5838, None, "walk_inventory_tree", "default tree walker: +$4 children then +$6 siblings; descends on JT 207", "CODE 6 @5838 walks"),
    (6, 5974, None, "count_depth_walk", "counts depth, descending only into expanded containers (JT 223)", "(@5974 counts"),
    (6, 6098, None, "inventory_unlink", "inventory tree unlink", "Add and unlink are @6354 and @6098"),
    (6, 6354, 229, "inventory_add", "JT 229; inventory tree add/link (first child via word 2, else last sibling word 3)", "Add and unlink are @6354 and @6098"),
    (6, 6874, None, "lead_box_gemstone_cb", "walker callback: target id 32 AND node id 10 AND state bit 1 clear", "hard-coded in callback @6874"),
    (6, 7314, None, "cedar_box_remember", "on insert into id 8: player +$146 = id, +$148 = word 2, +$144 = 3600", "gate it calls CODE 6 @7314"),
    (6, 7620, 231, "cmd_rest", "JT 231; Rest: refusal checks, then JT 108, JT 105, JT 84", "JT 231 (CODE 6 @7620) is Rest"),
    (6, None, 232, "cmd_search", "JT 232; Search (Messages button part 2, Actions menu)", "part 2 → JT 232 (Search)"),
    (6, 8206, None, "apply_item_score", "pickup/drop: player +$0A += w2, +$0C += w5 * multiplier", "CODE 6 @8206 adds catalog w2 on pickup/drop"),
    (6, 8402, 235, "add_proficiency_xp", "JT 235; adds hit damage to +$66 XP and promotes rank against A5 -$A2C", "(CODE 6 @8402), called from fire"),
    (6, None, 237, "apply_damage", "JT 237; damage to the PLAYER (class, amount, sound, cause); +$140 shield absorbs any class but -1; class 4 poisons", "not JT 237 (JT 237 only damages the player)"),
    (6, 9046, 239, "shade_divisor", "JT 239; view+$14: 7 IR goggles, 5 flashlight, else 3", "from JT 239 (CODE 6 @9046)"),
    # CODE 7
    (7, 4, 240, "creature_def", "JT 240; reads the creature catalog A5 -$104A, stride $5C", "read by JT 240 (CODE 7 @4)"),
    (7, 354, None, "step_creature_projectiles", "steps the creature projectile list (player +$2DA, cap 6); frame periods vs catalog +$58/+$5A", "Stepped by @354"),
    (7, 1188, None, "creature_tick", "creature tick; state dispatch (states 0-4) at @1434, jmp table @1462; clears pain bit @1226", "Dispatch is in the creature tick at CODE 7 **@1434**"),
    (7, 2002, None, "hitscan", "player hitscan; hit applied by @2536 the same tick", "@2002 (hitscan; applies @2536 the same tick)"),
    (7, 2536, None, "creature_apply_hit", "applies a hitscan hit; with catalog +$0C and pain bit enters state 3", "@2002 (hitscan; applies @2536 the same tick)"),
    (7, 3242, None, "creature_proximity_revert", "reverts a player step that moves within $154 of a creature (gated by A5 -$1BCA)", "Creature proximity revert (@3242)"),
    (7, 3578, 245, "wake_creatures", "JT 245; creature wake by Manhattan distance (JT 331); radius $2000 / $0A00", "@3578 / JT 245"),
    (7, None, 246, "stalker_catalog_poke", "JT 246; type 14 immunity +$08: $FFFF on every level load, $FF3F (guns hurt) when last of level 24's twelfth wave", "Every level load also calls JT 246 with 1"),
    (7, None, 242, "draw_wake", "JT 242; renderer calls it per drawn creature; wakes within $A00; gated on A5 -$1BCA", "| 2560 | `$0A00` | 2.5 | JT 242 (CODE 7 @190)"),
    (7, 10634, None, "trigger_dispatch", "nibble-4 trigger by type_addl from JT 250; values < 128 fire once (player +$14A bitset)", "### Trigger values (CODE 7 @10634)"),
    (7, 13138, None, "clock_tick", "clock +$06 += adjusted delta; bomb (+$1A4) and 132-hour deaths; +$1AE door timer; +$142 swarm bites", "@13138, which gets JT 248"),
    (7, 14254, None, "step_respawn_roll", "per player step (JT 250): random byte into respawn @14300 with flag 0", "CODE 7 @14254 from JT 250"),
    (7, 14860, None, "violet_pod", "violet pod ($D302) in the cell: 20 damage, clears +$142, sprite becomes $D303", "@14860 walks the cell"),
    (7, 4288, None, "creature_attack", "creature attack when runtime +$08 > catalog +$36: melee if +$38 != 0, else projectile @8964", "@4288 when runtime `+$08 >` catalog `+$36`"),
    (7, 5450, None, "los_ray", "attack line of sight; stops only on nibble 0 (void) and 7 (pillar), not doors", "Attack LOS is @5450"),
    (7, 6134, None, "creature_deactivate", "marks object +$A with $8000 and compacts player +$218", "Deactivation is @6134"),
    (7, 6460, None, "creature_walk_anim", "walk / anim body for creature states 0 and 1", "@6460 is the walk / anim body for states 0 and 1 only."),
    (7, 6976, None, "creature_walk_write", "creature walk write path -> JT 159; no door test; sector = raw >> 10", "(CODE 7 @6976 → JT 159) has no door test"),
    (7, 7284, None, "creature_set_heading", "JT 17 to the next waypoint, then heading +$A = JT 148 toward its centre; route end sets $3 = $FF", "@7284 calls JT 17 to advance the waypoint"),
    (7, 7392, None, "creature_move_allowed", "refuses a creature step only for another creature within octile 340, the player within 425, or a Green Ooze while poisoned; no wall test", "Only @7392 can"),
    (7, 1938, 244, "creature_mark_repath_all", "JT 244; sets path-dirty and $3 = $FF on every active creature (level load)", "(JT 244, CODE 7 @1938"),
    (7, 8076, None, "creature_set_state", "writes state, preserving bit 7: ($2 & $80) | new_state", "@8076 preserves it"),
    (7, 8280, None, "creature_remove", "removes a dead creature's slot (state 4)", "@8280 removes the slot"),
    (7, 8964, None, "spawn_creature_projectile", "spawns a creature projectile (player +$2DA, stride 16, cap 6)", "Spawn @8964"),
    (7, 9242, 248, "world_tick", "JT 248; main-loop tick: fire @16404, timed-effects pulse, door/creature/projectile dt", "JT 248 (CODE 7 @9242,"),
    (7, 9428, 249, "rest_tick", "JT 249; rest step every 60 ticks: player +$12E += $6270, heal, @12696 flag 1, respawn @14300", "Every 60 ticks the filter calls JT 249 (CODE 7 @9428)"),
    (7, 12696, None, "timed_effects_pulse", "timed effects (gemstone drain, potions, poison, crystal charge, trigger-23 timer); Cedar Box: JT 227 on +$144 expiry or rest", "@12696 is the timed-effects pulse"),
    (7, 14142, 252, "door_proximity_trigger", "JT 252; steps four neighbours, calls @15020 with the neighbour's type_addl as door index", "via @14142 which steps four neighbours"),
    (7, 14300, None, "respawn_creature", "monster_list roll (slot spawns if roll < frequency) on empty nibble-1 floor near the player, cap 12; from rest and every step", "Respawn is @14300, reached two ways"),
    (7, 15020, 253, "door_command", "JT 253; door-command writer for a door_list index", "@15020 with the neighbour"),
    (7, 15230, None, "door_tick", "door ticker: cmd 1 toward 0, cmd 2 toward $400 (clamped), rate from A5 -$8E0", "Ticker @15230"),
    (7, None, 254, "build_door_descriptors", "JT 254; builds face (tag 1) and cap (tag 4) descriptors from the A5 -$8E0 row", "JT 254 builds **two** descriptors"),
    (7, 16404, None, "player_fire", "player fire: RoF timer +$19A, ammo, animation, hitscan, XP (to @17100)", "Routine CODE 7 @16404 to @17100"),
    (7, 17270, 257, "ready_weapon", "JT 257; readies weapon: +$198 slot, +$19A = 1, clears +$19C", "JT 257 (CODE 7 @17270) sets"),
    (7, 17570, None, "weapon_damage", "damage = base + (rank - cells) * base / 5; base by weapon/magazine id; knife flat 20", "CODE 7 @17570, rank read at @17780"),
    (7, None, 260, "format_accuracy_panel", "JT 260; formats +$C2 shots / +$D6 hits for the DITL 2019 Accuracy panel", "JT 260 formats those for the DITL 2019 Accuracy"),
    (7, 18620, None, "lookup_weapon_record", "finds a weapon id in the 5-record table A5 -$810; no fallback (Colt .45 crash)", "@18620 has no fallback"),
    (7, 18678, None, "autoload_magazine", "autoload: find a magazine, replace, timer = w8, state 2; Cedar Box timer", "Autoload is CODE 7 @18678"),
    (7, 4878, None, "", "Docs: hit half-extents 113 vs creature, 256 vs player; catalog +$52 is its argument", "Hit half-extents at @4878"),
    (7, 5886, None, "", "Contains @5998, which writes state $80 at creature activation (spawn)", "Set at activation (@5998 writes"),
    (7, 11344, None, "", "Contains the player-step creature range test: cell Manhattan <= 2 activates, >= 8 drops", ">= 8` drops (@11344)"),
    # CODE 8
    (8, 970, 272, "fetch_indexed_string", "JT 272; fetches STR# (dest, resource id, index) with no format arguments", "fetches an indexed STR#"),
    (8, 2206, 279, "decode_256_rle", "JT 279; .256 decompressor: b < $80 run b+3, else literal b-$7F; stop at declared size", "#### Decompression (CODE 8 @2206)"),
    # CODE 11
    (11, 4, 305, "datainit_expand", "JT 305; Think C DATAINIT expander, 7592-byte A5 image from CODE 11 +454", "Expander: jump table entry **305**, CODE 11 file offset 4."),
    # CODE 14
    (14, 4, 331, "abs_long", "JT 331; abs of one long (checked from bytes); callers sum two calls for the Manhattan wake metric", "which is a one-argument `abs`"),
    (14, 86, 333, "tolower", "JT 333; adds 32 to $41-$5A (checked from bytes)", "with A–Z folded to lower case (JT 333)"),
    (14, 1178, 341, "strcmp", "JT 341; C strcmp, case-sensitive", "(`strcmp` JT 341 against"),
    (14, 1368, 344, "strtok", "JT 344; C strtok with saved pointer at A5 -$1C0", "The text is split with `strtok`"),
    (14, 1246, 343, "strlen", "JT 343; strlen of a C string (checked from bytes)", "JT 343 (CODE 14 @1246) is `strlen`"),
    # CODE 15
    (15, 4402, 348, "sprintf", "JT 348; C runtime sprintf: output record (dest, limit $7FFFFFFF), formatter CODE 15 @4638, NUL-terminates (checked from bytes)", "The `sprintf` is JT 348 (CODE 15 @4402): it builds"),
]

# (disp, name, size, note, anchor[, doc])
G = [
    (-7118, "run_flag", "", "run toggle: DATAINIT 0, written by CODE 3 @14402; caps VBL accumulator at 7, doubles JT 8 delta (TURBO)", "Run toggle is A5 `-$1BCE`"),
    (-7116, "dead_light_flag", "byte", "DATAINIT 0, no writer; its JT 239 branch (view+$14 = 5) is unreachable", "| `-$1BCC` (7116) | byte |"),
    (-7114, "proximity_revert_enable", "byte", "DATAINIT 1, no writer; gates proximity revert @3242, VBL @940, JT 164 @4348", "| `-$1BCA` (7114) | byte |"),
    (-7064, "key_table", "26x6", "VBL key table", "26-entry key table at A5 `-$1B98`"),
    (-6876, "save_name_table", "1780", "Saved Games [0,1780): 10 x 128 names + 10 x 25 u16 block-index table", "those 1,780 bytes into A5 `-$1ADC`"),
    (-6872, "current_level", "", "dungeon / level index; load path stores save +0x0748 here (CODE 2 @8546); CODE 2 @8436 copies it to file 0x06C2", "Load path pushes this into A5 `-$1AD8`"),
    (-6808, "rng_seed", "u16", "JT 150 LFSR state, seeded by JT 149", "seed at A5 `-$1A98`"),
    (-6806, "atan_table", "", "table used by the CODE 4 @1028 arctangent", "the arctangent against A5"),
    (-6802, "sin_table", "512xu16", "sine words per facing, heap-filled by JT 147", "Tables are 512 words at"),
    (-6798, "cos_table", "512xu16", "cosine words per facing, heap-filled by JT 147", "Tables are 512 words at"),
    (-6794, "player_ptr", "ptr->2876", "live player record (NewPtr $0B3C, JT 152); save blob is a raw dump", "pointer A5 `-$1A8A` (6794)"),
    (-6790, "world_block_ptr", "ptr->9112", "9112-byte world block (NewPtr $2398, JT 152); object table at +$3D8, doors at +$39C", "does `NewPtr $2398` (9,112)"),
    (-6786, "level_record_ptr", "ptr->16834", "live Maps level record (NewPtr $41C2, JT 152); +$84 height10", "and `$41C2` into `-$1A82`"),
    (-6138, "floor_ceiling_scanlines", "4096", "u32 per screen row, blitted as floor/ceiling pixels; filled by JT 179", "A precomputed u32 scanline table at A5 `-$17FA`"),
    (-6134, "fade_dither_pattern", "16xu16", "DATAINIT dither words for @4742; no writer", "16-word table at A5 `-$17F6`"),
    (-6094, "shade_bank_5", "256", "shade remap selector 5, $100 table via @4544", "| `-$17CE` (6094) | 5 |"),
    (-6090, "shade_bank_4", "256", "shade remap selector 4, $100 table via @4544", "| `-$17CA` (6090) | 4 |"),
    (-6086, "shade_bank_3", "256x16", "shade remap selector 3, window 15 entries from index 0", "| `-$17C6` (6086) | 3 |"),
    (-6082, "shade_bank_1", "256x16", "shade remap selector 1, window 15 entries from index 16", "| `-$17C2` (6082) | 1 |"),
    (-6078, "shade_bank_2", "256x16", "shade remap selector 2, window 15 entries from index 31", "| `-$17BE` (6078) | 2 |"),
    (-6074, "shade_bank_0", "256x16", "shade remap selector 0, @4044 identity-lerp; 2D/PICT remap, floor/ceiling pass 1", "| `-$17BA` (6074) | 0 |"),
    (-6070, "shape_cache", "128x8", ".256 cache {u32 handle, u16 flags}; slot N = resource N+128; allocated $400 at CODE 5 @108", "selector into the resource cache at `-$17B6(A5)`"),
    (-6048, "dither_seed", "u16", "scene-wide dither LFSR seed, DATAINIT 1; written @6382, @11586", "A5 `-$17A0` (6048) is the scene-wide seed"),
    (-6046, "neighbour_slot_table", "4 entries", "{3, 2, 0, 1} indexed by void-neighbour direction (@12740 path)", "A5 `-$179E` (6046) = `{3, 2, 0, 1}`"),
    (-5760, "message_ring", "20x80", "Messages window ring, appended by JT 112", "into a 20 × 80 ring at A5 `-$1680`"),
    (-5756, "message_ring_index", "", "message ring index", "with the index at `-$167C`"),
    (-5754, "message_button_titles", "", "destination of STR# 2010 REST / SEARCH / MAP (count 3) loaded at CODE 3 @9946", "(dest `-$167A`)"),
    (-5530, "screen_port", "", "screen port used for window layout (+$22)", "Positions are computed from the screen port (`-$159A`"),
    (-5526, "player_window", "", "Player window (refCon $83), created by CODE 3 @6304", "| player | CODE 3 @6304 |"),
    (-5522, "inventory_window", "", "Inventory window (refCon $82), created by CODE 3 @1338", "| inventory | CODE 3 @1338 |"),
    (-5518, "messages_window", "", "Messages window (refCon $81), created by CODE 3 @9618", "| messages | CODE 3 @9618 |"),
    (-5510, "view_window", "", "view window (refCon $80), created by CODE 3 @13312", "| view | CODE 3 @13312 |"),
    (-5442, "view_record", "", "view record: +$0C -614 floor, +$10 +409 ceiling, projection fields", "view record at A5 `-$1542` (5442)"),
    (-5432, "view_dimension", "", "view dimension used as the JT 179 scanline fill length", "length = view dimension at A5 `-$1538`"),
    (-5334, "item_catalog", "71x16", "item catalog, DATAINIT image +2258; indexed by item id (STR# 2000 / 1001)", "71 entries of 16 bytes (1,136 bytes) at A5 `-$14D6`"),
    (-4198, "cedar_admit_list", "14xu16", "Cedar Box admit list (ids 2, 45, 46, 51-61), directly after the catalog", "`-$1066` (immediately after the catalog)"),
    (-4170, "creature_catalog", "17x92", "creature catalog indexed by type (STR# 2001); read by JT 240", "Creature catalog: A5 `-$104A` (4170), 17 × `$5C` (92)"),
(-6242, "arena_waves", "12x4", "level 24 waves {u16 creature type, u16 count}, indexed by player +$1A8", "Waves are 12 × `{u16 type, u16 count}` at A5 `-$1862`"),
(-2548, "path_vert", "8xu16", "vertical part of each diagonal direction code (11 = none)", "vertical part A5 `-$9F4`"),
    (-2532, "path_horz", "8xu16", "horizontal part of each diagonal direction code (11 = none)", "horizontal part `-$9E4`"),
    (-2516, "path_dy", "8xu16", "dy per path direction code", "and `-$9D4` (dy"),
    (-2500, "path_dx", "8xu16", "dx per path direction code", "A5 `-$9C4` (dx"),
    (-2484, "path_table", "ptr->12x32", "path records: +0 next step, +2 length ($FFFF free), +4 steps", "Takes a free record from the 12 × 32 bytes at"),
(-6782, "labyrinth_corner_table", "18x10", "Labyrinth pass-2 corner patterns (3x3 void pattern -> edge words)", "18-entry table at A5 `-$1A7E`"),
    (-6172, "labyrinth_rng_state", "u16", "Labyrinth carver LFSR state, seeded by one JT 150 call", "state at A5 `-$181C`"),
    (-6170, "labyrinth_stack", "ptr->8192", "Labyrinth carve direction stack (NewPtr $2000)", "`NewPtr $2000` at A5 `-$181A`"),
    (-6166, "labyrinth_stack_depth", "u16", "Labyrinth carve stack depth", "depth `-$1816`"),
(-6836, "sound_channels", "3x16", "channel records: +0 busy, +2 handle, +6 loudness, +8 saved rate, +$C SndChannel", "Records at A5 `-$1AB4`"),
    (-6832, "sound_pitch_mode", "u16", "0 / 1 / 2: half / normal / double rate on channels 1+ (JT 93)", "halved when A5 `-$1AB0` is 0"),
    (-6830, "sound_channel_count", "u16", "open channels (0 = sound off)", "A5 `-$1AAE`, the channel count"),
    (-6828, "sound_setting", "u16", "preferences: 0 off, 1 one channel, 2 three channels", "A5 `-$1AAC` 0 / 1"),
    (-6826, "sound_stereo", "byte", "stereo output in use", "and stereo (A5 `-$1AAA`)"),
    (-6822, "sound_groups", "64x32", "loaded sound groups: +2 last use, +6 id, +8 count, +10 handles", "Up to 64 groups are kept (A5 `-$1AA6`"),
    (-6818, "sound_bytes_loaded", "long", "bytes of loaded sound; evict past $3E800", "total at A5 `-$1AA2`"),
    (-1906, "swarm_table", "2x16", "swarm bite: +0 sound, +4 damage, per kind (level 9 / elsewhere); not in inventory (absolute address)", "(A5 `-$772` table"),
(-5978, "span_list", "ptr", "render span list: 60-byte entries, header +0 type, +$C mean depth, span at +$10", "builds a list of spans (A5 `-$175A`"),
    (-5974, "span_count", "u16", "render span count", "count `-$1756`"),
    (-2604, "proficiency_thresholds", "7x8", "two rank thresholds per STR# 2006 index 0-6", "thresholds at A5 `-$A2C` + 8"),
    (-2282, "gemstone_drain_countdown", "u16", "counts down from 10 while player +$139; JT 237 deals 1 at 0", "A5 `-$8EA` counts down from 10"),
    (-2280, "swarm_countdown", "u16", "30-tick period of the +$142 swarm bite roll", "every 30 ticks (A5 `-$8E8`)"),
    (-2272, "door_table", "16-byte rows", "door rows by door_list.texture: +2 face s1, +4 cap s1, +$A rate (dup +$C); +0 unknown", "Rates from a stride-16 table at A5 `-$8E0`"),
    (-2160, "crystal_wear_table", "", "crystal wear model table", "confirmed in the A5 `-$870`", "PID_HANDOFF.md"),
    (-2064, "weapon_table", "5x30", "weapon table, 15 u16 per record (knife, Walther, MP-41, AK-47, M-79); DATAINIT image +5528", "Five records of 30 bytes at A5 `-$810`"),
    (-746, "visited_cells", "32x32 bits", "per-cell walk visited bitset (@12052); not in inventory", "visited bitset at A5 `-$2EA`"),
]

rows = []
for e in F:
    c, off, jt, name, note, anchor = e[:6]
    doc = e[6] if len(e) > 6 else "FORMAT.md"
    if jt is not None:
        if jt not in JT:
            errors.append(f"JT {jt} not in inventory")
            continue
        jc, joff = JT[jt]
        if jc != c or (off is not None and off != joff):
            errors.append(f"JT {jt} is CODE {jc} @{joff}, entry says CODE {c} @{off}")
        c, off = jc, joff
    if (c, off) not in STARTS:
        errors.append(f"CODE {c} @{off} ({name}) is not an inventory start")
    rows.append(("func", str(c), str(off), name, note, "", ref(anchor, doc), (0, c, off)))
for e in G:
    d, name, size, note, anchor = e[:5]
    doc = e[5] if len(e) > 5 else "FORMAT.md"
    if d not in A5 and "not in inventory" not in note:
        errors.append(f"global {d} not in a5globals and not flagged")
    rows.append(("global", "", str(d), name, note, size, ref(anchor, doc), (1, d, 0)))

rows.sort(key=lambda r: r[-1])
for r in rows:
    for fld in r[:-1]:
        if "\t" in fld or "\n" in fld:
            errors.append(f"tab/newline in field: {fld!r}")

if errors:
    print("\n".join(errors))
    sys.exit(1)

out = ROOT / "formats" / "symbols.tsv"
with out.open("w", encoding="utf-8", newline="\n") as fh:
    fh.write("kind\tcode\toffset\tname\tsize\tnote\tdoc_ref\n")
    for kind, code, off, name, note, size, dref, _ in rows:
        fh.write("\t".join([kind, code, off, name, size, note, dref]) + "\n")
print(f"wrote {out}: {sum(r[0]=='func' for r in rows)} func rows "
      f"({sum(r[0]=='func' and r[3] != '' for r in rows)} named), "
      f"{sum(r[0]=='global' for r in rows)} globals")
