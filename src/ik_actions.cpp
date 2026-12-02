#include "ik_actions.h"

#include "bn_assert.h"
#include "bn_math.h"

namespace ik
{

namespace
{
    constexpr skill_def skills[skills_count] = {
        { "Unarmed Combat", "Unarmed" },
        { "Defense", "Defense" },
        { "Athletics", "Athletics" },
    };

    constexpr action_def actions[actions_count] = {
        { "Punch", "Pnch", "A solid punch. Needs bare hands.",
          action_category::offense, action_effect::attack, action_requirement::unarmed,
          { skill_unarmed, -1 }, -1, 0, 10, 6, 0 },
        { "Jab", "Jab", "A quick, light punch.",
          action_category::offense, action_effect::attack, action_requirement::unarmed,
          { skill_unarmed, -1 }, skill_unarmed, 2, 5, 3, 0 },
        { "Kick", "Kick", "A slow but heavy kick.",
          action_category::offense, action_effect::attack, action_requirement::unarmed,
          { skill_unarmed, skill_athletics }, skill_unarmed, 4, 10, 10, 0 },
        { "Block", "Blk", "Guards at the end. Chain to hold.",
          action_category::defense, action_effect::defend, action_requirement::none,
          { skill_defense, -1 }, -1, 0, 5, 0, 25 },
        { "Brace", "Brc", "A short guard for small gaps.",
          action_category::defense, action_effect::defend, action_requirement::none,
          { skill_defense, -1 }, skill_defense, 3, 2, 0, 15 },
        { "Dodge", "Ddg", "Sidestep at the end: -70% dmg.",
          action_category::defense, action_effect::defend, action_requirement::none,
          { skill_athletics, skill_defense }, skill_athletics, 2, 4, 0, 70 },
        { "Run", "Run", "Flee on the last segment.",
          action_category::defense, action_effect::flee, action_requirement::none,
          { skill_athletics, -1 }, -1, 0, 8, 0, 0 },
        { "Potion", "Pot", "Restores 30 HP.",
          action_category::items, action_effect::heal_hp, action_requirement::none,
          { -1, -1 }, -1, 0, 6, 30, 0 },
        { "Ether", "Eth", "Restores 15 MP.",
          action_category::items, action_effect::heal_mp, action_requirement::none,
          { -1, -1 }, -1, 0, 6, 15, 0 },
    };
}

const skill_def& skill(int id)
{
    BN_ASSERT(id >= 0 && id < skills_count, "Invalid skill: ", id);

    return skills[id];
}

bn::string_view category_name(action_category category)
{
    constexpr bn::string_view names[] = { "Offense", "Defense", "Items", "Magic" };
    return names[int(category)];
}

const action_def& action(int id)
{
    BN_ASSERT(id >= 0 && id < actions_count, "Invalid action: ", id);

    return actions[id];
}

int skill_level(const hero_stats& hero, int skill)
{
    return hero.skill_level[skill];
}

int sorted_skills(const hero_stats& hero, int* output)
{
    int count = 0;

    for(int index = 0; index < skills_count; ++index)
    {
        if(skill_discovered(hero, index))
        {
            // Insertion sort: higher level first, then more progress, then skill order.
            int position = count;

            while(position > 0)
            {
                int other = output[position - 1];
                bool before = hero.skill_level[index] > hero.skill_level[other] ||
                        (hero.skill_level[index] == hero.skill_level[other] &&
                         hero.skill_xp[index] > hero.skill_xp[other]);

                if(! before)
                {
                    break;
                }

                output[position] = other;
                --position;
            }

            output[position] = index;
            ++count;
        }
    }

    return count;
}

int skill_xp_needed(int level)
{
    return 8 + level * 6;
}

int max_hp_for(const hero_stats& hero)
{
    // 30 HP, +3 for every skill level gained.
    int result = 30;

    for(int index = 0; index < skills_count; ++index)
    {
        result += hero.skill_level[index] * 3;
    }

    return result;
}

bool action_known(const hero_stats& hero, int id)
{
    const action_def& def = action(id);
    return def.unlock_skill < 0 || skill_level(hero, def.unlock_skill) >= def.unlock_level;
}

bool action_usable(const hero_stats& hero, int id)
{
    const action_def& def = action(id);

    if(! action_known(hero, id))
    {
        return false;
    }

    if(def.requirement == action_requirement::unarmed && hero.weapon != weapon::none)
    {
        return false;
    }

    if(def.requirement == action_requirement::weapon && hero.weapon == weapon::none)
    {
        return false;
    }

    if(def.effect == action_effect::heal_hp)
    {
        return hero.potions > 0;
    }

    if(def.effect == action_effect::heal_mp)
    {
        return hero.ethers > 0 && hero.max_mp > 0;
    }

    return true;
}

int action_speed(const hero_stats& hero, int id)
{
    int result = action(id).speed;

    // Athletics milestone: a well trained runner gets away faster.
    if(id == act_run && skill_level(hero, skill_athletics) >= 4)
    {
        result = 6;
    }

    return result;
}

int action_power(const hero_stats& hero, int id)
{
    const action_def& def = action(id);
    int result = def.power;

    if(def.effect == action_effect::attack && def.requirement == action_requirement::unarmed)
    {
        // Unarmed Combat milestones: +20% damage at levels 3, 5, 7 and 9.
        int unarmed = skill_level(hero, skill_unarmed);
        int milestones = (unarmed >= 3) + (unarmed >= 5) + (unarmed >= 7) + (unarmed >= 9);
        result += result * milestones / 5;
    }

    return result;
}

int action_reduction(const hero_stats& hero, int id)
{
    const action_def& def = action(id);
    int result = def.reduction;

    if(def.effect == action_effect::defend && id != act_dodge)
    {
        // Defense: +5% per level, up to 60%.
        result = bn::min(60, result + skill_level(hero, skill_defense) * 5);
    }

    return result;
}

bool add_skill_xp(hero_stats& hero, int skill, int amount)
{
    if(hero.skill_level[skill] >= max_skill_level)
    {
        return false;
    }

    bool leveled = false;
    int xp = hero.skill_xp[skill] + amount;

    while(hero.skill_level[skill] < max_skill_level && xp >= skill_xp_needed(hero.skill_level[skill]))
    {
        xp -= skill_xp_needed(hero.skill_level[skill]);
        ++hero.skill_level[skill];
        leveled = true;
    }

    hero.skill_xp[skill] = uint16_t(hero.skill_level[skill] >= max_skill_level ? 0 : xp);

    if(leveled)
    {
        int old_max = hero.max_hp;
        hero.max_hp = int16_t(max_hp_for(hero));
        hero.hp = int16_t(hero.hp + hero.max_hp - old_max);
    }

    return leveled;
}

int train_action(hero_stats& hero, int id, int amount, skill_level_up* output)
{
    int count = 0;

    for(int8_t skill : action(id).skills)
    {
        if(skill >= 0 && add_skill_xp(hero, skill, amount))
        {
            output[count].skill = skill;
            output[count].level = hero.skill_level[skill];
            ++count;
        }
    }

    return count;
}

}
