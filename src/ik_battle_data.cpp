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
    constexpr enemy_def enemies[] = {
        { "Blue Slime", &bn::sprite_items::btl_slime_blue, &bn::sprite_items::sym_slime_blue, 10, 3,
          { { "Tackle", 8, 3, 0, 3 }, { "Wobble", 4, 0, 0, 2 }, {} }, 2, 40, false },
        { "Ember Slime", &bn::sprite_items::btl_slime_red, &bn::sprite_items::sym_slime_red, 14, 5,
          { { "Tackle", 8, 3, 0, 2 }, { "Ember Spit", 6, 4, 0, 2 }, {} }, 2, 35, false },
        { "Myconid", &bn::sprite_items::btl_myconid, &bn::sprite_items::sym_myconid, 20, 8,
          { { "Headbutt", 10, 6, 0, 2 }, { "Spore Puff", 5, 3, 0, 2 }, {} }, 2, 30, false },
        { "Goblin", &bn::sprite_items::btl_goblin, &bn::sprite_items::sym_goblin, 22, 12,
          { { "Stab", 5, 3, 0, 3 }, { "Lunge", 10, 7, 0, 2 }, { "Guard", 5, 0, 40, 1 } }, 3, 20, false },
        { "Skeleton", &bn::sprite_items::btl_skeleton, &bn::sprite_items::sym_skeleton, 28, 15,
          { { "Bone Club", 9, 7, 0, 3 }, { "Guard", 5, 0, 40, 1 }, {} }, 2, 20, false },
        { "Will-o-Skull", &bn::sprite_items::btl_wisp, &bn::sprite_items::sym_wisp, 18, 14,
          { { "Ghost Flame", 7, 5, 0, 3 }, { "Flicker", 3, 0, 0, 1 }, {} }, 2, 25, false },
        { "Stone Golem", &bn::sprite_items::btl_golem, &bn::sprite_items::sym_golem, 120, 200,
          { { "Slam", 10, 10, 0, 3 }, { "Harden", 5, 0, 50, 2 }, { "Earthshaker", 10, 15, 0, 1 } }, 3, 15,
          true },
    };

    static_assert(sizeof(enemies) / sizeof(enemies[0]) == enemy_ids_count);
}

const enemy_def& enemy(int id)
{
    BN_ASSERT(id >= 0 && id < enemy_ids_count, "Invalid enemy id: ", id);

    return enemies[id];
}

formation formation_for_symbol(int symbol, int r)
{
    switch(symbol)
    {

    case 0:
        switch(r % 6)
        {
        case 0:
        case 1:
            return { { blue_slime, -1, -1 } };
        case 2:
        case 3:
            return { { blue_slime, blue_slime, -1 } };
        case 4:
            return { { blue_slime, blue_slime, blue_slime } };
        default:
            return { { blue_slime, ember_slime, -1 } };
        }

    case 1:
        switch(r % 3)
        {
        case 0:
            return { { ember_slime, -1, -1 } };
        case 1:
            return { { ember_slime, blue_slime, -1 } };
        default:
            return { { blue_slime, ember_slime, blue_slime } };
        }

    case 2:
        switch(r % 3)
        {
        case 0:
            return { { myconid, -1, -1 } };
        case 1:
            return { { myconid, ember_slime, -1 } };
        default:
            return { { blue_slime, myconid, blue_slime } };
        }

    case 3:
        switch(r % 3)
        {
        case 0:
            return { { goblin, -1, -1 } };
        case 1:
            return { { goblin, goblin, -1 } };
        default:
            return { { myconid, goblin, -1 } };
        }

    case 4:
        switch(r % 3)
        {
        case 0:
            return { { skeleton, -1, -1 } };
        case 1:
            return { { wisp, skeleton, -1 } };
        default:
            return { { wisp, skeleton, wisp } };
        }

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
