#include "ik_game_state.h"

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
    hero.level = 1;
    hero.max_hp = 42;
    hero.hp = hero.max_hp;
    hero.max_mp = 12;
    hero.mp = hero.max_mp;
    hero.atk = 10;
    hero.def = 5;
    hero.mag = 8;
    hero.spd = 8;
    hero.potions = 3;
    hero.ethers = 1;
    hero.exp = 0;
    hero.gold = 20;

    state.x = map_data::start_x * 16 + 8;
    state.y = map_data::start_y * 16 + 12;
    state.dir = uint8_t(direction::down);
    respawn_enemies(state);
}

void respawn_enemies(game_state& state)
{
    constexpr int spawns_count = int(sizeof(map_data::spawns) / sizeof(map_data::spawns[0]));
    static_assert(spawns_count <= max_world_enemies);

    for(int index = 0; index < max_world_enemies; ++index)
    {
        state.enemy_alive[index] = index < spawns_count;

        // The golem guardian (symbol 5) stays defeated forever.
        if(index < spawns_count && map_data::spawns[index].symbol == 5 && (state.flags & flag::golem_defeated))
        {
            state.enemy_alive[index] = false;
        }
    }
}

int exp_for_next_level(int level)
{
    // Total experience needed to reach level + 1.
    return 8 * level * level + 12 * level;
}

level_up_result add_exp(hero_stats& hero, int exp)
{
    level_up_result result;
    hero.exp += exp;

    while(hero.level < max_level && hero.exp >= exp_for_next_level(hero.level))
    {
        ++hero.level;
        ++result.levels;

        int hp = 7 + (hero.level % 3);
        int mp = 2 + (hero.level % 2);
        int atk = 2 + (hero.level % 4 == 0);
        int def = 1 + (hero.level % 2);
        int mag = 2 + (hero.level % 3 == 0);
        int spd = 1;

        hero.max_hp += hp;
        hero.max_mp += mp;
        hero.atk += atk;
        hero.def += def;
        hero.mag += mag;
        hero.spd += spd;
        result.hp += hp;
        result.mp += mp;
        result.atk += atk;
        result.def += def;
        result.mag += mag;
        result.spd += spd;
    }

    if(result.levels)
    {
        // Level ups fully restore the hero, a classic JRPG mercy.
        hero.hp = hero.max_hp;
        hero.mp = hero.max_mp;
    }

    return result;
}

}
