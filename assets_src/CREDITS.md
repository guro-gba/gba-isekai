# Source art credits

Most of the game's art is original and drawn by code in `tools/pixelart.py`: the world map tiles, houses and props,
the overworld characters and monsters, Kaito's battle sprite, the save crystal and the title and battle backgrounds.

The remaining art comes from free asset packs. `tools/gen_assets.py` restyles it (shared line art color, anime
cel-shade grading, recolors, re-outlined 2x battle sprites...) into the files in `graphics/`.

| Folder | Pack | Author | License | Used for |
| --- | --- | --- | --- | --- |
| `redshrike_critters/` | [16x16, 16x24, 32x32 rpg enemies--updated](https://opengameart.org/content/16x16-16x24-32x32-rpg-enemies-updated) | Stephen "Redshrike" Challener, commissioned by OpenGameArt.org | CC-BY 3.0 / OGA-BY 3.0 | Battle monster sprites |
| `pebonius_portraits/` | [64px portraits](https://opengameart.org/content/64px-portraits) | pebonius | CC-BY 4.0 | Kaito and Lumina portraits |

The text fonts and the title logo glyphs come from [Butano](https://github.com/GValiente/butano)'s `common` fonts
(zlib license).

Changes made to the CC-BY works: palette remapping and recoloring, new outlines, 2x scaling, cropping into sprite
sheets and hair highlights.
