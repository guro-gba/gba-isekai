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
constexpr int max_skills = 8;
constexpr int max_skill_level = 10;

// Equipment ids (0 = nothing equipped).
namespace weapon
{
    constexpr uint8_t none = 0;
}

namespace armor
{
    constexpr uint8_t school_uniform = 0;
}

// Kaito's persistent stats. There are no character levels: he grows by training Skills (see ik_actions.h).
struct hero_stats
{
    int16_t hp;
    int16_t max_hp;
    int16_t mp;
    int16_t max_mp;
    int16_t potions;
    int16_t ethers;
    int32_t gold;
    uint8_t weapon;
    uint8_t armor;
    uint8_t padding[2];
    uint8_t skill_level[max_skills];
    uint16_t skill_xp[max_skills];      // Progress toward the next level.
};

namespace flag
{
    constexpr uint32_t intro_seen = 1 << 0;
    constexpr uint32_t golem_defeated = 1 << 1;
    constexpr uint32_t talked_elder = 1 << 2;
    constexpr uint32_t woke_up = 1 << 3;            // Saw the wake up scene in the alley.
}

// Everything that is written to SRAM. Must stay trivially copyable.
struct game_state
{
    hero_stats hero;
    int32_t x;                  // Hero position in world pixels (feet center).
    int32_t y;
    uint8_t dir;
    uint8_t map;                // Current map (see map_data::maps).
    uint8_t padding[2];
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
    bool show_banner = false;   // Show the area name when the world scene starts (map changes).
};

session& current_session();

void new_game(game_state& state);
void respawn_enemies(game_state& state);

}

#endif
