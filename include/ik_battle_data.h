#ifndef IK_BATTLE_DATA_H
#define IK_BATTLE_DATA_H

#include "bn_sprite_item.h"
#include "bn_string_view.h"

namespace ik
{

// An action on an enemy's hidden Action Bar.
struct enemy_action
{
    bn::string_view name;
    int8_t speed;           // Segments (1..10).
    int8_t power;           // Damage (0 for non attacks).
    int8_t reduction;       // Damage reduction percentage (defensive actions).
    int8_t weight;          // How often the AI picks it.
};

constexpr int max_enemy_actions = 3;

struct enemy_def
{
    bn::string_view name;
    const bn::sprite_item* battle_sprite;
    const bn::sprite_item* world_sprite;
    int hp;
    int gold;
    enemy_action actions[max_enemy_actions];
    int8_t actions_count;
    int8_t idle_chance;     // Percentage chance of leaving a short gap between actions.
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

}

#endif
