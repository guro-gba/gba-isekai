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
#include "bn_sprite_items_portrait_goddess.h"
#include "bn_sprite_items_portrait_hero.h"
#include "bn_sprite_items_target_arrow.h"

#include "ik_battle_data.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    constexpr int enemy_y = -24;
    constexpr int max_enemies = 3;

    struct battler
    {
        const enemy_def* def = nullptr;
        int hp = 0;
        int x = 0;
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

    class battle
    {

    public:
        explicit battle(session& session) :
            _session(session),
            _hero(session.state.hero),
            _bg(session.battle_forest ? bn::regular_bg_items::battle_forest.create_bg(8, 48) :
                                        bn::regular_bg_items::battle_meadow.create_bg(8, 48)),
            _portrait(bn::sprite_items::portrait_hero.create_sprite(sx(4 + 32), sy(160 - 32))),
            _layer(1)
        {
            _bg.set_priority(3);
            _portrait.set_bg_priority(0);
            _portrait.set_z_order(5);

            formation f = formation_for_symbol(session.battle_formation, _random.get_int(1024));
            int count = 0;

            for(int slot : f.enemies)
            {
                count += slot >= 0;
            }

            constexpr int positions[3][3] = { { -24, 0, 0 }, { -64, 16, 0 }, { -92, -28, 36 } };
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
                b.x = positions[count - 1][position];
                b.sprite = b.def->battle_sprite->create_sprite(b.x, enemy_y);
                b.sprite->set_bg_priority(2);
                ++position;
            }

            _enemies_count = count;
        }

        scene_type run()
        {
            bn::bg_palettes::set_transparent_color(bn::color(3, 2, 6));
            _draw_status();
            fade_in(16, bn::color(31, 31, 31));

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
                        speeds[actors] = _enemies[index].def->spd + _random.get_int(_enemies[index].def->spd / 2 + 2);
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
            }
        }

    private:
        session& _session;
        hero_stats& _hero;
        bn::regular_bg_ptr _bg;
        bn::sprite_ptr _portrait;
        window_layer _layer;
        battler _enemies[max_enemies];
        int _enemies_count = 0;
        bn::random _random;
        text_sprites _status_text;
        text_sprites _message_text;
        bn::vector<popup, 4> _popups;
        int _counter = 0;
        int _shake = 0;

        // ---------------------------------------------------------------------------------------------------------
        // Frame update and helpers
        // ---------------------------------------------------------------------------------------------------------

        void _frame()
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
                int offset = _shake == 0 ? 0 : ((_shake % 4) < 2 ? 3 : -3);
                _bg.set_position(8 + offset, 48);

                for(int index = 0; index < _enemies_count; ++index)
                {
                    if(_enemies[index].sprite)
                    {
                        _enemies[index].sprite->set_x(_enemies[index].x + offset);
                    }
                }
            }

            bn::core::update();
        }

        void _wait(int frames)
        {
            for(int index = 0; index < frames; ++index)
            {
                _frame();
            }
        }

        void _message(const bn::string_view& text, int frames = 50)
        {
            _message_text.clear();
            _layer.draw_window(0, 0, 30, 4);
            _layer.commit();
            print(12, 8, text, _message_text);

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
            _layer.clear_rect(0, 0, 30, 4);
            _layer.commit();
        }

        void _draw_status()
        {
            _status_text.clear();
            _layer.draw_window(0, 12, 30, 8);
            print(76, 102, "Kaito", _status_text, text_color::pink);
            print(124, 102, bn::format<12>("Lv {}", _hero.level), _status_text, text_color::yellow);
            print(76, 118, "HP", _status_text);
            print(76, 134, "MP", _status_text);
            text_color hp_color = _hero.hp * 4 <= _hero.max_hp ? text_color::red : text_color::white;
            print(172, 118, bn::format<16>("{}/{}", _hero.hp, _hero.max_hp), _status_text, hp_color);
            print(172, 134, bn::format<16>("{}/{}", _hero.mp, _hero.max_mp), _status_text);
            _layer.draw_bar(13, 16, 7, _hero.hp, _hero.max_hp, bar_kind::hp);
            _layer.draw_bar(13, 18, 7, _hero.mp, _hero.max_mp, bar_kind::mp);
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

        // Screen x (0..239) of an enemy center.
        int _enemy_screen_x(const battler& b) const
        {
            return b.x + 120;
        }

        // ---------------------------------------------------------------------------------------------------------
        // Player input
        // ---------------------------------------------------------------------------------------------------------

        bool _choose_action(hero_action& action)
        {
            _clear_message();

            constexpr bn::string_view commands[] = { "Attack", "Skill", "Item", "Run" };
            menu_spec spec;
            spec.x = 22;
            spec.y = 2;
            spec.width = 8;
            spec.items = commands;
            spec.count = 4;
            spec.cancelable = false;
            spec.initial = _last_command;
            int command = run_menu(_layer, spec, [this]{ _frame_no_update(); });
            _last_command = command;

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

        int _last_command = 0;

        void _frame_no_update()
        {
            // Animations during menus (run_menu calls bn::core::update itself).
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
        }

        int _choose_target()
        {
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
                    _layer.draw_window(0, 0, 30, 4);
                    _layer.commit();
                    print(12, 8, _enemies[target].def->name, name, text_color::yellow);
                    print_right(228, 8, bn::format<16>("HP {}", _enemies[target].hp), name);
                }

                ++counter;
                arrow.set_tiles(bn::sprite_items::target_arrow.tiles_item(), (counter / 10) % 2);
                arrow.set_position(_enemies[target].x, enemy_y - 34);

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

                    if(def.mp > _hero.mp)
                    {
                        disabled |= 1u << count;
                    }

                    ++count;
                }
            }

            text_sprites header;
            _layer.draw_window(0, 0, 30, 4);
            _layer.commit();
            print(12, 8, "Skill (MP cost)", header, text_color::pink);
            print_right(228, 8, bn::format<16>("MP {}", _hero.mp), header, text_color::blue);

            menu_spec spec;
            spec.x = 13;
            spec.y = 2;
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
            spec.y = 4;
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
                _message("Kaito ran away!", 40);
                return true;
            }

            _message("Couldn't get away!");
            return false;
        }

        void _play_fx(const bn::sprite_item& item, int x, int y, int frames_per_step = 3)
        {
            bn::sprite_ptr fx = item.create_sprite(x, y);
            fx.set_bg_priority(1);
            fx.set_z_order(-5);

            for(int step = 0; step < 4; ++step)
            {
                fx.set_tiles(item.tiles_item(), step);
                _wait(frames_per_step);
            }
        }

        void _hit_enemy(int target, int damage, bool magic)
        {
            battler& b = _enemies[target];
            _play_fx(magic ? bn::sprite_items::fx_burst : bn::sprite_items::fx_slash, b.x, enemy_y);

            b.hp -= damage;
            _popup(_enemy_screen_x(b), 40, bn::to_string<12>(damage), text_color::white);

            for(int blink = 0; blink < 12; ++blink)
            {
                b.sprite->set_visible(blink % 4 < 2);
                b.sprite->set_x(b.x + (blink % 2 ? 2 : -2));
                _frame();
            }

            b.sprite->set_visible(true);
            b.sprite->set_x(b.x);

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

        void _hero_act(const hero_action& action)
        {
            switch(action.type)
            {

            case action_type::attack:
            {
                int target = _enemies[action.target].alive ? action.target : _first_alive();
                battler& b = _enemies[target];
                _message("Kaito attacks!", 16);

                int damage = _vary(bn::max(1, _hero.atk - b.def->def / 2));
                bool critical = _random.get_int(12) == 0;

                if(critical)
                {
                    damage = damage * 3 / 2;
                    set_fade(bn::color(31, 31, 31), 2, 4);
                    _wait(2);
                    clear_fade();
                    _message("Critical hit!", 16);
                }

                _hit_enemy(target, damage, false);
                break;
            }

            case action_type::skill:
            {
                const skill_def& def = skill(action.index);
                _hero.mp -= def.mp;
                _draw_status();
                _message(bn::format<48>("Kaito casts {}!", def.name), 24);

                if(def.heal)
                {
                    int amount = bn::min(_vary(_hero.mag * def.power / 100 + 8), _hero.max_hp - _hero.hp);
                    _play_fx(bn::sprite_items::fx_heal, sx(36), sy(110), 5);
                    _hero.hp += amount;
                    _popup(36, 90, bn::to_string<12>(amount), text_color::green);
                    _draw_status();
                    _message(bn::format<48>("Kaito recovered {} HP!", amount), 30);
                }
                else if(def.all_targets)
                {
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
                            int stat = def.magic ? _hero.mag : _hero.atk;
                            int defense = def.magic ? b.def->def / 4 : b.def->def / 2;
                            int damage = _vary(bn::max(1, stat * def.power / 100 - defense));
                            _hit_enemy(index, damage, def.magic);
                        }
                    }
                }
                else
                {
                    int target = _enemies[action.target].alive ? action.target : _first_alive();
                    battler& b = _enemies[target];
                    int damage = _vary(bn::max(1, _hero.mag * def.power / 100 - b.def->def / 4));
                    _hit_enemy(target, damage, true);
                }

                break;
            }

            case action_type::item:
            {
                if(action.index == 0)
                {
                    --_hero.potions;
                    int amount = bn::min(40, _hero.max_hp - _hero.hp);
                    _message("Kaito drinks a Potion!", 20);
                    _play_fx(bn::sprite_items::fx_heal, sx(36), sy(110), 5);
                    _hero.hp += amount;
                    _popup(36, 90, bn::to_string<12>(amount), text_color::green);
                    _draw_status();
                    _message(bn::format<48>("Kaito recovered {} HP!", amount), 30);
                }
                else
                {
                    --_hero.ethers;
                    int amount = bn::min(15, _hero.max_mp - _hero.mp);
                    _message("Kaito drinks an Ether!", 20);
                    _play_fx(bn::sprite_items::fx_heal, sx(36), sy(110), 5);
                    _hero.mp += amount;
                    _popup(36, 90, bn::to_string<12>(amount), text_color::blue);
                    _draw_status();
                    _message(bn::format<48>("Kaito recovered {} MP!", amount), 30);
                }

                break;
            }

            default:
                break;
            }
        }

        // ---------------------------------------------------------------------------------------------------------
        // Enemy actions
        // ---------------------------------------------------------------------------------------------------------

        void _lunge(battler& b)
        {
            for(int step = 0; step < 6; ++step)
            {
                b.sprite->set_y(enemy_y + step * 2);
                _frame();
            }

            for(int step = 6; step >= 0; --step)
            {
                b.sprite->set_y(enemy_y + step * 2);
                _frame();
            }
        }

        void _hurt_hero(int damage)
        {
            if(_random.get_int(16) == 0)
            {
                _message("Kaito dodged the attack!", 30);
                return;
            }

            _shake = 16;
            _hero.hp = bn::max(0, _hero.hp - damage);
            _popup(36, 90, bn::to_string<12>(damage), text_color::red);
            _draw_status();

            for(int blink = 0; blink < 12; ++blink)
            {
                _portrait.set_visible(blink % 4 < 2);
                _frame();
            }

            _portrait.set_visible(true);
        }

        void _enemy_act(battler& b)
        {
            ++b.turns;
            int physical = bn::max(1, b.def->atk - _hero.def / 2);

            if(b.charging)
            {
                b.charging = false;
                _message(bn::format<48>("{} unleashes {}!", b.def->name, b.def->special_name), 24);
                _lunge(b);
                _hurt_hero(_vary(physical * 9 / 5));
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
                _message(bn::format<48>("{} attacks!", b.def->name), 20);
                _lunge(b);
                _hurt_hero(_vary(physical));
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
                _message(bn::format<48>("{} uses {}!", b.def->name, b.def->special_name), 24);
                _play_fx(bn::sprite_items::fx_burst, sx(36), sy(110));
                _hurt_hero(_vary(bn::max(1, b.def->atk * 6 / 5 - _hero.def / 4)));
                break;
            }

            case enemy_special::spores:
            {
                _message(bn::format<48>("{} releases {}!", b.def->name, b.def->special_name), 24);
                _play_fx(bn::sprite_items::fx_heal, sx(36), sy(110), 4);
                _hurt_hero(_vary(bn::max(1, physical * 2 / 3)));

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
                _message(bn::format<48>("{} uses {}!", b.def->name, b.def->special_name), 20);

                for(int hit = 0; hit < 2 && _hero.hp > 0; ++hit)
                {
                    _lunge(b);
                    _hurt_hero(_vary(bn::max(1, physical * 2 / 3)));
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

            _wait(10);
            _message("Victory!", 50);
            _message(bn::format<48>("Gained {} EXP and {} gold.", exp, gold), 80);
            _hero.gold += gold;

            int old_level = _hero.level;
            level_up_result result = add_exp(_hero, exp);

            if(result.levels)
            {
                _draw_status();
                _play_fx(bn::sprite_items::fx_heal, sx(36), sy(110), 5);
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
            _portrait.set_visible(false);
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

            _portrait.set_visible(true);
            _draw_status();
        }

        scene_type _defeat()
        {
            _wait(20);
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
