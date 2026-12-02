#ifndef IK_GAME_STATE_H
#define IK_GAME_STATE_H

#include <cstdint>

namespace ik
{

enum class scene_type : uint8_t
{
    title,
    intro,
    world,
    battle,
    game_over,
};

enum class direction : uint8_t
{
    down,
    up,
    left,
    right,
};

constexpr int max_world_enemies = 16;
constexpr int max_level = 20;

struct hero_stats
{
    int16_t level;
    int16_t hp;
    int16_t max_hp;
    int16_t mp;
    int16_t max_mp;
    int16_t atk;
    int16_t def;
    int16_t mag;
    int16_t spd;
    int16_t potions;
    int16_t ethers;
    int16_t padding;
    int32_t exp;
    int32_t gold;
};

namespace flag
{
    constexpr uint32_t intro_seen = 1 << 0;
    constexpr uint32_t golem_defeated = 1 << 1;
    constexpr uint32_t talked_elder = 1 << 2;
}

// Everything that is written to SRAM. Must stay trivially copyable.
struct game_state
{
    hero_stats hero;
    int32_t x;                  // Hero position in world pixels (feet center).
    int32_t y;
    uint8_t dir;
    uint8_t padding[3];
    uint32_t flags;
    uint32_t play_frames;
    uint8_t enemy_alive[max_world_enemies];
};

// Runtime only data shared between scenes (not saved).
struct session
{
    game_state state;
    int battle_symbol = -1;     // Index in map_data::spawns of the symbol that started the battle.
    int battle_formation = 0;
    bool battle_forest = false;
    bool battle_won = false;
    bool battle_fled = false;
    int invulnerable_frames = 0;
    bool loaded_from_save = false;
};

session& current_session();

void new_game(game_state& state);
void respawn_enemies(game_state& state);

[[nodiscard]] int exp_for_next_level(int level);

struct level_up_result
{
    int levels = 0;
    int hp = 0;
    int mp = 0;
    int atk = 0;
    int def = 0;
    int mag = 0;
    int spd = 0;
};

// Adds experience, applying level ups. Returns the stat gains.
level_up_result add_exp(hero_stats& hero, int exp);

}

#endif
