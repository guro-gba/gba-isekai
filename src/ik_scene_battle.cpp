// Action Bar battles, shown in a Golden Sun style view over Kaito's shoulder.
//
// Planning (time paused): Kaito fills a 10 segment Action Bar with actions. Each action takes as many segments as
// its Speed and is placed in the leftmost free space; placed actions can be moved (gaps are allowed) or removed.
// "Go!" plays the turn in real time, 0.1s per segment. Enemies fill their own hidden bars, and everything runs at
// the same time: an action's effect lands on its final segment.
//
// Defense rule: a defensive action is active only on its final segment, but if the same defensive action follows
// immediately, the effect stays active for the whole following action. This carries over from one turn to the
// next.

#include "bn_bg_palettes.h"
#include "bn_format.h"
#include "bn_keypad.h"
#include "bn_math.h"
#include "bn_random.h"
#include "bn_regular_bg_ptr.h"
#include "bn_sprite_ptr.h"
#include "bn_sprite_affine_mat_ptr.h"
#include "bn_vector.h"

#include "bn_regular_bg_items_battle_forest.h"
#include "bn_regular_bg_items_battle_meadow.h"
#include "bn_sprite_items_fx_burst.h"
#include "bn_sprite_items_fx_heal.h"
#include "bn_sprite_items_fx_slash.h"
#include "bn_sprite_items_hero_battle.h"
#include "bn_sprite_items_portrait_goddess.h"
#include "bn_sprite_items_target_arrow.h"

#include "ik_actions.h"
#include "ik_battle_data.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    constexpr int max_enemies = 3;
    constexpr int segments = action_bar_segments;

    // Screen positions (feet) with the camera centered.
    constexpr int hero_home_x = 46;
    constexpr int hero_home_y = 104;
    constexpr int bg_y = 28;

    // UI layout (tiles).
    constexpr int bar_x = 2;            // Action Bar: tiles 2..21, rows 14..15 (16 pixels per segment).
    constexpr int bar_y = 14;
    constexpr int go_x = 188;           // "Go!" text position (pixels).
    constexpr int go_y = 112;
    constexpr int tabs_y = 136;
    constexpr int tab_x[action_categories_count] = { 18, 76, 136, 184 };

    // UI tiles (see build_ui() in tools/gen_assets.py).
    constexpr int tile_segment = 39;
    constexpr int tile_block = 43;

    // Hero battle sprite frames (see HERO_POSES in tools/pixelart.py).
    enum hero_pose
    {
        pose_idle0,
        pose_idle1,
        pose_run0,
        pose_run1,
        pose_windup,
        pose_punch,
        pose_kick,
        pose_block,
        pose_hurt,
        pose_victory,
        pose_item,
        pose_dodge,
    };

    // An action placed on an Action Bar.
    struct slot
    {
        int8_t action;      // Hero: action id. Enemy: index in its action list.
        int8_t start;       // First segment (0 based).
        int8_t length;
        int8_t target;      // Hero attacks: enemy index.

        [[nodiscard]] int end() const
        {
            return start + length - 1;
        }
    };

    using bar = bn::vector<slot, segments>;

    // Damage reduction percentage per segment, following the defense chaining rule.
    struct coverage
    {
        int reduction[segments] = {};
        int source[segments];       // Slot index providing the reduction (-1 = none).
        int carry_action = -1;      // Defensive action active on the last segment (carries to the next turn).
        int carry_reduction = 0;
    };

    struct battler
    {
        const enemy_def* def = nullptr;
        int hp = 0;
        int x = 0;                  // Feet position (screen space, camera at 0).
        int y = 0;
        bn::fixed ox;               // Animation offsets.
        bn::fixed oy;
        bool alive = false;
        int dying = 0;
        int carry_action = -1;
        int carry_reduction = 0;
        bar plan;
        coverage cover;
        bn::optional<bn::sprite_ptr> sprite;
    };

    struct popup
    {
        bn::vector<bn::sprite_ptr, 4> sprites;
        int frames = 0;
        int rise = 12;
    };

    int ease(int step, int steps)
    {
        int t = step * 256 / steps;
        return t < 128 ? (2 * t * t) / 256 : 256 - (2 * (256 - t) * (256 - t)) / 256;
    }

    bn::fixed lerp(bn::fixed a, bn::fixed b, int step, int steps)
    {
        return a + (b - a) * step / steps;
    }

    bn::fixed approach(bn::fixed value, bn::fixed target, bn::fixed speed)
    {
        if(value < target)
        {
            return bn::min(value + speed, target);
        }

        return bn::max(value - speed, target);
    }

    bool segment_used(const bar& b, int segment)
    {
        for(const slot& s : b)
        {
            if(segment >= s.start && segment <= s.end())
            {
                return true;
            }
        }

        return false;
    }

    bool range_free(const bar& b, int start, int length, int ignore = -1)
    {
        if(start < 0 || start + length > segments)
        {
            return false;
        }

        for(int index = 0; index < b.size(); ++index)
        {
            const slot& s = b[index];

            if(index != ignore && start <= s.end() && s.start <= start + length - 1)
            {
                return false;
            }
        }

        return true;
    }

    int first_fit(const bar& b, int length)
    {
        for(int start = 0; start + length <= segments; ++start)
        {
            if(range_free(b, start, length))
            {
                return start;
            }
        }

        return -1;
    }

    void sort_bar(bar& b)
    {
        for(int i = 1; i < b.size(); ++i)
        {
            for(int j = i; j > 0 && b[j].start < b[j - 1].start; --j)
            {
                bn::swap(b[j], b[j - 1]);
            }
        }
    }

    // reduction_of(slot) returns the reduction percentage of a slot, or -1 if it's not a defensive action.
    template<typename ReductionOf>
    coverage compute_coverage(const bar& b, int carry_action, int carry_reduction, ReductionOf&& reduction_of)
    {
        coverage result;

        for(int segment = 0; segment < segments; ++segment)
        {
            result.source[segment] = -1;
        }

        // The previous slot in time, starting with the last defensive action of the previous turn.
        int previous_action = carry_action;
        int previous_end = carry_action >= 0 ? -1 : -100;

        for(int index = 0; index < b.size(); ++index)
        {
            const slot& s = b[index];
            int reduction = reduction_of(s);

            if(reduction >= 0)
            {
                bool chained = previous_action == s.action && previous_end == s.start - 1;
                int from = chained ? s.start : s.end();

                for(int segment = from; segment <= s.end(); ++segment)
                {
                    if(reduction >= result.reduction[segment])
                    {
                        result.reduction[segment] = reduction;
                        result.source[segment] = index;
                    }
                }

                if(s.end() == segments - 1)
                {
                    result.carry_action = s.action;
                    result.carry_reduction = reduction;
                }
            }

            previous_action = reduction >= 0 ? s.action : -1;
            previous_end = s.end();
        }

        (void) carry_reduction;
        return result;
    }

    class battle
    {

    public:
        explicit battle(session& session) :
            _session(session),
            _hero(session.state.hero),
            _bg(session.battle_forest ? bn::regular_bg_items::battle_forest.create_bg(0, bg_y) :
                                        bn::regular_bg_items::battle_meadow.create_bg(0, bg_y)),
            _hero_sprite(bn::sprite_items::hero_battle.create_sprite(0, 0)),
            _layer(1)
        {
            _bg.set_priority(3);
            _hero_sprite.set_bg_priority(2);

            formation f = formation_for_symbol(session.battle_formation, _random.get_int(1024));
            int count = 0;

            for(int slot_enemy : f.enemies)
            {
                count += slot_enemy >= 0;
            }

            constexpr int positions[3][3][2] = {
                { { 134, 92 }, { 0, 0 }, { 0, 0 } },
                { { 120, 88 }, { 180, 92 }, { 0, 0 } },
                { { 108, 86 }, { 158, 94 }, { 206, 86 } },
            };
            int position = 0;

            for(int enemy_index : f.enemies)
            {
                if(enemy_index < 0)
                {
                    continue;
                }

                battler& b = _enemies[position];
                b.def = &enemy(enemy_index);
                b.hp = b.def->hp;
                b.alive = true;
                b.x = positions[count - 1][position][0];
                b.y = positions[count - 1][position][1];
                b.sprite = b.def->battle_sprite->create_sprite(0, 0);
                b.sprite->set_bg_priority(2);
                ++position;
            }

            _enemies_count = count;
            _apply_view();
        }

        scene_type run()
        {
            bn::bg_palettes::set_transparent_color(bn::color(3, 2, 6));
            _draw_status();

            _cam = 60;
            _apply_view();
            fade_in(16, bn::color(31, 31, 31));
            _pan_to(0, 24);

            if(_enemies_count == 1)
            {
                _message(bn::format<48>("{} appears!", _enemies[0].def->name));
            }
            else if(_enemies[0].def == _enemies[1].def && (_enemies_count == 2 || _enemies[1].def == _enemies[2].def))
            {
                _message(bn::format<48>("{} {}s appear!", _enemies_count == 2 ? "Two" : "Three",
                                        _enemies[0].def->name));
            }
            else
            {
                _message("A pack of monsters appears!");
            }

            _clear_message();

            while(true)
            {
                _plan_turn();

                scene_type next;

                if(_play_turn(next))
                {
                    return next;
                }

                _announce_level_ups();
            }
        }

    private:
        session& _session;
        hero_stats& _hero;
        bn::regular_bg_ptr _bg;
        bn::sprite_ptr _hero_sprite;
        window_layer _layer;
        battler _enemies[max_enemies];
        int _enemies_count = 0;
        bn::random _random;
        text_sprites _status_text;
        text_sprites _message_text;
        bn::vector<popup, 6> _popups;
        bn::fixed _cam;
        bn::fixed _hero_x = hero_home_x;
        bn::fixed _hero_y = hero_home_y;
        int _hero_pose = pose_idle0;
        bool _hero_idle = true;
        int _hero_blink = 0;
        int _counter = 0;
        int _shake = 0;

        bar _plan;
        bar _last_plan;
        int _hero_carry_action = -1;
        bn::vector<skill_level_up, 8> _level_ups;
        bool _known_before[actions_count] = {};

        // ---------------------------------------------------------------------------------------------------------
        // View
        // ---------------------------------------------------------------------------------------------------------

        void _apply_view()
        {
            int offset = 0;

            if(_shake > 0)
            {
                offset = (_shake % 4) < 2 ? 3 : -3;
            }

            bn::fixed cam = _cam - offset;
            _bg.set_position(-cam, bg_y);

            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(b.sprite)
                {
                    bn::fixed x = b.x + b.ox - cam;
                    bn::fixed y = b.y + b.oy;
                    b.sprite->set_position(x - 120, y - 30 - 80);
                    b.sprite->set_z_order(-y.integer());
                }
            }

            _hero_sprite.set_tiles(bn::sprite_items::hero_battle.tiles_item(), _hero_pose);
            _hero_sprite.set_position(_hero_x - cam - 120, _hero_y - 28 - 80);
            _hero_sprite.set_z_order(-_hero_y.integer());
            _hero_sprite.set_visible(_hero_blink == 0 || (_hero_blink / 2) % 2 == 0);
        }

        void _animate()
        {
            ++_counter;

            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(! b.sprite)
                {
                    continue;
                }

                if(b.dying > 0)
                {
                    int step = 17 - b.dying;
                    b.sprite->set_vertical_scale(bn::max(bn::fixed(0.0625), bn::fixed(16 - step + 1) / 16));
                    b.sprite->set_horizontal_scale(1 + bn::fixed(step) / 32);
                    b.sprite->set_visible(step % 2 == 0);

                    if(--b.dying == 0)
                    {
                        b.sprite.reset();
                    }

                    continue;
                }

                int frame = ((_counter + index * 7) / 14) % 4;
                b.sprite->set_tiles(b.def->battle_sprite->tiles_item(), frame == 3 ? 1 : frame);
            }

            if(_hero_idle)
            {
                _hero_pose = (_counter / 24) % 2 ? pose_idle1 : pose_idle0;
            }

            if(_hero_blink > 0)
            {
                --_hero_blink;
            }

            for(int index = 0; index < _popups.size(); )
            {
                popup& p = _popups[index];
                ++p.frames;

                if(p.frames < p.rise)
                {
                    for(bn::sprite_ptr& sprite : p.sprites)
                    {
                        sprite.set_y(sprite.y() - 1);
                    }
                }

                if(p.frames > 40)
                {
                    _popups.erase(_popups.begin() + index);
                }
                else
                {
                    ++index;
                }
            }

            if(_shake > 0)
            {
                --_shake;
            }

            _apply_view();
        }

        void _frame()
        {
            _animate();
            bn::core::update();
        }

        void _wait(int frames)
        {
            for(int index = 0; index < frames; ++index)
            {
                _frame();
            }
        }

        void _pan_to(bn::fixed target, int frames)
        {
            bn::fixed start = _cam;

            for(int step = 1; step <= frames; ++step)
            {
                _cam = lerp(start, target, ease(step, frames), 256);
                _frame();
            }
        }

        int _enemy_screen_x(const battler& b) const
        {
            return (b.x + b.ox - _cam).integer();
        }

        int _alive_enemies() const
        {
            int result = 0;

            for(int index = 0; index < _enemies_count; ++index)
            {
                result += _enemies[index].alive;
            }

            return result;
        }

        int _first_alive() const
        {
            for(int index = 0; index < _enemies_count; ++index)
            {
                if(_enemies[index].alive)
                {
                    return index;
                }
            }

            return -1;
        }

        bool _boss_fight() const
        {
            for(int index = 0; index < _enemies_count; ++index)
            {
                if(_enemies[index].def->boss)
                {
                    return true;
                }
            }

            return false;
        }

        // ---------------------------------------------------------------------------------------------------------
        // UI helpers
        // ---------------------------------------------------------------------------------------------------------

        void _message(const bn::string_view& text, int frames = 50)
        {
            _message_text.clear();
            _layer.draw_window(0, 16, 30, 4);
            _layer.commit();
            print(12, 136, text, _message_text);

            for(int index = 0; index < frames; ++index)
            {
                if(index > 8 && (bn::keypad::a_pressed() || bn::keypad::b_pressed()))
                {
                    break;
                }

                _frame();
            }
        }

        void _clear_message()
        {
            _message_text.clear();
            _layer.clear_rect(0, 16, 30, 4);
            _layer.commit();
        }

        void _draw_status()
        {
            _status_text.clear();
            bool has_mp = _hero.max_mp > 0;
            _layer.clear_rect(17, 0, 13, 5);
            _layer.draw_window(17, 0, 13, has_mp ? 5 : 4);
            print_small(144, 8, "KAITO", _status_text, text_color::pink);
            print_small(144, 16, "HP", _status_text);
            text_color hp_color = _hero.hp * 4 <= _hero.max_hp ? text_color::red : text_color::white;
            print_small_right(232, 16, bn::format<16>("{}/{}", _hero.hp, _hero.max_hp), _status_text, hp_color);
            _layer.draw_bar(20, 2, 4, _hero.hp, _hero.max_hp, bar_kind::hp);

            if(has_mp)
            {
                print_small(144, 24, "MP", _status_text);
                print_small_right(232, 24, bn::format<16>("{}/{}", _hero.mp, _hero.max_mp), _status_text);
                _layer.draw_bar(20, 3, 4, _hero.mp, _hero.max_mp, bar_kind::mp);
            }

            _layer.commit();
        }

        void _popup(int x, int y, const bn::string_view& text, text_color color, bool small = false)
        {
            if(_popups.full())
            {
                _popups.erase(_popups.begin());
            }

            popup p;

            if(small)
            {
                print_small(x - text_generator().width(text) / 3, y, text, p.sprites, color);
                p.rise = 4;
            }
            else
            {
                print_centered(x, y, text, p.sprites, color);
            }

            _popups.push_back(bn::move(p));
        }

        // Draws the Action Bar (planning or playback) in the window layer, plus labels.
        void _draw_bar_tiles()
        {
            _draw_bar_tiles(_plan);
        }

        void _draw_bar(const bar& b, text_sprites& labels)
        {
            labels.clear();
            _draw_bar_tiles(b);

            for(const slot& s : b)
            {
                const action_def& def = action(s.action);
                int first = bar_x + s.start * 2;
                int last = first + s.length * 2 - 1;
                bn::string_view name = s.length >= 4 ? def.name : def.short_name;
                int center = (first * 8 + (last + 1) * 8) / 2;
                print_small(center - _small_width(name) / 2, bar_y * 8 + 4, name, labels);
            }
        }

        void _draw_bar_tiles(const bar& b)
        {
            for(int segment = 0; segment < segments; ++segment)
            {
                int x = bar_x + segment * 2;
                _layer.set_tile(x, bar_y, tile_segment);
                _layer.set_tile(x + 1, bar_y, tile_segment + 1);
                _layer.set_tile(x, bar_y + 1, tile_segment + 2);
                _layer.set_tile(x + 1, bar_y + 1, tile_segment + 3);
            }

            for(const slot& s : b)
            {
                const action_def& def = action(s.action);
                int base = tile_block + int(def.category) * 6;
                int first = bar_x + s.start * 2;
                int last = first + s.length * 2 - 1;

                for(int x = first; x <= last; ++x)
                {
                    int part = x == first ? 0 : (x == last ? 2 : 1);
                    _layer.set_tile(x, bar_y, base + part);
                    _layer.set_tile(x, bar_y + 1, base + 3 + part);
                }
            }

            _layer.commit();
        }

        int _small_width(const bn::string_view& text) const
        {
            // The 8x8 font is roughly half as wide as the 8x16 one.
            return text_generator().width(text) * 5 / 7;
        }

        // ---------------------------------------------------------------------------------------------------------
        // Planning
        // ---------------------------------------------------------------------------------------------------------

        bool _any_action_fits() const
        {
            for(int id = 0; id < actions_count; ++id)
            {
                if(action_usable(_hero, id) && _usable_now(id) && first_fit(_plan, action_speed(_hero, id)) >= 0)
                {
                    return true;
                }
            }

            return false;
        }

        // Extra conditions on top of action_usable (items already queued this turn, etc).
        bool _usable_now(int id) const
        {
            const action_def& def = action(id);

            if(def.effect == action_effect::heal_hp || def.effect == action_effect::heal_mp)
            {
                int queued = 0;

                for(const slot& s : _plan)
                {
                    queued += s.action == id;
                }

                int owned = def.effect == action_effect::heal_hp ? _hero.potions : _hero.ethers;
                return queued < owned;
            }

            return true;
        }

        void _plan_turn()
        {
            _plan.clear();

            for(int id = 0; id < actions_count; ++id)
            {
                _known_before[id] = action_known(_hero, id);
            }

            text_sprites labels;
            text_sprites tabs;
            text_sprites go_text;
            bn::sprite_ptr cursor = detail::create_cursor();
            bn::sprite_ptr bar_arrow = bn::sprite_items::target_arrow.create_sprite(0, 0);
            bar_arrow.set_bg_priority(0);
            bar_arrow.set_visible(false);

            _layer.draw_window(0, 13, 30, 7);
            _draw_bar(_plan, labels);
            print(go_x, go_y, "Go!", go_text, text_color::yellow);

            _draw_tabs(tabs);

            // Focus: 0..3 categories, 4 = Go!, 5 = Action Bar.
            int focus = _any_action_fits() ? 0 : 4;
            int bar_index = 0;
            int counter = 0;

            while(true)
            {
                ++counter;
                int bob = (counter / 8) % 2;

                if(focus < 4)
                {
                    cursor.set_visible(true);
                    bar_arrow.set_visible(false);
                    cursor.set_position(sx(tab_x[focus] - 10 + bob), sy(tabs_y + 4));
                }
                else if(focus == 4)
                {
                    cursor.set_visible(true);
                    bar_arrow.set_visible(false);
                    cursor.set_position(sx(go_x - 10 + bob), sy(go_y + 4));
                }
                else
                {
                    cursor.set_visible(false);
                    bar_arrow.set_visible(true);
                    const slot& s = _plan[bar_index];
                    bar_arrow.set_tiles(bn::sprite_items::target_arrow.tiles_item(), bob);
                    bar_arrow.set_position(sx(bar_x * 8 + s.start * 16 + s.length * 8), sy(bar_y * 8 - 7));
                }

                if(counter > 1)
                {
                    if(focus <= 4)
                    {
                        if(bn::keypad::left_pressed())
                        {
                            focus = (focus + 4) % 5;
                        }
                        else if(bn::keypad::right_pressed())
                        {
                            focus = (focus + 1) % 5;
                        }
                        else if(bn::keypad::up_pressed() && ! _plan.empty())
                        {
                            focus = 5;
                            bar_index = 0;
                        }
                        else if(bn::keypad::select_pressed() && ! _last_plan.empty())
                        {
                            _repeat_last_plan();
                            _draw_bar(_plan, labels);

                            if(! _any_action_fits())
                            {
                                focus = 4;
                            }
                        }
                        else if(bn::keypad::b_pressed() && ! _plan.empty())
                        {
                            // Quick undo: remove the rightmost action.
                            _plan.pop_back();
                            _draw_bar(_plan, labels);
                            focus = bn::min(focus, 3);
                        }
                        else if(bn::keypad::a_pressed())
                        {
                            if(focus == 4)
                            {
                                break;
                            }

                            if(_category_count(action_category(focus)) > 0)
                            {
                                tabs.clear();
                                cursor.set_visible(false);

                                if(_choose_from_category(action_category(focus)))
                                {
                                    _draw_bar(_plan, labels);

                                    if(! _any_action_fits())
                                    {
                                        focus = 4;
                                    }
                                }

                                _draw_tabs(tabs);
                                counter = 0;
                            }
                        }
                    }
                    else
                    {
                        if(bn::keypad::left_pressed())
                        {
                            bar_index = (bar_index + _plan.size() - 1) % _plan.size();
                        }
                        else if(bn::keypad::right_pressed())
                        {
                            bar_index = (bar_index + 1) % _plan.size();
                        }
                        else if(bn::keypad::down_pressed() || bn::keypad::b_pressed())
                        {
                            focus = _any_action_fits() ? 0 : 4;
                        }
                        else if(bn::keypad::a_pressed())
                        {
                            bar_arrow.set_visible(false);
                            _edit_slot(bar_index, labels, tabs);

                            if(_plan.empty())
                            {
                                focus = 0;
                            }
                            else
                            {
                                bar_index = bn::min(bar_index, _plan.size() - 1);
                            }

                            if(! _any_action_fits())
                            {
                                focus = 4;
                            }

                            counter = 0;
                        }
                    }
                }

                _animate();
                bn::core::update();
            }

            _last_plan = _plan;
            labels.clear();
            tabs.clear();
            go_text.clear();
        }

        void _repeat_last_plan()
        {
            bar result;

            for(const slot& s : _last_plan)
            {
                if(! action_usable(_hero, s.action) || action_speed(_hero, s.action) != s.length)
                {
                    continue;
                }

                slot copy = s;

                if(action(s.action).effect == action_effect::attack &&
                        (copy.target >= _enemies_count || ! _enemies[copy.target].alive))
                {
                    copy.target = int8_t(_first_alive());
                }

                result.push_back(copy);
            }

            _plan = result;

            // Drop items that aren't owned anymore.
            for(int index = 0; index < _plan.size(); )
            {
                slot s = _plan[index];
                _plan.erase(_plan.begin() + index);

                if(_usable_now(s.action))
                {
                    _plan.insert(_plan.begin() + index, s);
                    ++index;
                }
            }
        }

        void _draw_tabs(text_sprites& tabs)
        {
            tabs.clear();
            _layer.draw_window(0, 13, 30, 7);
            _draw_bar_tiles();
            _layer.commit();

            for(int index = 0; index < action_categories_count; ++index)
            {
                action_category category = action_category(index);
                print(tab_x[index], tabs_y, category_name(category), tabs,
                      _category_count(category) ? text_color::white : text_color::grey);
            }
        }

        // Actions listed in a category (known, and owned for items).
        int _category_count(action_category category) const
        {
            int count = 0;

            for(int id = 0; id < actions_count; ++id)
            {
                const action_def& def = action(id);

                if(def.category != category || ! action_known(_hero, id))
                {
                    continue;
                }

                if((def.effect == action_effect::heal_hp && _hero.potions <= 0) ||
                        (def.effect == action_effect::heal_mp && (_hero.ethers <= 0 || _hero.max_mp <= 0)))
                {
                    continue;
                }

                ++count;
            }

            return count;
        }

        // Action list for a category. Returns true if an action was placed.
        bool _choose_from_category(action_category category)
        {
            int ids[actions_count];
            int count = 0;

            for(int id = 0; id < actions_count; ++id)
            {
                const action_def& def = action(id);

                if(def.category != category || ! action_known(_hero, id))
                {
                    continue;
                }

                if((def.effect == action_effect::heal_hp && _hero.potions <= 0) ||
                        (def.effect == action_effect::heal_mp && (_hero.ethers <= 0 || _hero.max_mp <= 0)))
                {
                    continue;
                }

                ids[count] = id;
                ++count;
            }

            text_sprites texts;
            text_sprites description;
            int height = bn::max(count, 1) * 2 + 2;
            int window_y = 13 - height;
            constexpr int window_x = 0;
            constexpr int window_w = 15;
            _layer.draw_window(window_x, window_y, window_w, height);
            _layer.commit();

            if(count == 0)
            {
                print(16, window_y * 8 + 8, "(nothing yet)", texts, text_color::grey);
                _layer.draw_window(0, 16, 30, 4);
                _layer.commit();
                print(12, tabs_y, "No actions in this category.", description, text_color::grey);
                bn::core::update();

                while(! bn::keypad::a_pressed() && ! bn::keypad::b_pressed())
                {
                    _animate();
                    bn::core::update();
                }

                _layer.clear_rect(window_x, window_y, window_w, height);
                _layer.commit();
                return false;
            }

            bool enabled[actions_count];

            for(int index = 0; index < count; ++index)
            {
                int id = ids[index];
                enabled[index] = action_usable(_hero, id) && _usable_now(id) &&
                        first_fit(_plan, action_speed(_hero, id)) >= 0;

                bn::string<24> label;
                const action_def& def = action(id);

                if(def.effect == action_effect::heal_hp)
                {
                    label = bn::format<24>("{} x{}", def.name, _hero.potions);
                }
                else if(def.effect == action_effect::heal_mp)
                {
                    label = bn::format<24>("{} x{}", def.name, _hero.ethers);
                }
                else
                {
                    label = def.name;
                }

                text_color color = enabled[index] ? text_color::white : text_color::grey;
                print(16, window_y * 8 + 8 + index * 16, label, texts, color);
                print_right(window_w * 8 - 10, window_y * 8 + 8 + index * 16,
                            bn::to_string<4>(action_speed(_hero, id)), texts,
                            enabled[index] ? text_color::yellow : text_color::grey);
            }

            bn::sprite_ptr cursor = detail::create_cursor();
            int selected = 0;
            int shown = -1;
            int counter = 0;
            bool placed = false;

            while(true)
            {
                if(shown != selected)
                {
                    shown = selected;
                    description.clear();
                    _layer.draw_window(0, 16, 30, 4);
                    _layer.commit();
                    const action_def& def = action(ids[selected]);
                    bn::string_view text = def.description;

                    if(! action_usable(_hero, ids[selected]) && def.requirement == action_requirement::unarmed)
                    {
                        text = "Can't use it while holding a weapon.";
                    }
                    else if(! enabled[selected])
                    {
                        text = "Not enough room on the Action Bar.";
                    }

                    print(12, tabs_y, text, description, enabled[selected] ? text_color::white : text_color::grey);
                }

                ++counter;
                cursor.set_position(sx(8 + (counter / 8) % 2), sy(window_y * 8 + 12 + selected * 16));

                if(counter > 1)
                {
                    if(bn::keypad::up_pressed())
                    {
                        selected = (selected + count - 1) % count;
                    }
                    else if(bn::keypad::down_pressed())
                    {
                        selected = (selected + 1) % count;
                    }
                    else if(bn::keypad::b_pressed())
                    {
                        break;
                    }
                    else if(bn::keypad::a_pressed() && enabled[selected])
                    {
                        int id = ids[selected];
                        int target = 0;

                        if(action(id).effect == action_effect::attack)
                        {
                            cursor.set_visible(false);
                            description.clear();
                            target = _choose_target();
                            cursor.set_visible(true);
                        }

                        if(target >= 0)
                        {
                            int length = action_speed(_hero, id);
                            slot s = { int8_t(id), int8_t(first_fit(_plan, length)), int8_t(length), int8_t(target) };
                            _plan.push_back(s);
                            sort_bar(_plan);
                            placed = true;
                            break;
                        }

                        counter = 0;
                        shown = -1;
                    }
                }

                _animate();
                bn::core::update();
            }

            description.clear();
            _layer.clear_rect(window_x, window_y, window_w, height);
            _layer.commit();
            return placed;
        }

        int _choose_target()
        {
            int target = _first_alive();

            if(_alive_enemies() <= 1)
            {
                return target;
            }

            bn::sprite_ptr arrow = bn::sprite_items::target_arrow.create_sprite(0, 0);
            arrow.set_bg_priority(0);
            text_sprites name;
            int shown = -1;
            int counter = 0;

            while(true)
            {
                if(shown != target)
                {
                    shown = target;
                    name.clear();
                    _layer.draw_window(0, 16, 30, 4);
                    _layer.commit();
                    print(12, tabs_y, _enemies[target].def->name, name, text_color::yellow);
                    print_right(228, tabs_y, bn::format<16>("HP {}", _enemies[target].hp), name);
                }

                ++counter;
                const battler& b = _enemies[target];
                arrow.set_tiles(bn::sprite_items::target_arrow.tiles_item(), (counter / 10) % 2);
                arrow.set_position(sx(_enemy_screen_x(b)), sy(b.y - 64));

                if(counter > 1)
                {
                    if(bn::keypad::left_pressed() || bn::keypad::right_pressed())
                    {
                        int step = bn::keypad::left_pressed() ? -1 : 1;

                        for(int tries = 0; tries < _enemies_count; ++tries)
                        {
                            target = (target + step + _enemies_count) % _enemies_count;

                            if(_enemies[target].alive)
                            {
                                break;
                            }
                        }
                    }
                    else if(bn::keypad::a_pressed())
                    {
                        return target;
                    }
                    else if(bn::keypad::b_pressed())
                    {
                        return -1;
                    }
                }

                _animate();
                bn::core::update();
            }
        }

        // Move / Remove menu for a placed action.
        void _edit_slot(int index, text_sprites& labels, text_sprites& tabs)
        {
            tabs.clear();
            text_sprites help;
            _layer.draw_window(0, 16, 30, 4);
            _layer.commit();
            print(12, tabs_y, action(_plan[index].action).name, help, text_color::yellow);

            constexpr bn::string_view items[] = { "Move", "Remove" };
            menu_spec spec;
            spec.x = 20;
            spec.y = 7;
            spec.width = 9;
            spec.items = items;
            spec.count = 2;
            int choice = run_menu(_layer, spec, [this]{ _animate(); });

            if(choice == 1)
            {
                _plan.erase(_plan.begin() + index);
                _draw_bar(_plan, labels);
            }
            else if(choice == 0)
            {
                help.clear();
                _layer.draw_window(0, 16, 30, 4);
                _layer.commit();
                print(12, tabs_y, "Left/Right: move   A: done", help);

                bn::sprite_ptr arrow = bn::sprite_items::target_arrow.create_sprite(0, 0);
                arrow.set_bg_priority(0);
                int counter = 0;

                while(true)
                {
                    ++counter;
                    slot& s = _plan[index];
                    arrow.set_visible((counter / 4) % 2 == 0);
                    arrow.set_position(sx(bar_x * 8 + s.start * 16 + s.length * 8), sy(bar_y * 8 - 7));

                    if(counter > 1)
                    {
                        int step = bn::keypad::left_pressed() ? -1 : (bn::keypad::right_pressed() ? 1 : 0);

                        if(step && range_free(_plan, s.start + step, s.length, index))
                        {
                            s.start = int8_t(s.start + step);
                            _draw_bar(_plan, labels);
                        }
                        else if(bn::keypad::a_pressed() || bn::keypad::b_pressed())
                        {
                            break;
                        }
                    }

                    _animate();
                    bn::core::update();
                }

                sort_bar(_plan);
            }

            help.clear();
            _draw_tabs(tabs);
        }

        // ---------------------------------------------------------------------------------------------------------
        // Enemy planning
        // ---------------------------------------------------------------------------------------------------------

        void _plan_enemy(battler& b)
        {
            b.plan.clear();
            int position = 0;

            while(position < segments)
            {
                if(position > 0 && _random.get_int(100) < b.def->idle_chance)
                {
                    position += 1 + _random.get_int(2);
                    continue;
                }

                int total = 0;

                for(int index = 0; index < b.def->actions_count; ++index)
                {
                    if(position + b.def->actions[index].speed <= segments)
                    {
                        total += b.def->actions[index].weight;
                    }
                }

                if(total == 0)
                {
                    break;
                }

                int pick = _random.get_int(total);

                for(int index = 0; index < b.def->actions_count; ++index)
                {
                    const enemy_action& a = b.def->actions[index];

                    if(position + a.speed > segments)
                    {
                        continue;
                    }

                    if(pick < a.weight)
                    {
                        b.plan.push_back({ int8_t(index), int8_t(position), a.speed, 0 });
                        position += a.speed;
                        break;
                    }

                    pick -= a.weight;
                }
            }

            b.cover = compute_coverage(b.plan, b.carry_action, b.carry_reduction, [&b](const slot& s) {
                const enemy_action& a = b.def->actions[s.action];
                return a.reduction > 0 ? int(a.reduction) : -1;
            });
        }

        // ---------------------------------------------------------------------------------------------------------
        // Turn playback
        // ---------------------------------------------------------------------------------------------------------

        int _slot_at(const bar& b, int segment) const
        {
            for(int index = 0; index < b.size(); ++index)
            {
                if(segment >= b[index].start && segment <= b[index].end())
                {
                    return index;
                }
            }

            return -1;
        }

        void _note_level_ups(int action_id, int amount)
        {
            skill_level_up ups[2];
            int count = train_action(_hero, action_id, amount, ups);

            for(int index = 0; index < count; ++index)
            {
                if(! _level_ups.full())
                {
                    _level_ups.push_back(ups[index]);
                }

                _popup((_hero_x - _cam).integer(), 52, "Skill up!", text_color::yellow);
            }

            if(count)
            {
                _draw_status();
            }
        }

        // Applies every effect landing on the given segment. Returns true if the hero fled.
        bool _resolve_segment(int segment, const coverage& hero_cover)
        {
            bool fled = false;

            // Hero actions.
            int hero_slot = _slot_at(_plan, segment);

            if(hero_slot >= 0 && _plan[hero_slot].end() == segment)
            {
                const slot& s = _plan[hero_slot];
                const action_def& def = action(s.action);

                switch(def.effect)
                {

                case action_effect::attack:
                {
                    int target = s.target;

                    if(target < 0 || target >= _enemies_count || ! _enemies[target].alive)
                    {
                        target = _first_alive();
                    }

                    if(target >= 0)
                    {
                        battler& b = _enemies[target];
                        int reduction = b.cover.reduction[segment];
                        int damage = action_power(_hero, s.action);
                        damage = bn::max(1, damage * (88 + _random.get_int(25)) / 100);
                        damage = bn::max(1, damage * (100 - reduction) / 100);
                        b.hp -= damage;

                        bn::sprite_ptr fx = bn::sprite_items::fx_slash.create_sprite(
                                    sx(_enemy_screen_x(b)), sy(b.y - 28));
                        fx.set_bg_priority(1);
                        _effects.push_back({ fx, &bn::sprite_items::fx_slash, 0 });
                        _popup(_enemy_screen_x(b), b.y - 54, bn::to_string<8>(damage),
                               reduction ? text_color::blue : text_color::white);
                        _enemy_flash[target] = 10;
                        bool killed = b.hp <= 0;

                        if(killed)
                        {
                            b.hp = 0;
                            b.alive = false;
                            b.dying = 16;
                        }

                        _note_level_ups(s.action, killed ? 3 : 2);
                    }

                    break;
                }

                case action_effect::heal_hp:
                {
                    --_hero.potions;
                    int amount = bn::min(int(def.power), _hero.max_hp - _hero.hp);
                    _hero.hp += amount;
                    _popup((_hero_x - _cam).integer(), 70, bn::to_string<8>(amount), text_color::green);
                    _draw_status();
                    break;
                }

                case action_effect::heal_mp:
                {
                    --_hero.ethers;
                    int amount = bn::min(int(def.power), _hero.max_mp - _hero.mp);
                    _hero.mp += amount;
                    _popup((_hero_x - _cam).integer(), 70, bn::to_string<8>(amount), text_color::blue);
                    _draw_status();
                    break;
                }

                case action_effect::flee:
                    if(_boss_fight())
                    {
                        _popup((_hero_x - _cam).integer(), 60, "No escape!", text_color::red);
                    }
                    else
                    {
                        fled = true;
                        _note_level_ups(s.action, 3);
                    }

                    break;

                default:
                    break;
                }
            }

            // Enemy actions (simultaneous with the hero's).
            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(! b.alive && b.dying == 0)
                {
                    continue;
                }

                // An enemy killed on this very segment still lands its blow (simultaneous hits).
                int enemy_slot = _slot_at(b.plan, segment);

                if(enemy_slot < 0 || b.plan[enemy_slot].end() != segment)
                {
                    continue;
                }

                if(! b.alive && b.dying < 16)
                {
                    continue;
                }

                const enemy_action& a = b.def->actions[b.plan[enemy_slot].action];

                if(a.power <= 0)
                {
                    continue;
                }

                int reduction = hero_cover.reduction[segment];
                int damage = bn::max(1, a.power * (88 + _random.get_int(25)) / 100);
                damage = reduction >= 100 ? 0 : bn::max(1, damage * (100 - reduction) / 100);
                _hero.hp = bn::max(0, _hero.hp - damage);
                _shake = 12;
                _hero_blink = 12;

                bn::sprite_ptr fx = bn::sprite_items::fx_burst.create_sprite(
                            sx((_hero_x - _cam).integer() + 10), sy(_hero_y.integer() - 34));
                fx.set_bg_priority(1);
                _effects.push_back({ fx, &bn::sprite_items::fx_burst, 0 });

                if(reduction > 0)
                {
                    _popup((_hero_x - _cam).integer(), 64, bn::to_string<8>(damage), text_color::blue);
                    _popup((_hero_x - _cam).integer() + 24, 84, "Guard!", text_color::blue, true);
                    int source = hero_cover.source[segment];

                    if(source >= 0)
                    {
                        _note_level_ups(_plan[source].action, 3);
                    }
                    else if(_hero_carry_action >= 0)
                    {
                        _note_level_ups(_hero_carry_action, 3);
                    }
                }
                else
                {
                    _popup((_hero_x - _cam).integer(), 64, bn::to_string<8>(damage), text_color::red);
                }

                _draw_status();
            }

            return fled && _hero.hp > 0;
        }

        struct effect
        {
            bn::sprite_ptr sprite;
            const bn::sprite_item* item;
            int frames;
        };

        bn::vector<effect, 6> _effects;
        int _enemy_flash[max_enemies] = {};
        bn::vector<bn::sprite_ptr, 6> _enemy_labels[max_enemies];
        int _enemy_label_frames[max_enemies] = {};

        void _update_effects()
        {
            for(int index = 0; index < _effects.size(); )
            {
                effect& e = _effects[index];
                ++e.frames;

                if(e.frames >= 12)
                {
                    _effects.erase(_effects.begin() + index);
                }
                else
                {
                    e.sprite.set_tiles(e.item->tiles_item(), e.frames / 3);
                    ++index;
                }
            }

            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(_enemy_label_frames[index] > 0 && --_enemy_label_frames[index] == 0)
                {
                    _enemy_labels[index].clear();
                }

                if(_enemy_flash[index] > 0 && b.sprite && b.dying == 0)
                {
                    --_enemy_flash[index];
                    b.sprite->set_visible(_enemy_flash[index] % 4 < 2);
                    b.ox = _enemy_flash[index] ? (_enemy_flash[index] % 2 ? 2 : -2) : 0;
                }
            }
        }

        // Hero pose and position for the current frame of the turn.
        void _animate_hero(int segment, int frame_in_segment)
        {
            int index = _slot_at(_plan, segment);
            bn::fixed target_x = hero_home_x;
            bn::fixed target_y = hero_home_y;
            int pose = -1;
            bool flip = false;

            if(index >= 0)
            {
                const slot& s = _plan[index];
                const action_def& def = action(s.action);
                int frames_left = (s.end() - segment) * frames_per_segment + (frames_per_segment - frame_in_segment);

                switch(def.effect)
                {

                case action_effect::attack:
                {
                    int target = s.target;

                    if(target < 0 || target >= _enemies_count || ! _enemies[target].alive)
                    {
                        target = _first_alive();
                    }

                    if(target >= 0)
                    {
                        target_x = _enemies[target].x - 26;
                        target_y = _enemies[target].y + 14;
                    }

                    bool arrived = bn::abs(_hero_x - target_x) < 3 && bn::abs(_hero_y - target_y) < 3;

                    if(segment == s.end())
                    {
                        pose = s.action == act_kick ? pose_kick : pose_punch;
                    }
                    else if(arrived || frames_left <= frames_per_segment + 4)
                    {
                        pose = pose_windup;
                    }
                    else
                    {
                        pose = (_counter / 4) % 2 ? pose_run1 : pose_run0;
                    }

                    break;
                }

                case action_effect::defend:
                    pose = s.action == act_dodge ? (segment == s.end() ? pose_dodge : pose_idle0) : pose_block;

                    if(s.action == act_dodge && segment == s.end())
                    {
                        target_x = hero_home_x - 14;
                    }

                    break;

                case action_effect::flee:
                    pose = (_counter / 4) % 2 ? pose_run1 : pose_run0;
                    flip = true;
                    target_x = hero_home_x - 40 + (frames_left / 3);
                    break;

                default:
                    pose = pose_item;
                    break;
                }
            }

            _hero_idle = pose < 0;

            if(pose >= 0)
            {
                _hero_pose = pose;
            }

            _hero_sprite.set_horizontal_flip(flip);
            bool returning = (target_x == hero_home_x && target_y == hero_home_y);
            bn::fixed speed = returning ? bn::fixed(5) : bn::fixed(7);
            _hero_x = approach(_hero_x, target_x, speed);
            _hero_y = approach(_hero_y, target_y, speed * bn::fixed(0.5));

            // Perspective: smaller when farther from the camera.
            bn::fixed depth = (hero_home_y - _hero_y) / 64;

            if(depth > 0)
            {
                _hero_sprite.set_scale(1 - depth * bn::fixed(0.6));
            }
            else if(_hero_sprite.affine_mat())
            {
                _hero_sprite.remove_affine_mat();
            }

            // Camera follows the hero toward the enemies.
            _cam = approach(_cam, (_hero_x - hero_home_x) / 2, 3);
        }

        void _animate_enemies(int segment, int frame_in_segment)
        {
            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(! b.alive || ! b.sprite)
                {
                    continue;
                }

                int slot_index = _slot_at(b.plan, segment);
                bn::fixed target_ox = 0;
                bn::fixed target_oy = 0;

                if(slot_index >= 0)
                {
                    const slot& s = b.plan[slot_index];
                    const enemy_action& a = b.def->actions[s.action];

                    // Show the action's name under the enemy when it starts.
                    if(segment == s.start && frame_in_segment == 0 && a.power + a.reduction > 0)
                    {
                        _enemy_labels[index].clear();
                        print_small(_enemy_screen_x(b) - _small_width(a.name) / 2, b.y + 2, a.name,
                                    _enemy_labels[index], a.power > 0 ? text_color::red : text_color::blue);
                        _enemy_label_frames[index] = 30;
                    }

                    if(a.power > 0)
                    {
                        int frames_left = (s.end() - segment) * frames_per_segment +
                                (frames_per_segment - frame_in_segment);

                        if(frames_left <= frames_per_segment + 6)
                        {
                            // Leap at the hero for the final moment of the attack.
                            target_ox = (bn::fixed(hero_home_x) - b.x) * bn::fixed(0.4);
                            target_oy = (bn::fixed(hero_home_y) - b.y) * bn::fixed(0.4);
                        }
                    }
                }

                if(_enemy_flash[index] == 0)
                {
                    b.ox = approach(b.ox, target_ox, 8);
                }

                b.oy = approach(b.oy, target_oy, 4);
            }
        }

        // Plays a turn in real time. Returns true (and the next scene) if the battle ended.
        bool _play_turn(scene_type& next)
        {
            for(int index = 0; index < _enemies_count; ++index)
            {
                if(_enemies[index].alive)
                {
                    _plan_enemy(_enemies[index]);
                }
                else
                {
                    _enemies[index].plan.clear();
                }
            }

            coverage hero_cover = compute_coverage(_plan, _hero_carry_action, 0, [this](const slot& s) {
                const action_def& def = action(s.action);
                return def.effect == action_effect::defend ? action_reduction(_hero, s.action) : -1;
            });

            // Hero carry-over: a chain can only continue if it's still active on the first segment this turn.
            text_sprites labels;
            _layer.clear_rect(0, 16, 30, 4);
            _layer.draw_window(0, 13, 30, 4);
            _draw_bar(_plan, labels);

            bn::sprite_ptr playhead = bn::sprite_items::target_arrow.create_sprite(0, 0);
            playhead.set_bg_priority(0);
            bool fled = false;
            bool ended = false;

            for(int segment = 0; segment < segments && ! ended; ++segment)
            {
                for(int frame = 0; frame < frames_per_segment; ++frame)
                {
                    if(frame == 0 && _resolve_segment(segment, hero_cover))
                    {
                        fled = true;
                    }

                    playhead.set_position(sx(bar_x * 8 + segment * 16 + frame * 16 / frames_per_segment + 2),
                                          sy(bar_y * 8 - 7));
                    _animate_hero(segment, frame);
                    _animate_enemies(segment, frame);
                    _update_effects();

                    _frame();
                }

                if(fled || _hero.hp <= 0 || _alive_enemies() == 0)
                {
                    ended = true;
                }
            }

            _hero_carry_action = hero_cover.carry_action;

            for(int index = 0; index < _enemies_count; ++index)
            {
                _enemies[index].carry_action = _enemies[index].cover.carry_action;
                _enemies[index].carry_reduction = _enemies[index].cover.carry_reduction;
            }

            playhead.set_visible(false);

            // Let effects finish and everyone return to their places.
            for(int frame = 0; frame < 16; ++frame)
            {
                _animate_hero(segments, 0);
                _animate_enemies(segments, 0);
                _update_effects();
                _frame();
            }

            _hero_sprite.set_horizontal_flip(false);

            for(int index = 0; index < _enemies_count; ++index)
            {
                _enemy_labels[index].clear();
                _enemy_label_frames[index] = 0;
            }

            labels.clear();
            _layer.clear_rect(0, 13, 30, 7);
            _layer.commit();

            if(_hero.hp <= 0)
            {
                next = _defeat();
                return true;
            }

            if(fled)
            {
                _message("Kaito got away!", 30);
                _announce_level_ups();
                _session.battle_fled = true;
                fade_out(16);
                next = scene_type::world;
                return true;
            }

            if(_alive_enemies() == 0)
            {
                next = _victory();
                return true;
            }

            return false;
        }

        void _announce_level_ups()
        {
            for(const skill_level_up& up : _level_ups)
            {
                if(up.level == 1)
                {
                    _message(bn::format<48>("New skill: {}!", skill(up.skill).name), 70);
                }
                else
                {
                    _message(bn::format<48>("{} is now Lv {}!", skill(up.skill).name, up.level), 70);
                }
            }

            if(! _level_ups.empty())
            {
                for(int id = 0; id < actions_count; ++id)
                {
                    if(! _known_before[id] && action_known(_hero, id))
                    {
                        _message(bn::format<48>("New action: {}!", action(id).name), 70);
                        _known_before[id] = true;
                    }
                }
            }

            _level_ups.clear();
            _clear_message();
        }

        // ---------------------------------------------------------------------------------------------------------
        // Battle end
        // ---------------------------------------------------------------------------------------------------------

        scene_type _victory()
        {
            int gold = 0;
            bool boss = false;

            for(int index = 0; index < _enemies_count; ++index)
            {
                gold += _enemies[index].def->gold;
                boss |= _enemies[index].def->boss;
            }

            _hero_idle = false;
            _hero_pose = pose_victory;
            _pan_to(-20, 20);
            _message("Victory!", 50);
            _message(bn::format<48>("Found {} gold.", gold), 60);
            _hero.gold += gold;
            _announce_level_ups();
            _session.battle_won = true;

            if(boss)
            {
                _session.state.flags |= flag::golem_defeated;
                _boss_epilogue();
            }

            fade_out(20);
            return scene_type::world;
        }

        void _boss_epilogue()
        {
            constexpr bn::string_view pages[] = {
                "Wonderful, Kaito! The golem has\nreturned to its slumber.",
                "But this is only the beginning of\nyour story in Elnora...",
                "(Thanks for playing this demo!\nSave at a crystal to keep going.)",
            };

            _status_text.clear();
            _layer.clear();
            _layer.commit();

            for(const bn::string_view& page : pages)
            {
                dialog_spec spec;
                spec.pages = &page;
                spec.count = 1;
                spec.portrait = &bn::sprite_items::portrait_goddess;
                spec.speaker = "Lumina";
                show_dialog(_layer, spec, [this]{ _animate(); });
            }

            _draw_status();
        }

        scene_type _defeat()
        {
            _hero_idle = false;
            _hero_pose = pose_hurt;

            for(int step = 0; step < 20; ++step)
            {
                _hero_y = hero_home_y + step / 4;
                _hero_sprite.set_vertical_scale(1 - bn::fixed(step) / 60);
                _frame();
            }

            _message("Kaito has fallen...", 90);
            fade_out(40);
            return scene_type::game_over;
        }
    };
}

scene_type battle_scene(session& session)
{
    battle current(session);
    return current.run();
}

}
