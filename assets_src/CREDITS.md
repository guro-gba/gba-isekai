# Source art credits

The tile and sprite sheet art (map tiles, buildings, props, overworld characters and monsters, Kaito's battle sprite,
the save crystal and the title and battle backgrounds) is original and drawn by code in `tools/pixelart.py` and
`tools/art_world.py`. Illustrations come from free art, composed by `tools/art_cutscenes.py`.

The remaining art comes from free asset packs. `tools/gen_assets.py` restyles it (shared line art color, anime
cel-shade grading, recolors, re-outlined 2x battle sprites...) into the files in `graphics/`.

| Folder | Pack | Author | License | Used for |
| --- | --- | --- | --- | --- |
| `redshrike_critters/` | [16x16, 16x24, 32x32 rpg enemies--updated](https://opengameart.org/content/16x16-16x24-32x32-rpg-enemies-updated) | Stephen "Redshrike" Challener, commissioned by OpenGameArt.org | CC-BY 3.0 / OGA-BY 3.0 | Battle monster sprites |
| `lemmasoft_cc0/schoolgate.jpg`, `carview.jpg` | [Lemmasoft Assets - Backgrounds](https://opengameart.org/content/lemmasoft-assets-backgrounds) (CC0 pack, compiled by ShatteredReality from the Lemma Soft Forums' creative commons section) | Unknown (released as CC0) | CC0 | Opening cutscene backgrounds (school gate at sunset, city street at dusk) |
| `lemmasoft_cc0/uni2_starburst.png` | Same pack, effect layers | Unknown (released as CC0) | CC0 | Impact frame (manga starburst) |
| `lemmasoft_cc0/sapiboong_*.png` | [Lemmasoft Assets - Portraits](https://opengameart.org/content/lemmasoft-assets-portraits) (CC0 pack): "Sapiboong's free Victorian Girl and guy sprites" | Sapiboong | CC0 | Kaito before the accident (guy1) and the goddess Lumina (girl2, recolored) |
| `openclipart/truck_front_view_minimal.png` | [truck front view minimal vehicle](https://openclipart.org/detail/290795) | monsterbraingames | Public domain (OpenClipart) | Truck-kun, repainted white |
| `pebonius_portraits/` | [64px portraits](https://opengameart.org/content/64px-portraits) | pebonius | CC-BY 4.0 | Kaito and Lumina portraits (recolored) |

The text fonts and the title logo glyphs come from [Butano](https://github.com/GValiente/butano)'s `common` fonts
(zlib license).

Changes made to the CC-BY works: palette remapping and recoloring, new outlines, 2x scaling, cropping into sprite
sheets and hair highlights.
