#ifndef IK_BATTLE_DATA_H
#define IK_BATTLE_DATA_H

#include "bn_sprite_item.h"
#include "bn_string_view.h"

namespace ik
{

enum class enemy_special : uint8_t
{
    none,
    fire,       // Magic attack that ignores half of the defense.
    spores,     // Weak attack that also drains MP.
    smash,      // Charged heavy attack (every third turn).
    multi,      // Hits twice for a bit less damage.
};

struct enemy_def
{
    bn::string_view name;
    const bn::sprite_item* battle_sprite;
    const bn::sprite_item* world_sprite;
    int hp;
    int atk;
    int def;
    int spd;
    int exp;
    int gold;
    enemy_special special;
    bn::string_view special_name;
    bool boss;
};

enum enemy_id
{
    blue_slime,
    ember_slime,
    myconid,
    goblin,
    skeleton,
    wisp,
    golem,
    enemy_ids_count
};

[[nodiscard]] const enemy_def& enemy(int id);

// A formation is a list of up to 3 enemies (-1 = empty slot).
struct formation
{
    int8_t enemies[3];
};

// Returns a random formation for the given world symbol type.
[[nodiscard]] formation formation_for_symbol(int symbol, int random_value);

// Sprite used to show a world symbol type on the map.
[[nodiscard]] const bn::sprite_item& symbol_sprite(int symbol);

struct skill_def
{
    bn::string_view name;
    int mp;
    int level;
    bool all_targets;
    bool heal;
    bool magic;     // Uses MAG instead of ATK.
    int power;      // Percentage.
};

constexpr int skills_count = 4;

[[nodiscard]] const skill_def& skill(int index);

}

#endif
