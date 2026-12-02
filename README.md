# Isekai Chronicle

A small turn based RPG for the Game Boy Advance, made with [Butano](https://github.com/GValiente/butano).

Kaito, an ordinary high school student, is hit by the infamous Truck-kun and wakes up in front of Lumina, goddess
of the world of Elnora. She reincarnates him in her world, where a stone golem has awakened in the northeast
ruins.

![Screenshots](screenshots/showcase.png)

## What's in it

- **Title screen** with New Game / Continue. Continue is only enabled when a valid save exists.
- **Save / load system.** The game is saved to cartridge SRAM with a magic string, a version number and a checksum,
  so corrupted or empty saves are detected. You can save at the goddess crystal in the village (which also heals
  you) or from the pause menu. Loading restores your position, stats, items, gold, play time and story flags.
- **Visual novel style intro** with character portraits, typewriter text and name tags.
- **Overworld** with 4 direction, 3 frame walking animation, collision, a camera that follows the hero, area name
  banners (Haruna Village, Sunny Meadow, Whisperwood) and running (hold B). Tree canopies are on their own layer, so
  characters walk behind them.
- **Villagers**: the elder, a curious girl, a priestess who heals you, a merchant who sells potions and ethers, and
  a catgirl with tips.
- **Symbol encounters**: monsters wander around the map and chase you when you get close. Touching one starts a
  battle. Defeated monsters stay gone until you load the game again. Fleeing gives you a moment of invulnerability.
- **Turn based combat** against 1 to 3 enemies, in a Golden Sun style view: the camera looks over Kaito's shoulder
  at the enemies standing across an arena.
  - Kaito dashes in to slash his target and runs back, raises his hand to cast, flinches when hit and celebrates
    when he wins. Enemies leap at him, and the camera swings toward whoever is acting.
  - Attack, Skill, Item and Run commands, target selection, turn order based on speed.
  - Skills: Fire Bolt and Heal from the start, Wind Slash (hits all) at level 3 and Starfall at level 5.
  - Critical hits, dodges, floating damage numbers, hit effects, screen shake and enemies that squash when defeated.
  - 7 enemies with their own specials: Blue Slime, Ember Slime (fire), Myconid (MP draining spores),
    Goblin (double stab), Skeleton (charged bone crush), Will-o-Skull (ghost flame) and the Stone Golem boss.
  - EXP, gold, level ups (up to level 20) and learning new skills.
  - Game over screen, where you can load your last save or go back to the title.
- **Pause menu** (Start): status screen, items, save and return to title.

## Controls

| Button | Action |
| --- | --- |
| D-Pad | Move / choose |
| A | Talk, examine, confirm |
| B | Run (hold) / cancel |
| Start | Pause menu |

## Art

The overworld (tiles, houses, props, characters and map monsters), Kaito's battle sprite and every background are
original pixel art drawn by code in `tools/pixelart.py`:

- Characters are hand pixeled ASCII templates (front, back and side views with stepping legs) recolored per
  character, with accessories like the hero's red scarf, the elder's beard and the catgirl's ears.
- Map tiles are drawn for the whole map at once, so roads and the pond get rounded, outlined edges automatically.
- Kaito's battle poses, the trees, the golem and the props use a small "paper doll" renderer: flat shapes that get
  cel shading and line art.

The character portraits and the battle monsters come from free CC-BY packs on OpenGameArt (see
[assets_src/CREDITS.md](assets_src/CREDITS.md)). They get recolored to match: shared indigo line art, cel-shade
grading, and the monsters are scaled 2x with a new thin outline.

The generated files in `graphics/` and `include/ik_map_data.h` are committed, so you don't need Pillow to build.
To regenerate them after changing the art or the map (the map layout is the `WORLD` text block in
`tools/gen_assets.py`):

```sh
pip install pillow
make assets
```

## Building

You need Butano's usual requirements (devkitARM or Wonderful Toolchain, and Python 3).

```sh
git clone --recursive https://github.com/guro-gba/gba-isekai
cd gba-isekai
make -j8
```

This produces `isekai-chronicle.gba`, which you can play on mGBA or on real hardware.

- Butano is included as a git submodule in `butano/`.
- Audio is disabled for now (`AUDIOBACKEND := null`).
- Every push builds the ROM on GitHub Actions. The `.gba` file is attached to each run as an artifact.

## Code layout

| File | What it does |
| --- | --- |
| `src/main.cpp` | Scene loop |
| `src/ik_scene_title.cpp` | Title screen and New Game / Continue |
| `src/ik_scene_intro.cpp` | Goddess intro |
| `src/ik_scene_world.cpp` | Overworld: movement, NPCs, monsters, crystal, pause menu, shop |
| `src/ik_scene_battle.cpp` | Turn based combat |
| `src/ik_scene_game_over.cpp` | Game over |
| `src/ik_save.cpp` | SRAM save / load with checksum |
| `src/ik_game_state.cpp` | New game, experience and level ups |
| `src/ik_battle_data.cpp` | Enemies, formations and skills |
| `src/ik_ui.cpp`, `include/ik_ui.h` | Translucent windows, gauges, text, menus and dialogs |
| `tools/gen_assets.py` | Asset pipeline and world map layout |
| `tools/pixelart.py` | Original pixel art drawn by code |
