#include "ik_battle_data.h"

#include "bn_assert.h"

#include "bn_sprite_items_btl_goblin.h"
#include "bn_sprite_items_btl_golem.h"
#include "bn_sprite_items_btl_myconid.h"
#include "bn_sprite_items_btl_skeleton.h"
#include "bn_sprite_items_btl_slime_blue.h"
#include "bn_sprite_items_btl_slime_red.h"
#include "bn_sprite_items_btl_wisp.h"
#include "bn_sprite_items_sym_goblin.h"
#include "bn_sprite_items_sym_golem.h"
#include "bn_sprite_items_sym_myconid.h"
#include "bn_sprite_items_sym_skeleton.h"
#include "bn_sprite_items_sym_slime_blue.h"
#include "bn_sprite_items_sym_slime_red.h"
#include "bn_sprite_items_sym_wisp.h"

namespace ik
{

namespace
{
    // Power is raw damage before Block reductions. Kaito starts with 30 HP and a 6 damage Punch.
    // Most fights are one on one, so enemies are tough: a Blue Slime takes about 4 punches.
    constexpr enemy_def enemies[] = {
        { "Blue Slime", &bn::sprite_items::btl_slime_blue, &bn::sprite_items::sym_slime_blue, 24, 4,
          { { "Tackle", 8, 5, 0, 3 }, { "Wobble", 4, 0, 0, 2 }, {} }, 2, 35, false },
        { "Ember Slime", &bn::sprite_items::btl_slime_red, &bn::sprite_items::sym_slime_red, 30, 6,
          { { "Tackle", 8, 5, 0, 2 }, { "Ember Spit", 6, 6, 0, 2 }, {} }, 2, 30, false },
        { "Myconid", &bn::sprite_items::btl_myconid, &bn::sprite_items::sym_myconid, 40, 9,
          { { "Headbutt", 10, 9, 0, 2 }, { "Spore Puff", 5, 4, 0, 2 }, {} }, 2, 25, false },
        { "Goblin", &bn::sprite_items::btl_goblin, &bn::sprite_items::sym_goblin, 44, 14,
          { { "Stab", 5, 5, 0, 3 }, { "Lunge", 10, 10, 0, 2 }, { "Guard", 5, 0, 40, 1 } }, 3, 15, false },
        { "Skeleton", &bn::sprite_items::btl_skeleton, &bn::sprite_items::sym_skeleton, 56, 18,
          { { "Bone Club", 9, 11, 0, 3 }, { "Guard", 5, 0, 40, 1 }, {} }, 2, 15, false },
        { "Will-o-Skull", &bn::sprite_items::btl_wisp, &bn::sprite_items::sym_wisp, 36, 16,
          { { "Ghost Flame", 7, 8, 0, 3 }, { "Flicker", 3, 0, 0, 1 }, {} }, 2, 20, false },
        { "Stone Golem", &bn::sprite_items::btl_golem, &bn::sprite_items::sym_golem, 220, 200,
          { { "Slam", 10, 15, 0, 3 }, { "Harden", 5, 0, 50, 2 }, { "Earthshaker", 10, 22, 0, 1 } }, 3, 15,
          true },
    };

    static_assert(sizeof(enemies) / sizeof(enemies[0]) == enemy_ids_count);
}

const enemy_def& enemy(int id)
{
    BN_ASSERT(id >= 0 && id < enemy_ids_count, "Invalid enemy id: ", id);

    return enemies[id];
}

// Mostly single enemies (7 in 10 fights), with the occasional pair.
formation formation_for_symbol(int symbol, int r)
{
    int roll = r % 10;

    switch(symbol)
    {

    case 0:
        if(roll < 8)
        {
            return { { blue_slime, -1, -1 } };
        }

        return roll == 8 ? formation{ { blue_slime, blue_slime, -1 } } : formation{ { blue_slime, ember_slime, -1 } };

    case 1:
        if(roll < 7)
        {
            return { { ember_slime, -1, -1 } };
        }

        return { { ember_slime, blue_slime, -1 } };

    case 2:
        if(roll < 7)
        {
            return { { myconid, -1, -1 } };
        }

        return { { myconid, blue_slime, -1 } };

    case 3:
        if(roll < 7)
        {
            return { { goblin, -1, -1 } };
        }

        return roll < 9 ? formation{ { goblin, goblin, -1 } } : formation{ { myconid, goblin, -1 } };

    case 4:
        if(roll < 5)
        {
            return { { skeleton, -1, -1 } };
        }

        if(roll < 8)
        {
            return { { wisp, -1, -1 } };
        }

        return { { wisp, skeleton, -1 } };

    default:
        return { { golem, -1, -1 } };
    }
}

const bn::sprite_item& symbol_sprite(int symbol)
{
    switch(symbol)
    {

    case 0:
        return bn::sprite_items::sym_slime_blue;

    case 1:
        return bn::sprite_items::sym_slime_red;

    case 2:
        return bn::sprite_items::sym_myconid;

    case 3:
        return bn::sprite_items::sym_goblin;

    case 4:
        return bn::sprite_items::sym_skeleton;

    default:
        return bn::sprite_items::sym_golem;
    }
}

}
