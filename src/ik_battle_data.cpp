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
    constexpr enemy_def enemies[] = {
        { "Blue Slime", &bn::sprite_items::btl_slime_blue, &bn::sprite_items::sym_slime_blue,
          10, 5, 1, 4, 4, 3, enemy_special::none, "", false },
        { "Ember Slime", &bn::sprite_items::btl_slime_red, &bn::sprite_items::sym_slime_red,
          16, 7, 2, 6, 7, 5, enemy_special::fire, "Ember Spit", false },
        { "Myconid", &bn::sprite_items::btl_myconid, &bn::sprite_items::sym_myconid,
          26, 10, 4, 3, 10, 8, enemy_special::spores, "Sleepy Spores", false },
        { "Goblin", &bn::sprite_items::btl_goblin, &bn::sprite_items::sym_goblin,
          32, 14, 5, 9, 14, 12, enemy_special::multi, "Double Stab", false },
        { "Skeleton", &bn::sprite_items::btl_skeleton, &bn::sprite_items::sym_skeleton,
          40, 16, 8, 6, 18, 15, enemy_special::smash, "Bone Crush", false },
        { "Will-o-Skull", &bn::sprite_items::btl_wisp, &bn::sprite_items::sym_wisp,
          30, 15, 4, 12, 20, 14, enemy_special::fire, "Ghost Flame", false },
        { "Stone Golem", &bn::sprite_items::btl_golem, &bn::sprite_items::sym_golem,
          180, 22, 11, 4, 150, 200, enemy_special::smash, "Earthshaker", true },
    };

    static_assert(sizeof(enemies) / sizeof(enemies[0]) == enemy_ids_count);

    constexpr skill_def skills[skills_count] = {
        { "Fire Bolt", 3, 1, false, false, true, 180 },
        { "Heal", 4, 1, false, true, true, 250 },
        { "Wind Slash", 5, 3, true, false, false, 90 },
        { "Starfall", 10, 5, true, false, true, 200 },
    };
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

const skill_def& skill(int index)
{
    BN_ASSERT(index >= 0 && index < skills_count, "Invalid skill: ", index);

    return skills[index];
}

}
