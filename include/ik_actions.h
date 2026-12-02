#ifndef IK_ACTIONS_H
#define IK_ACTIONS_H

// Skills and Actions.
//
// Kaito has no character level. He grows by training Skills: every Action trains one or more Skills when used, and
// every Skill unlocks new Actions and strengthens existing ones at level milestones. Equipment decides which
// Actions are usable (for example Punch needs empty hands).
//
// Combat timing: an Action's Speed (1..10) is how many Action Bar segments it takes (0.1s each). Its effect lands
// on its final segment.

#include "bn_string_view.h"

#include "ik_game_state.h"

namespace ik
{

constexpr int action_bar_segments = 10;
constexpr int frames_per_segment = 6;       // 0.1 seconds at 60 fps.

enum skill_id
{
    skill_unarmed,
    skill_defense,
    skill_athletics,
    skills_count
};

static_assert(skills_count <= max_skills);

struct skill_def
{
    bn::string_view name;
    bn::string_view short_name;
};

[[nodiscard]] const skill_def& skill(int id);

enum class action_category : uint8_t
{
    offense,
    defense,
    items,
    magic,
};

constexpr int action_categories_count = 4;

[[nodiscard]] bn::string_view category_name(action_category category);

enum class action_effect : uint8_t
{
    attack,         // Damages the target on the final segment.
    defend,         // Reduces Offense damage while active (see the Block chaining rule in the battle scene).
    flee,           // Escapes from battle on the final segment (not from bosses).
    heal_hp,        // Item: restores HP.
    heal_mp,        // Item: restores MP.
};

enum class action_requirement : uint8_t
{
    none,
    unarmed,        // Only with no weapon equipped.
    weapon,         // Only with a weapon equipped.
};

enum action_id
{
    act_punch,
    act_jab,
    act_kick,
    act_block,
    act_brace,
    act_dodge,
    act_run,
    act_potion,
    act_ether,
    actions_count
};

struct action_def
{
    bn::string_view name;
    bn::string_view short_name;     // Used on narrow Action Bar blocks.
    bn::string_view description;
    action_category category;
    action_effect effect;
    action_requirement requirement;
    int8_t skills[2];               // Skills trained by this action (-1 = none).
    int8_t unlock_skill;            // Skill that unlocks it (-1 = always known).
    int8_t unlock_level;
    int8_t speed;
    int8_t power;                   // Damage or amount healed.
    int8_t reduction;               // Damage reduction percentage for defend actions.
};

[[nodiscard]] const action_def& action(int id);

[[nodiscard]] int skill_level(const hero_stats& hero, int skill);

// Skills start at level 0, hidden from the player until they reach level 1.
[[nodiscard]] inline bool skill_discovered(const hero_stats& hero, int skill)
{
    return hero.skill_level[skill] > 0;
}

// Discovered skills sorted from highest to lowest level. Returns how many were written.
int sorted_skills(const hero_stats& hero, int* output);

// Experience needed to go from level to level + 1.
[[nodiscard]] int skill_xp_needed(int level);

[[nodiscard]] int max_hp_for(const hero_stats& hero);

// Learned (skill unlocked) and usable with the current equipment / inventory.
[[nodiscard]] bool action_known(const hero_stats& hero, int id);
[[nodiscard]] bool action_usable(const hero_stats& hero, int id);

// Values with skill milestones applied.
[[nodiscard]] int action_speed(const hero_stats& hero, int id);
[[nodiscard]] int action_power(const hero_stats& hero, int id);
[[nodiscard]] int action_reduction(const hero_stats& hero, int id);

struct skill_level_up
{
    int skill = -1;
    int level = 0;
};

// Adds experience to a skill. Returns true if it leveled up (max HP is updated).
bool add_skill_xp(hero_stats& hero, int skill, int amount);

// Gives experience to every skill trained by the action. Returns how many skills leveled up, writing them in
// output (up to 2).
int train_action(hero_stats& hero, int id, int amount, skill_level_up* output);

}

#endif
