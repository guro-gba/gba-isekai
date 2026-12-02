#include "ik_game_state.h"

#include "ik_actions.h"
#include "ik_map_data.h"

namespace ik
{

session& current_session()
{
    static session instance;
    return instance;
}

void new_game(game_state& state)
{
    state = game_state{};

    hero_stats& hero = state.hero;

    for(int index = 0; index < max_skills; ++index)
    {
        hero.skill_level[index] = 0;     // Skills are hidden until they reach level 1.
        hero.skill_xp[index] = 0;
    }

    hero.weapon = weapon::none;
    hero.armor = armor::school_uniform;
    hero.max_hp = max_hp_for(hero);
    hero.hp = hero.max_hp;
    hero.max_mp = 0;
    hero.mp = 0;
    hero.potions = 0;
    hero.ethers = 0;
    hero.gold = 10;

    state.map = uint8_t(map_data::start_map);
    state.x = map_data::start_x * 16 + 8;
    state.y = map_data::start_y * 16 + 12;
    state.dir = uint8_t(direction::down);
    respawn_enemies(state);
}

void respawn_enemies(game_state& state)
{
    static_assert(map_data::total_spawns <= max_world_enemies);

    for(int index = 0; index < max_world_enemies; ++index)
    {
        state.enemy_alive[index] = false;
    }

    for(const map_data::map_def& map : map_data::maps)
    {
        for(int index = 0; index < map.spawns_count; ++index)
        {
            // The golem guardian (symbol 5) stays defeated forever.
            bool golem = map.spawns[index].symbol == 5;
            state.enemy_alive[map.spawn_base + index] = ! (golem && (state.flags & flag::golem_defeated));
        }
    }
}

}
