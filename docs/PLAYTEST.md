# Playtest checklist

Things the code says that only playing the original can confirm.
Each line gives where to look and what should happen. Tick it, or
note what you saw instead, and the docs will be updated. Section
names refer to `docs/FORMAT.md`.

Two typed codes make most of this quick to reach (type them in the
View with the Control key held, the code reads only control
characters; see **Typed codes**). **ANYWHERE** lets you save anywhere but
levels 13 and 24, so you can set up a test and reload it. **CARNAGE**
shows the statistics dialog at any time.

Some rules below have also been run in the emulator with the game's
own code, so seeing them in play only confirms the last step: rest
healing, crystal charge, silent ticks (`check_claims.py pulse`), the
Pale Violet shield (`damage_taken`), Wraiths waking unseen
(`draw_wake`), and the Red Velvet Bag's weight, first takes, the full
level 14 and the Nuclear Device's pickup (`items`). So have using,
opening and moving items (`inventory`), firing and crystals
(`hitscan`, `player_fire`), creatures (`creature_attack`,
`creature_tick`), new games, saves and level changes (`saved_games`),
doors, Rest and the swarm (`small_rules`) and the drawing of sprites
and walls (`drawing`, `shading`).

## Screen effects (**Palette effects**)

- [ ] A **Ghast** hit jolts the view for about 2/3 s, with no colour
      flash.
- [ ] Hits flash by creature:
  - [ ] **Nightmares** turn the screen negative.
  - [ ] **Phantasms** and **Shocking Spheres** give a blue two-tone
        flash.
  - [ ] The **Venomous Skitter** flashes green and poisons you.
  - [ ] Headless, Ghouls, Zombies, Ooze and Skitters flash red.
- [ ] With the **Pale Violet Potion**'s shield up, hits flash pale
      yellow briefly and cost no health.
- [ ] With the **Infra-Red Goggles** on, **Invisible Wraiths** can be
      seen and level 11's **Phantasms** cannot; with them off it is the
      other way round (**View record fields**, `+$18`). The Phantasms
      placed on levels 4–6 should show with the goggles on or off.
- [ ] The **Infra-Red Goggles** turn the whole view orange, with a
      shimmering grain (**Dither LFSR**). Without them the dither
      stays still.
- [ ] A **killing blow** eases the screen to black before the death
      alert (Restore / OK).
- [ ] Level changes fade to black and back, about a quarter second
      each way.
- [ ] The dark edge of the backdrop is tinted by level: grey on 0–5,
      red on 6 and 16–24, blue on 7–9, yellow on 10–12, cyan on 13,
      green on 14–15 (**The planted fade colours**).

## Map (**The automap**)

- [ ] Time stops while the map is open (creatures don't move; the
      clock doesn't advance).
- [ ] The map fills in only as you step into cells. Turning on the
      spot reveals nothing new.
- [ ] Reach in the dark is about 2 cells ahead; with the flashlight
      4; with the goggles 6.
- [ ] Secret doors draw as plain wall. Closed doors show as bars;
      open doors don't show at all.

## Creatures and combat

- [ ] Shooting a **Sentinel** (levels 16–18) flashes a flat panel
      across its cell for a moment, and guns don't hurt it (it takes
      only class 1 hits). Which weapon is class 1 is worth noting.
      Walking into a Sentinel's cell flashes the same panel and stops
      you; walking into it again straight away stops you without a new
      flash (**Player movement**, Blocked cells).
- [ ] Shots from far enough away **heal** a creature (**Damage**).
- [ ] Stepping onto a body says “You see a dead …”. A level’s three
      monster types are named.
- [ ] Creature types 8, 9 and 13 have no names: a body of one should
      read “You see a dead .” (type 8 is on L15, type 9 on L19).
- [ ] **Swarm** on L17 (trigger cells 18–21): creatures fly across
      the view from one side, biting. Resting is refused (“strange
      creatures flying around your head”).
- [ ] A **Fragmentation** cartridge (M-79) also hits a creature
      standing behind a wall, if it is near the middle of the view
      (**Accuracy**).
- [ ] **Autoload** takes a full magazine out of a second, loaded
      Walther if that gun is listed above your spare magazines
      (**Reload**).

## Saving, items, scoring

- [ ] Save works standing next to a save rune, not only on it
      (**Saving**).
- [ ] The **Red Velvet Bag** (L16, cell (11, 11)) and everything in it
      weigh nothing.
- [ ] Picking up a scoring item for the first time raises maximum
      health: 6.0 plus 2.0 for every 4 points (**Pickup, drop and
      Search**, Score).
- [ ] Statistics: at 50–59 % overall accuracy the Accuracy Bonus is
      +0. At 60 % it is +2 (**Statistics**).
- [ ] The Nuclear Device on level 24 refuses the Bomb Code file's
      2870334 (“…The rest of your team must have changed it…”) and
      arms with **6580334**, the code a dead teammate gives
      (**Bomb Code**).
- [ ] Leaving **level 24** and coming back puts it back as it was at
      the start: dropped items and killed creatures there are not kept
      (**Per-level world state**).
- [ ] **RESET** (typed) sets the 132-hour clock back to zero.
- [ ] **LEFT** / **RIGHT** (typed) set handedness (player `+$51`). What
      changes on screen is not traced: note it.

## Interface

- [ ] With **Movement: Mouse**, holding the button in the view steers
      by thirds (left / right turn, top or centre forward, bottom
      back). The bottom-right corner resizes instead
      (**Player movement**). The pointer changes to one of nine
      cursors as it crosses the thirds, and is the arrow outside the
      view.
- [ ] Holding **Shift** with a turn key glances up to 90° to that side;
      letting go swings the view back. **Command** with a turn key, or
      Z / X, steps sideways (**Player movement**).
- [ ] Dragging the view window's corner keeps it 4:3, in 16-pixel
      steps (**The view window**). The zoom box can make it non-4:3
      and stretched.
- [ ] **Low Resolution** draws in 2 × 2 pixel blocks.
- [ ] No copy-protection question at startup: this copy has it
      patched out (**Copy protection**). If one appears, the copy is
      a different one.
- [ ] **Expert Mode** stops the first-pickup and first-corpse
      explanations.
- [ ] Escape does not cancel a dialog; Command-period does
      (**Dialogs and alerts**, Keys in dialogs).
- [ ] One click on REST / SEARCH / MAP in a window that is not in
      front both brings it forward and does the action.
- [ ] The 3D view goes dim while the game is paused (another window in
      front, or the Saved Games or Save dialog open).
- [ ] The About box (Apple menu) shows the logo with the credits
      scrolling under it, and closes on a click or key.

## Left over from earlier sessions

- [x] The **door at position 500** that blocked the player twice.
      Settled 2026-12-12 by running the game's code: creatures, not
      the door. Seeing the creatures behind the door wakes them, and
      you cannot step within about 340 of an awake one. They come
      through the half-open door and usually hold you in the doorway
      (FORMAT **Creature revert**).
- [ ] **Resource 128's chrome** (the title art) drawn in the 3D view:
      the code says nearly black greys on Ground Floor, where its
      dialog shows blue (PID_HANDOFF.md, “Original chrome run”).
- [ ] Carlos's body (L23, (1, 28)): no conversation, and a different
      body glyph on the map.
- [ ] The **secret doors** are walls you can walk through: on level 3,
      walk into the wall at (15, 6) from (15, 5) or (15, 7)
      (**Doors**, secret doors). The corpse in that room says someone
      walked through the opposite wall.
- [x] **Wall art orientation.** The code draws walls column by column
      (FORMAT **How the drawers read s3**), so on levels 16–24 the red
      hieroglyph walls should show the glyphs in **vertical columns**,
      and the gold, silver and copper panels framed in stone on levels
      7–15 should stand upright, with the stone down both sides. The
      mossy brick walls should show their courses running **up and
      down** (bricks standing on end), not lying flat. `extract_256.py`
      draws walls this way since 3 December 2026; if the game shows
      flat courses, the wall reading is wrong.
      Confirmed 3 December 2026 from a screenshot of the game (the one
      on Wikipedia's page): the mosaic wall (194 tile 4) has its stone
      jambs down both sides, as the column reading gives. All walls go
      through the same drawer, so the bricks stand on end in the game
      too.

## From port gaps 34–63 (3 December 2026)

- [ ] **The Nuclear Device** (L17 (29,11)). Stepping on the cell
      posts “You see the Nuclear Device.” but should **not** take it.
      It is taken when you step off and back on, or by Search
      (FORMAT **Entering a cell (JT 250)**).
- [ ] **Invisible Wraiths wake unseen.** Without the Infra-Red
      Goggles, a Wraith within reach of your light (3 cells, 5 with
      the flashlight) should still wake and come for you, even behind
      a closed door (FORMAT **Wake by drawing**).
- [ ] **After any ending**, won or lost, the statistics dialog should
      show, then the Saved Games screen, with no save prompt and no
      death alert (FORMAT **Escape and the six endings**).
- [ ] **Creatures stand when blocked.** A creature that can't move
      toward you (a wall or another creature in the way) should show
      its standing frame, facing you, and attack twice as often as
      one that is walking (FORMAT **States 0 and 1**).

## From port gaps 64–69 (5 December 2026)

- [ ] **Typed codes need Control.** In the View, hold Control and type
      CARNAGE: the statistics dialog opens. Typed without Control,
      the R opens Rest instead (FORMAT **Typed codes**).
- [ ] **Crystal charge.** Ready a crystal: the Power bar fills steadily
      and the crystal's name turns from grey to its colour when full.
      The **Ruby Ring** makes it fill twice as fast, the **Amethyst
      Ring** half as fast; the Red Cloak and the Bubbling Red Potion
      make no difference. Resting empties it (FORMAT **The
      timed-effects pulse**).
- [ ] **Rest.** About once a second the watch jumps 7 minutes and
      Health rises by about a sixth of its maximum; the rest stops by
      itself at full health. With the Red Cloak each step heals half
      as much. A monster that hits you ends it. Return, Enter or S
      stops it like the Stop button (FORMAT **Rest**).
- [ ] **The rest bar.** The strip in the rest dialog is pale blue and
      dark grey diagonal stripes that drift sideways in small jerky
      steps. Which way they drift (the code says left, from
      QuickDraw's pattern rule) is worth noting.
- [ ] **The dialog banner.** Every dialog and alert during play (Rest,
      Speak, Search, Examine, the map, the statistics, alerts) has a
      black band across the top with the PATHWAYS INTO DARKNESS
      wordmark on it. The **Saved Games** screen has none (FORMAT
      **The banner**).
- [ ] **The Speak picture.** Talking to a body with the Yellow Crystal
      shows that body's picture, as large as fits, in a black box at
      the dialog's left (FORMAT **Running a conversation**).
- [ ] **Level changes.** Taking stairs posts “Ascending to …” or
      “Descending to …”; a secret exit posts “Teleporting to …” and
      plays a sound on arrival. The teleporters inside levels 20–23
      play the sounds but post nothing. On arrival you face down the
      open corridor (FORMAT **Changing level**).
- [ ] **The message beep.** A Search that finds nothing beeps with
      its message; no other message beeps. In the View, H, J and K
      beep in the left speaker, both, and the right speaker (FORMAT
      **Typed codes**).
- [ ] **New game lines.** A new game's Messages window shows the
      title, two copyright lines, two credit lines and a blank line
      (FORMAT **Starting a game**).

## From the port's blocking questions (5 December 2026)

- [ ] **Sentinel hits** (L16–L18). Shoot a Sentinel with the Walther:
      the shot stops at it (a creature behind it is not hit), it makes
      its pain sound, flinches and lights its shield panel, and the
      statistics count a hit. Walking into it and holding the key
      repeats the sound (FORMAT **Immunity**, **Blocked cells**).
- [ ] **The reload sound.** Empty the Walther with a spare magazine in
      the pack: the reload sound comes when the last shot's timer runs
      out. With no spare there is none, and dragging a magazine into an
      empty gun is silent (FORMAT **Reload**).
- [ ] **Silent ticks.** Poison (the Thick Brown Potion) or the Alien
      Gemstone out of its box takes HP a point at a time with no sound
      and no flash (FORMAT **The timed-effects pulse**).
- [ ] **First takes.** Taking a magazine or a potion for the first time
      plays no chime and leaves the points as they were; the first take
      of an item worth points chimes (FORMAT **Points raise max
      health**).
- [ ] **Search's Take** posts “… taken.” in Messages, with the bare name
      (no round count) and no pickup sound (FORMAT **Search**).
- [ ] **A gun refuses its own magazine.** Drag the magazine inside the
      Walther onto the pistol's own name: “Sorry, … won't fit …”.
      Dropping an item on a closed container's row, right of its name,
      puts it above that container, not inside (FORMAT **Moving (JT
      212)**).
- [ ] **Bare names.** Switching the Flashlight on posts “Flashlight
      turned on.” with no “(on)”; the Player window shows the readied
      weapon's name with no “(in hand)”; the Search list has no round
      counts (FORMAT **Inventory line (JT 209)**).
- [ ] **The winning sequence.** The ending picture shows in its own
      colours on black, and the picture and the black around it fade to
      white together (FORMAT **Fades**).
- [ ] **The Save dialog** opens on the game's own slot with Save dimmed;
      one click in another named slot makes Save active with no typing
      (FORMAT **Saving**).
- [ ] **Closing.** Quit with an unsaved game asks to close “…” without
      saving, with No outlined; Return keeps playing and cancels the
      quit. Save, wait a few seconds, Revert, then Close at once: it
      still asks (FORMAT **Closing a live game**).
- [ ] **New Game, then Revert** goes back to the start and posts
      “Reverting to “Untitled Game”.” (FORMAT **Death and Revert**).
- [ ] **Labyrinth exits.** Of the four corner exits on level 13, only
      the one at (30, 1) shows the up picture (FORMAT **The Labyrinth
      generator**, step 5).

## From the port's FORMAT fixes (6 December 2026)

- [ ] **No room on level 14.** In a new game, arrive on level 14 and,
      before anything there is taken (auto-pickup on the arrival cell
      counts), drop any item: “Sorry, there's no room left on this
      level to drop …”. After one pickup there the drop works (FORMAT
      **Unreached t2 records**).
- [ ] **The Pale Violet shield and the Ghast.** With the Pale Violet
      Potion's shield up, a Ghast's hit shakes the view but costs no
      HP; other hits flash pale yellow and cost no HP (FORMAT **Who
      flashes what**).
- [ ] **The Red Velvet Bag's weight.** With no row selected, Total
      Weight does not change as items go into the bag. Select the bag:
      its Weight is 0.07 kg plus its contents (FORMAT **Weight display
      (JT 217)**).
- [ ] **An empty gun's name.** Early in a new game, with no spare
      ammunition, fire the readied Walther until it clicks empty: its
      name in the Player window turns grey. Dragging the magazine out
      does the same (FORMAT **Player window — field to source**).
- [ ] **The arming dialog.** On level 24, Arm is dimmed until both
      fields hold text; Return does nothing while it is dimmed (FORMAT
      **The Nuclear Device**).
- [ ] **The About box** has the system's modal-dialog border (a thick
      black frame with a thin line outside it), no title bar and no
      close box, centred on the screen (FORMAT **The About box**).

## From the port's minor questions (7 December 2026)

- [ ] **The Colt .45 will not ready.** In a new game, select the Colt
      .45 in the Inventory and Use it: an alert says “You can't ready
      the Colt .45 because you don't have any ammunition for it.” and
      the game goes on; it does not crash (FORMAT **The Colt .45
      bug**).
- [ ] **Statistics line spacing.** Type CARNAGE to open the statistics
      screen and measure the line pitch in a box with several lines
      (12 pixels expected), and see whether a Body Count listing all
      14 creature types (16 lines) loses its last line (FORMAT
      **Statistics (DLOG 2004)**).
- [ ] **Holding a scroll arrow.** Hold a panel's scroll arrow on a
      long Messages list: note whether it scrolls at a steady, visibly
      throttled rate or as fast as the window can redraw (FORMAT
      **Behaviour common to the panels**).
- [ ] **Where System 7 puts an alert.** On System 7, make a drop fail
      (drop onto a level-change cell) and measure the top of the
      alert. The game's own placement, used only before System 7,
      leaves half as much room above the alert (below the menu bar) as
      below it (FORMAT **Helper index**, `auto_position_rect`).
- [ ] **The Search list.** In Search with two or more items: the
      selected row is filled with the highlight colour and its text
      stays black; a click below the last row clears the selection
      (picture blank, Take dimmed); and after a Take, note whether a
      single click on another row takes it at once (FORMAT **Helper
      index**, `search_dialog`).
- [ ] **A scaled Examine picture.** Screenshot an Examine picture
      whose scale is not a whole number and compare it, column by
      column, with its `.256` image: note which columns and rows
      repeat or drop (FORMAT **Helper index**, `draw_dialog_picture`).
- [ ] **The alert icon's colour.** Make a drop fail (drop onto a
      level-change cell): note whether the alert's icon is in colour
      (white, tan, red and black) or black and white (FORMAT **Dialogs
      and alerts**).
- [ ] **Typing in the arming dialog.** In the Nuclear Device dialog,
      type Command-V, Escape and Home into the code field and note
      whether characters appear; select some text and note the
      highlight colour (FORMAT **Keys in dialogs**).
- [ ] **After a win.** Win a game (ending 3 or 5). The statistics come
      when the explosion sound ends, about four seconds after it
      starts, on an all-white screen with no menu bar; the bar comes
      back after OK (FORMAT **The winning sequence's palette (JT
      143)**).
- [ ] **Desktop colours on two levels.** Note the colour of the
      desktop pattern and the menu bar around the game windows on
      level 13 and on level 9 (FORMAT **The level palette**).
- [ ] **The zoom box.** Click the View's zoom box: on a 640 × 480
      screen it becomes 576 × 432, still 4:3, and in Low Resolution
      its bottom row is drawn like the rest. Grow it one step with the
      corner and click the zoom box again: it zooms out to the same
      standard state, and a second click returns to the
      one-step-larger size (FORMAT **The view window**).
- [ ] **The deadline death sound.** On level 24, arm the Nuclear
      Device with delay 0. The next moment kills; the explosion sound
      should stutter through the fade and stop when the death alert
      opens (FORMAT **Level 24 and the endgame**).
- [ ] **The Speak field.** In a corpse conversation, after Speak the
      text field is empty and Speak is dimmed until a key is typed;
      Return does nothing while it is dimmed (FORMAT **Matching what
      the player types**).
