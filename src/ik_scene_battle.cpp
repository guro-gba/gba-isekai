// Golden Sun style battles: the camera looks over Kaito's shoulder at the enemies standing on the far side of an
// elliptical arena. Kaito dashes in to strike, casts from his spot, and the camera swings toward the action.

#include "bn_bg_palettes.h"
#include "bn_format.h"
#include "bn_keypad.h"
#include "bn_math.h"
#include "bn_random.h"
#include "bn_regular_bg_ptr.h"
#include "bn_sprite_ptr.h"
#include "bn_vector.h"

#include "bn_regular_bg_items_battle_forest.h"
#include "bn_regular_bg_items_battle_meadow.h"
#include "bn_sprite_items_fx_burst.h"
#include "bn_sprite_items_fx_heal.h"
#include "bn_sprite_items_fx_slash.h"
#include "bn_sprite_items_hero_battle.h"
#include "bn_sprite_items_portrait_goddess.h"
#include "bn_sprite_items_target_arrow.h"

#include "ik_battle_data.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    constexpr int max_enemies = 3;

    // Screen positions (feet) with the camera centered.
    constexpr int hero_home_x = 52;
    constexpr int hero_home_y = 128;
    constexpr int bg_y = 28;

    // Hero battle sprite frames (see HERO_POSES in tools/pixelart.py).
    enum hero_pose
    {
        pose_idle0,
        pose_idle1,
        pose_run0,
        pose_run1,
        pose_windup,
        pose_slash,
        pose_cast,
        pose_hurt,
        pose_victory,
    };

    struct battler
    {
        const enemy_def* def = nullptr;
        int hp = 0;
        int x = 0;              // Feet position (screen space, camera at 0).
        int y = 0;
        bn::fixed ox;           // Animation offsets.
        bn::fixed oy;
        int turns = 0;
        bool alive = false;
        bool charging = false;
        bn::optional<bn::sprite_ptr> sprite;
    };

    struct popup
    {
        bn::vector<bn::sprite_ptr, 4> sprites;
        int frames = 0;
    };

    enum class action_type
    {
        attack,
        skill,
        item,
        run,
    };

    struct hero_action
    {
        action_type type = action_type::attack;
        int index = 0;
        int target = 0;
    };

    bn::fixed lerp(bn::fixed a, bn::fixed b, int step, int steps)
    {
        return a + (b - a) * step / steps;
    }

    // Ease in-out over [0, steps].
    int ease(int step, int steps)
    {
        int t = step * 256 / steps;
        int eased = t < 128 ? (2 * t * t) / 256 : 256 - (2 * (256 - t) * (256 - t)) / 256;
        return eased;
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

            for(int slot : f.enemies)
            {
                count += slot >= 0;
            }

            constexpr int positions[3][3][2] = {
                { { 134, 98 }, { 0, 0 }, { 0, 0 } },
                { { 126, 90 }, { 186, 96 }, { 0, 0 } },
                { { 110, 88 }, { 160, 98 }, { 208, 88 } },
            };
            int position = 0;

            for(int slot : f.enemies)
            {
                if(slot < 0)
                {
                    continue;
                }

                battler& b = _enemies[position];
                b.def = &enemy(slot);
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

            // Intro: the camera sweeps in from the enemies' side.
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

            while(true)
            {
                hero_action action;

                if(! _choose_action(action))
                {
                    continue;
                }

                if(action.type == action_type::run)
                {
                    if(_try_run())
                    {
                        _session.battle_fled = true;
                        fade_out(16);
                        return scene_type::world;
                    }
                }

                // Turn order by speed (with a bit of randomness).
                int order[max_enemies + 1];
                int speeds[max_enemies + 1];
                int actors = 0;
                order[actors] = -1;
                speeds[actors] = _hero.spd + _random.get_int(_hero.spd / 2 + 2);
                ++actors;

                for(int index = 0; index < _enemies_count; ++index)
                {
                    if(_enemies[index].alive)
                    {
                        order[actors] = index;
                        speeds[actors] = _enemies[index].def->spd +
                                _random.get_int(_enemies[index].def->spd / 2 + 2);
                        ++actors;
                    }
                }

                for(int i = 1; i < actors; ++i)
                {
                    for(int j = i; j > 0 && speeds[j] > speeds[j - 1]; --j)
                    {
                        bn::swap(order[j], order[j - 1]);
                        bn::swap(speeds[j], speeds[j - 1]);
                    }
                }

                for(int index = 0; index < actors; ++index)
                {
                    int actor = order[index];

                    if(actor < 0)
                    {
                        if(action.type != action_type::run)
                        {
                            _hero_act(action);
                        }
                    }
                    else if(_enemies[actor].alive)
                    {
                        _enemy_act(_enemies[actor]);
                    }

                    if(_hero.hp <= 0)
                    {
                        return _defeat();
                    }

                    if(_alive_enemies() == 0)
                    {
                        return _victory();
                    }
                }

                _clear_message();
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
        bn::vector<popup, 4> _popups;
        bn::fixed _cam;
        bn::fixed _hero_x = hero_home_x;
        bn::fixed _hero_y = hero_home_y;
        int _hero_pose = pose_idle0;
        bool _hero_idle = true;
        int _counter = 0;
        int _shake = 0;
        int _last_command = 0;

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
        }

        void _animate()
        {
            ++_counter;

            for(int index = 0; index < _enemies_count; ++index)
            {
                battler& b = _enemies[index];

                if(b.alive && b.sprite)
                {
                    int frame = ((_counter + index * 7) / 14) % 4;
                    b.sprite->set_tiles(b.def->battle_sprite->tiles_item(), frame == 3 ? 1 : frame);
                }
            }

            if(_hero_idle)
            {
                _hero_pose = (_counter / 24) % 2 ? pose_idle1 : pose_idle0;
            }

            for(int index = 0; index < _popups.size(); )
            {
                popup& p = _popups[index];
                ++p.frames;

                if(p.frames < 12)
                {
                    for(bn::sprite_ptr& sprite : p.sprites)
                    {
                        sprite.set_y(sprite.y() - 1);
                    }
                }

                if(p.frames > 45)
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

        // Used as the per-frame callback of menus (they call bn::core::update themselves).
        void _frame_no_update()
        {
            _animate();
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

        void _set_pose(int pose)
        {
            _hero_idle = false;
            _hero_pose = pose;
            _apply_view();
        }

        void _set_idle()
        {
            _hero_idle = true;
            _hero_sprite.set_horizontal_flip(false);
        }

        // Camera position that frames the given enemy between the hero and the target.
        bn::fixed _cam_for(const battler& b) const
        {
            return bn::clamp(bn::fixed(b.x - 150) / 2 + 16, bn::fixed(-24), bn::fixed(56));
        }

        // ---------------------------------------------------------------------------------------------------------
        // UI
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

        // Compact Golden Sun style status panel in the top right corner.
        void _draw_status()
        {
            _status_text.clear();
            _layer.draw_window(17, 0, 13, 5);
            print_small(144, 8, "KAITO", _status_text, text_color::pink);
            print_small_right(232, 8, bn::format<12>("Lv {}", _hero.level), _status_text, text_color::yellow);
            print_small(144, 16, "HP", _status_text);
            print_small(144, 24, "MP", _status_text);
            text_color hp_color = _hero.hp * 4 <= _hero.max_hp ? text_color::red : text_color::white;
            print_small_right(232, 16, bn::format<16>("{}/{}", _hero.hp, _hero.max_hp), _status_text, hp_color);
            print_small_right(232, 24, bn::format<16>("{}/{}", _hero.mp, _hero.max_mp), _status_text);
            _layer.draw_bar(20, 2, 4, _hero.hp, _hero.max_hp, bar_kind::hp);
            _layer.draw_bar(20, 3, 4, _hero.mp, _hero.max_mp, bar_kind::mp);
            _layer.commit();
        }

        void _popup(int x, int y, const bn::string_view& text, text_color color)
        {
            if(_popups.full())
            {
                _popups.erase(_popups.begin());
            }

            popup p;
            print_centered(x, y, text, p.sprites, color);
            _popups.push_back(bn::move(p));
        }

        int _enemy_screen_x(const battler& b) const
        {
            return (b.x - _cam).integer();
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

            return 0;
        }

        int _vary(int value)
        {
            // +- 12% random variance.
            return bn::max(1, value * (88 + _random.get_int(25)) / 100);
        }

        // ---------------------------------------------------------------------------------------------------------
        // Player input
        // ---------------------------------------------------------------------------------------------------------

        // 2x2 command grid in the bottom right corner.
        int _command_grid()
        {
            constexpr bn::string_view commands[] = { "Attack", "Skill", "Item", "Run" };
            constexpr int window_x = 16;
            constexpr int window_y = 14;
            _clear_message();
            _layer.draw_window(window_x, window_y, 14, 6);
            _layer.commit();

            text_sprites texts;

            for(int index = 0; index < 4; ++index)
            {
                print(window_x * 8 + 18 + (index % 2) * 56, window_y * 8 + 8 + (index / 2) * 16, commands[index],
                      texts);
            }

            bn::sprite_ptr cursor = detail::create_cursor();
            int selected = _last_command;
            int counter = 0;

            while(true)
            {
                if(counter > 0)
                {
                    if(bn::keypad::left_pressed() || bn::keypad::right_pressed())
                    {
                        selected ^= 1;
                    }
                    else if(bn::keypad::up_pressed() || bn::keypad::down_pressed())
                    {
                        selected ^= 2;
                    }
                    else if(bn::keypad::a_pressed())
                    {
                        break;
                    }
                }

                ++counter;
                int bob = (counter / 8) % 2;
                cursor.set_position(sx(window_x * 8 + 8 + (selected % 2) * 56 + bob),
                                    sy(window_y * 8 + 12 + (selected / 2) * 16));
                _frame_no_update();
                bn::core::update();
            }

            _layer.clear_rect(window_x, window_y, 14, 6);
            _layer.commit();
            _last_command = selected;
            return selected;
        }

        bool _choose_action(hero_action& action)
        {
            int command = _command_grid();

            if(command == 0)
            {
                int target = _choose_target();

                if(target < 0)
                {
                    return false;
                }

                action.type = action_type::attack;
                action.target = target;
                return true;
            }

            if(command == 1)
            {
                return _choose_skill(action);
            }

            if(command == 2)
            {
                return _choose_item(action);
            }

            action.type = action_type::run;
            return true;
        }

        int _choose_target()
        {
            _clear_message();
            int target = _first_alive();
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
                    print(12, 136, _enemies[target].def->name, name, text_color::yellow);
                    print_right(228, 136, bn::format<16>("HP {}", _enemies[target].hp), name);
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
                        _clear_message();
                        return target;
                    }
                    else if(bn::keypad::b_pressed())
                    {
                        _clear_message();
                        return -1;
                    }
                }

                _frame_no_update();
                bn::core::update();
            }
        }

        bool _choose_skill(hero_action& action)
        {
            bn::string<24> labels[skills_count];
            bn::string_view items[skills_count];
            int skill_ids[skills_count];
            int count = 0;
            uint32_t disabled = 0;

            for(int index = 0; index < skills_count; ++index)
            {
                const skill_def& def = skill(index);

                if(def.level <= _hero.level)
                {
                    labels[count] = bn::format<24>("{} {}", def.name, def.mp);
                    items[count] = labels[count];
                    skill_ids[count] = index;

                    if(def.mp > _hero.mp || (def.heal && _hero.hp >= _hero.max_hp))
                    {
                        disabled |= 1u << count;
                    }

                    ++count;
                }
            }

            text_sprites header;
            _layer.draw_window(0, 16, 30, 4);
            _layer.commit();
            print(12, 136, "Skill (MP cost)", header, text_color::pink);
            print_right(228, 136, bn::format<16>("MP {}", _hero.mp), header, text_color::blue);

            menu_spec spec;
            spec.x = 13;
            spec.y = 16 - (count * 2 + 2);
            spec.width = 17;
            spec.items = items;
            spec.count = count;
            spec.disabled_mask = disabled;
            int choice = run_menu(_layer, spec, [this]{ _frame_no_update(); });
            header.clear();
            _clear_message();

            if(choice < 0)
            {
                return false;
            }

            const skill_def& def = skill(skill_ids[choice]);
            action.type = action_type::skill;
            action.index = skill_ids[choice];
            action.target = 0;

            if(! def.heal && ! def.all_targets)
            {
                int target = _choose_target();

                if(target < 0)
                {
                    return false;
                }

                action.target = target;
            }

            return true;
        }

        bool _choose_item(hero_action& action)
        {
            bn::string<24> potion = bn::format<24>("Potion x{}", _hero.potions);
            bn::string<24> ether = bn::format<24>("Ether  x{}", _hero.ethers);
            bn::string_view items[] = { potion, ether };
            menu_spec spec;
            spec.x = 18;
            spec.y = 14;
            spec.width = 12;
            spec.items = items;
            spec.count = 2;
            spec.disabled_mask = (_hero.potions && _hero.hp < _hero.max_hp ? 0 : 1) |
                    (_hero.ethers && _hero.mp < _hero.max_mp ? 0 : 2);
            int choice = run_menu(_layer, spec, [this]{ _frame_no_update(); });

            if(choice < 0)
            {
                return false;
            }

            action.type = action_type::item;
            action.index = choice;
            return true;
        }

        // ---------------------------------------------------------------------------------------------------------
        // Hero actions
        // ---------------------------------------------------------------------------------------------------------

        bool _try_run()
        {
            for(int index = 0; index < _enemies_count; ++index)
            {
                if(_enemies[index].alive && _enemies[index].def->boss)
                {
                    _message("There's no escape from this fight!");
                    return false;
                }
            }

            int enemy_speed = 0;

            for(int index = 0; index < _enemies_count; ++index)
            {
                if(_enemies[index].alive)
                {
                    enemy_speed = bn::max(enemy_speed, _enemies[index].def->spd);
                }
            }

            int chance = bn::clamp(55 + (_hero.spd - enemy_speed) * 6, 20, 95);

            if(_random.get_int(100) < chance)
            {
                _message("Kaito ran away!", 20);

                // Turn around and dash off screen.
                _hero_sprite.set_horizontal_flip(true);

                for(int step = 0; step < 16; ++step)
                {
                    _set_pose(step / 4 % 2 ? pose_run1 : pose_run0);
                    _hero_x -= 4;
                    _hero_y += 1;
                    _frame();
                }

                return true;
            }

            _message("Couldn't get away!");
            return false;
        }

        void _play_fx(const bn::sprite_item& item, int x, int y, int frames_per_step = 3)
        {
            bn::sprite_ptr fx = item.create_sprite(sx(x), sy(y));
            fx.set_bg_priority(1);
            fx.set_z_order(-200);

            for(int step = 0; step < 4; ++step)
            {
                fx.set_tiles(item.tiles_item(), step);
                _wait(frames_per_step);
            }
        }

        void _hit_enemy(int target, int damage, bool magic)
        {
            battler& b = _enemies[target];
            _play_fx(magic ? bn::sprite_items::fx_burst : bn::sprite_items::fx_slash, _enemy_screen_x(b), b.y - 28);

            b.hp -= damage;
            _popup(_enemy_screen_x(b), b.y - 52, bn::to_string<12>(damage), text_color::white);

            for(int blink = 0; blink < 12; ++blink)
            {
                b.sprite->set_visible(blink % 4 < 2);
                b.ox = blink % 2 ? 2 : -2;
                _frame();
            }

            b.sprite->set_visible(true);
            b.ox = 0;

            if(b.hp <= 0)
            {
                b.hp = 0;
                b.alive = false;

                // Squash and vanish.
                for(int step = 1; step <= 16; ++step)
                {
                    b.sprite->set_vertical_scale(bn::fixed(16 - step + 1) / 16);
                    b.sprite->set_horizontal_scale(1 + bn::fixed(step) / 32);
                    b.sprite->set_visible(step % 2 == 0);
                    _frame();
                }

                b.sprite.reset();
                _message(bn::format<48>("{} was defeated!", b.def->name), 30);
            }
        }

        // Dash to the target, slash, and run back.
        void _melee(int target, int damage, bool critical)
        {
            battler& b = _enemies[target];
            bn::fixed target_x = b.x - 26;
            bn::fixed target_y = b.y + 14;
            bn::fixed cam_target = _cam_for(b);
            constexpr int run_frames = 16;

            for(int step = 1; step <= run_frames; ++step)
            {
                int e = ease(step, run_frames);
                _hero_x = lerp(hero_home_x, target_x, e, 256);
                _hero_y = lerp(hero_home_y, target_y, e, 256);
                _cam = lerp(0, cam_target, e, 256);
                _hero_sprite.set_scale(lerp(1, bn::fixed(0.8), e, 256));
                _set_pose(step / 4 % 2 ? pose_run1 : pose_run0);
                _frame();
            }

            _set_pose(pose_windup);
            _wait(8);

            if(critical)
            {
                set_fade(bn::color(31, 31, 31), 2, 4);
                _wait(2);
                clear_fade();
            }

            _set_pose(pose_slash);
            _hit_enemy(target, damage, false);
            _wait(6);

            _hero_sprite.set_horizontal_flip(true);

            for(int step = 1; step <= run_frames; ++step)
            {
                int e = ease(step, run_frames);
                _hero_x = lerp(target_x, hero_home_x, e, 256);
                _hero_y = lerp(target_y, hero_home_y, e, 256);
                _cam = lerp(cam_target, 0, e, 256);
                _hero_sprite.set_scale(lerp(bn::fixed(0.8), 1, e, 256));
                _set_pose(step / 4 % 2 ? pose_run1 : pose_run0);
                _frame();
            }

            _hero_sprite.remove_affine_mat();
            _hero_x = hero_home_x;
            _hero_y = hero_home_y;
            _cam = 0;
            _set_idle();
        }

        void _cast_glow()
        {
            _set_pose(pose_cast);

            for(int step = 0; step < 3; ++step)
            {
                _play_fx(bn::sprite_items::fx_heal, (_hero_x + 10).integer(), (_hero_y - 52).integer(), 3);
            }
        }

        void _heal_hero(int amount, bool mp)
        {
            _play_fx(bn::sprite_items::fx_heal, _hero_x.integer(), (_hero_y - 30).integer(), 5);

            if(mp)
            {
                _hero.mp += amount;
                _popup(_hero_x.integer(), 70, bn::to_string<12>(amount), text_color::blue);
            }
            else
            {
                _hero.hp += amount;
                _popup(_hero_x.integer(), 70, bn::to_string<12>(amount), text_color::green);
            }

            _draw_status();
        }

        void _hero_act(const hero_action& action)
        {
            switch(action.type)
            {

            case action_type::attack:
            {
                int target = _enemies[action.target].alive ? action.target : _first_alive();
                battler& b = _enemies[target];
                _message("Kaito attacks!", 12);

                int damage = _vary(bn::max(1, _hero.atk - b.def->def / 2));
                bool critical = _random.get_int(12) == 0;

                if(critical)
                {
                    damage = damage * 3 / 2;
                    _message("Critical hit!", 12);
                }

                _melee(target, damage, critical);
                break;
            }

            case action_type::skill:
            {
                const skill_def& def = skill(action.index);
                _hero.mp -= def.mp;
                _draw_status();
                _message(bn::format<48>("Kaito casts {}!", def.name), 16);

                if(def.heal)
                {
                    _cast_glow();
                    int amount = bn::min(_vary(_hero.mag * def.power / 100 + 8), _hero.max_hp - _hero.hp);
                    _heal_hero(amount, false);
                    _message(bn::format<48>("Kaito recovered {} HP!", amount), 30);
                }
                else if(def.all_targets)
                {
                    bool magic = def.magic;
                    _cast_glow();
                    _pan_to(24, 12);

                    if(def.name == "Starfall")
                    {
                        // Anime finisher flash.
                        for(int flash = 0; flash < 3; ++flash)
                        {
                            set_fade(bn::color(31, 28, 16), 3, 4);
                            _wait(2);
                            clear_fade();
                            _wait(2);
                        }
                    }

                    for(int index = 0; index < _enemies_count; ++index)
                    {
                        if(_enemies[index].alive)
                        {
                            battler& b = _enemies[index];
                            int stat = magic ? _hero.mag : _hero.atk;
                            int defense = magic ? b.def->def / 4 : b.def->def / 2;
                            int damage = _vary(bn::max(1, stat * def.power / 100 - defense));
                            _hit_enemy(index, damage, magic);
                        }
                    }

                    _pan_to(0, 12);
                }
                else
                {
                    int target = _enemies[action.target].alive ? action.target : _first_alive();
                    battler& b = _enemies[target];
                    _cast_glow();
                    _pan_to(_cam_for(b), 12);
                    int damage = _vary(bn::max(1, _hero.mag * def.power / 100 - b.def->def / 4));
                    _hit_enemy(target, damage, true);
                    _pan_to(0, 12);
                }

                _set_idle();
                break;
            }

            case action_type::item:
            {
                _set_pose(pose_cast);

                if(action.index == 0)
                {
                    --_hero.potions;
                    int amount = bn::min(40, _hero.max_hp - _hero.hp);
                    _message("Kaito drinks a Potion!", 20);
                    _heal_hero(amount, false);
                    _message(bn::format<48>("Kaito recovered {} HP!", amount), 30);
                }
                else
                {
                    --_hero.ethers;
                    int amount = bn::min(15, _hero.max_mp - _hero.mp);
                    _message("Kaito drinks an Ether!", 20);
                    _heal_hero(amount, true);
                    _message(bn::format<48>("Kaito recovered {} MP!", amount), 30);
                }

                _set_idle();
                break;
            }

            default:
                break;
            }
        }

        // ---------------------------------------------------------------------------------------------------------
        // Enemy actions
        // ---------------------------------------------------------------------------------------------------------

        // The enemy leaps toward the camera / hero and grows a bit (perspective), then returns.
        void _lunge_out(battler& b)
        {
            bn::fixed dx = (bn::fixed(hero_home_x) - b.x) * bn::fixed(0.45);
            bn::fixed dy = (bn::fixed(hero_home_y) - b.y) * bn::fixed(0.45);
            constexpr int frames = 10;

            for(int step = 1; step <= frames; ++step)
            {
                int e = ease(step, frames);
                b.ox = lerp(0, dx, e, 256);
                b.oy = lerp(0, dy, e, 256) - (step * (frames - step)) / 4;
                b.sprite->set_scale(lerp(1, bn::fixed(1.2), e, 256));
                _cam = lerp(0, -16, e, 256);
                _frame();
            }
        }

        void _lunge_back(battler& b)
        {
            bn::fixed sx0 = b.ox;
            bn::fixed sy0 = b.oy;
            constexpr int frames = 10;

            for(int step = 1; step <= frames; ++step)
            {
                int e = ease(step, frames);
                b.ox = lerp(sx0, 0, e, 256);
                b.oy = lerp(sy0, 0, e, 256);
                b.sprite->set_scale(lerp(bn::fixed(1.2), 1, e, 256));
                _cam = lerp(-16, 0, e, 256);
                _frame();
            }

            b.sprite->remove_affine_mat();
            b.ox = 0;
            b.oy = 0;
            _cam = 0;
        }

        void _hurt_hero(int damage)
        {
            if(_random.get_int(16) == 0)
            {
                // Quick sidestep.
                for(int step = 0; step < 6; ++step)
                {
                    _hero_x = hero_home_x - step * 2;
                    _frame();
                }

                _message("Kaito dodged the attack!", 24);
                _hero_x = hero_home_x;
                return;
            }

            _shake = 16;
            _hero.hp = bn::max(0, _hero.hp - damage);
            _popup(_hero_x.integer(), 70, bn::to_string<12>(damage), text_color::red);
            _draw_status();
            _set_pose(pose_hurt);

            for(int blink = 0; blink < 14; ++blink)
            {
                _hero_sprite.set_visible(blink % 4 < 2);
                _hero_x = hero_home_x - (blink < 7 ? blink : 14 - blink);
                _frame();
            }

            _hero_sprite.set_visible(true);
            _hero_x = hero_home_x;

            if(_hero.hp > 0)
            {
                _set_idle();
            }
        }

        void _enemy_act(battler& b)
        {
            ++b.turns;
            int physical = bn::max(1, b.def->atk - _hero.def / 2);

            if(b.charging)
            {
                b.charging = false;
                _message(bn::format<48>("{} unleashes {}!", b.def->name, b.def->special_name), 20);
                _lunge_out(b);
                _hurt_hero(_vary(physical * 9 / 5));
                _lunge_back(b);
                return;
            }

            bool special = false;

            switch(b.def->special)
            {

            case enemy_special::smash:
                special = b.turns % 3 == 0 || (! b.def->boss && _random.get_int(5) == 0);
                break;

            case enemy_special::none:
                break;

            default:
                special = _random.get_int(3) == 0;
                break;
            }

            if(! special)
            {
                _message(bn::format<48>("{} attacks!", b.def->name), 16);
                _lunge_out(b);
                _hurt_hero(_vary(physical));
                _lunge_back(b);
                return;
            }

            switch(b.def->special)
            {

            case enemy_special::smash:
                b.charging = true;
                _message(bn::format<48>("{} is gathering power!", b.def->name), 40);
                break;

            case enemy_special::fire:
            {
                _message(bn::format<48>("{} uses {}!", b.def->name, b.def->special_name), 20);
                _pan_to(-16, 10);
                _play_fx(bn::sprite_items::fx_burst, (_hero_x + 16).integer(), (_hero_y - 30).integer());
                _hurt_hero(_vary(bn::max(1, b.def->atk * 6 / 5 - _hero.def / 4)));
                _pan_to(0, 10);
                break;
            }

            case enemy_special::spores:
            {
                _message(bn::format<48>("{} releases {}!", b.def->name, b.def->special_name), 20);
                _pan_to(-16, 10);
                _play_fx(bn::sprite_items::fx_heal, (_hero_x + 16).integer(), (_hero_y - 30).integer(), 4);
                _hurt_hero(_vary(bn::max(1, physical * 2 / 3)));
                _pan_to(0, 10);

                if(_hero.hp > 0)
                {
                    int drained = bn::min(int(_hero.mp), 3);
                    _hero.mp -= drained;
                    _draw_status();

                    if(drained)
                    {
                        _message(bn::format<48>("Kaito feels drowsy... -{} MP", drained), 30);
                    }
                }

                break;
            }

            case enemy_special::multi:
            {
                _message(bn::format<48>("{} uses {}!", b.def->name, b.def->special_name), 16);

                for(int hit = 0; hit < 2 && _hero.hp > 0; ++hit)
                {
                    _lunge_out(b);
                    _hurt_hero(_vary(bn::max(1, physical * 2 / 3)));
                    _lunge_back(b);
                }

                break;
            }

            default:
                break;
            }
        }

        // ---------------------------------------------------------------------------------------------------------
        // Battle end
        // ---------------------------------------------------------------------------------------------------------

        scene_type _victory()
        {
            int exp = 0;
            int gold = 0;
            bool boss = false;

            for(int index = 0; index < _enemies_count; ++index)
            {
                exp += _enemies[index].def->exp;
                gold += _enemies[index].def->gold;
                boss |= _enemies[index].def->boss;
            }

            _set_pose(pose_victory);
            _pan_to(-20, 20);
            _message("Victory!", 50);
            _message(bn::format<48>("Gained {} EXP and {} gold.", exp, gold), 80);
            _hero.gold += gold;

            int old_level = _hero.level;
            level_up_result result = add_exp(_hero, exp);

            if(result.levels)
            {
                _draw_status();
                _play_fx(bn::sprite_items::fx_heal, _hero_x.integer(), (_hero_y - 30).integer(), 5);
                _message(bn::format<48>("Kaito reached level {}!", _hero.level), 80);
                _message(bn::format<48>("HP+{} MP+{} ATK+{} DEF+{}", result.hp, result.mp, result.atk,
                                        result.def), 90);

                for(int index = 0; index < skills_count; ++index)
                {
                    const skill_def& def = skill(index);

                    if(def.level > old_level && def.level <= _hero.level)
                    {
                        _message(bn::format<48>("Learned {}!", def.name), 80);
                    }
                }
            }

            _clear_message();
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

            // Hide the status panel while the goddess talks.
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
                show_dialog(_layer, spec, [this]{ _frame_no_update(); });
            }

            _draw_status();
        }

        scene_type _defeat()
        {
            _set_pose(pose_hurt);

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
