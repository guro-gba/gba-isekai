#include "bn_bg_palettes.h"
#include "bn_camera_ptr.h"
#include "bn_format.h"
#include "bn_keypad.h"
#include "bn_math.h"
#include "bn_random.h"
#include "bn_regular_bg_ptr.h"
#include "bn_sprite_ptr.h"
#include "bn_vector.h"

#include "bn_regular_bg_items_outskirts_map.h"
#include "bn_regular_bg_items_outskirts_overlay.h"
#include "bn_regular_bg_items_town_map.h"
#include "bn_regular_bg_items_town_overlay.h"
#include "bn_sprite_items_crystal.h"
#include "bn_sprite_items_hero_walk.h"
#include "bn_sprite_items_npc_catgirl.h"
#include "bn_sprite_items_npc_elder.h"
#include "bn_sprite_items_npc_girl.h"
#include "bn_sprite_items_npc_merchant.h"
#include "bn_sprite_items_npc_priestess.h"
#include "bn_sprite_items_portrait_hero.h"
#include "bn_sprite_items_shadow.h"

#include "ik_actions.h"
#include "ik_battle_data.h"
#include "ik_map_data.h"
#include "ik_save.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    constexpr int map_pixel_width = map_data::width * 16;
    constexpr int map_pixel_height = map_data::height * 16;
    constexpr int golem_symbol = 5;

    // The map the world scene is showing.
    int current_map_id = 0;
    const map_data::map_def* current_map = &map_data::maps[0];

    const bn::regular_bg_item& map_bg(int map)
    {
        return map == map_data::town ? bn::regular_bg_items::town_map : bn::regular_bg_items::outskirts_map;
    }

    const bn::regular_bg_item& overlay_bg(int map)
    {
        return map == map_data::town ? bn::regular_bg_items::town_overlay : bn::regular_bg_items::outskirts_overlay;
    }

    bool has_crystal()
    {
        return current_map->crystal_x >= 0;
    }

    // World pixel coordinates -> Butano camera space (the map bg is centered at the origin).
    bn::fixed wx(bn::fixed x)
    {
        return x - map_pixel_width / 2;
    }

    bn::fixed wy(bn::fixed y)
    {
        return y - map_pixel_height / 2;
    }

    const bn::sprite_item& npc_sprite(int index)
    {
        switch(index)
        {

        case 0:
            return bn::sprite_items::npc_elder;

        case 1:
            return bn::sprite_items::npc_girl;

        case 2:
            return bn::sprite_items::npc_priestess;

        case 3:
            return bn::sprite_items::npc_merchant;

        default:
            return bn::sprite_items::npc_catgirl;
        }
    }

    bn::string_view npc_name(int dialog)
    {
        constexpr bn::string_view names[] = { "Elder Gorou", "Mina", "Sister Hana", "Merchant Ren", "Nyanko" };
        return names[dialog];
    }

    bool solid_tile(int tx, int ty)
    {
        if(tx < 0 || ty < 0 || tx >= map_data::width || ty >= map_data::height)
        {
            return true;
        }

        return current_map->solid[ty * map_data::width + tx];
    }

    // Checks a feet box (x +- 5, y - 5 .. y) against the collision map.
    bool blocked(bn::fixed x, bn::fixed y)
    {
        int left = (x - 5).floor_integer() / 16;
        int right = (x + 5).floor_integer() / 16;
        int top = (y - 5).floor_integer() / 16;
        int bottom = y.floor_integer() / 16;
        int cx = current_map->crystal_x;
        int cy = current_map->crystal_y;
        return solid_tile(left, top) || solid_tile(right, top) || solid_tile(left, bottom) ||
                solid_tile(right, bottom) || (top == cy && (left == cx || right == cx)) ||
                (bottom == cy && (left == cx || right == cx));
    }

    // 0: town, 1: meadow, 2: forest.
    int region_of(bn::fixed x)
    {
        if(current_map_id == map_data::town)
        {
            return 0;
        }

        return x.integer() / 16 < 29 ? 1 : 2;
    }

    bn::string_view region_name(int region)
    {
        constexpr bn::string_view names[] = { "Town of Haruna", "Sunny Meadow", "Whisperwood" };
        return names[region];
    }

    // Character frames: 0-2 down, 3-5 up, 6-8 side (right; left is flipped). Each direction has a standing frame
    // and two stepping frames.
    int walk_frame(direction dir, int step)
    {
        int base = dir == direction::down ? 0 : (dir == direction::up ? 3 : 6);
        return base + step;
    }

    // Walk cycle: step, stand, other step, stand.
    int walk_step(int counter)
    {
        constexpr int cycle[] = { 1, 0, 2, 0 };
        return cycle[(counter / 8) % 4];
    }

    struct world_enemy
    {
        int spawn = 0;
        int symbol = 0;
        bn::fixed x;
        bn::fixed y;
        bn::fixed home_x;
        bn::fixed home_y;
        bn::fixed dx;
        bn::fixed dy;
        int timer = 0;
        int anim = 0;
        int y_offset = 0;
        bn::optional<bn::sprite_ptr> sprite;
        bn::optional<bn::sprite_ptr> shadow;
    };

    struct npc
    {
        int tx;
        int ty;
        int dialog;
        bn::sprite_ptr sprite;
        const bn::sprite_item* item;
    };

    class world
    {

    public:
        explicit world(session& session) :
            _session(session),
            _state(session.state),
            _camera(bn::camera_ptr::create(0, 0)),
            _map(map_bg(session.state.map).create_bg(0, 0)),
            _overlay(overlay_bg(session.state.map).create_bg(0, 0)),
            _hero(bn::sprite_items::hero_walk.create_sprite(0, 0)),
            _hero_shadow(bn::sprite_items::shadow.create_sprite(0, 0)),
            _crystal(bn::sprite_items::crystal.create_sprite(0, 0)),
            _crystal_shadow(bn::sprite_items::shadow.create_sprite(0, 0)),
            _layer(0)
        {
            current_map_id = _state.map;
            current_map = &map_data::maps[current_map_id];
            _map.set_priority(3);
            _map.set_camera(_camera);

            // Tree canopies are drawn above the characters, so they can walk behind trees.
            _overlay.set_priority(1);
            _overlay.set_camera(_camera);

            _x = int(_state.x);
            _y = int(_state.y);
            _dir = direction(_state.dir);

            _setup_sprite(_hero);
            _setup_sprite(_hero_shadow);
            _setup_sprite(_crystal);
            _setup_sprite(_crystal_shadow);
            _hero_shadow.set_z_order(32000);
            _crystal_shadow.set_z_order(32000);

            int crystal_x = current_map->crystal_x * 16 + 8;
            int crystal_y = current_map->crystal_y * 16 + 14;
            _crystal.set_position(wx(crystal_x), wy(crystal_y - 10));
            _crystal.set_z_order(-crystal_y);
            _crystal_shadow.set_position(wx(crystal_x), wy(crystal_y - 1));
            _crystal.set_visible(has_crystal());
            _crystal_shadow.set_visible(has_crystal());

            for(int index = 0; index < current_map->npcs_count; ++index)
            {
                const map_data::npc_def& def = current_map->npcs[index];
                const bn::sprite_item& item = npc_sprite(def.sprite);
                bn::sprite_ptr sprite = item.create_sprite(wx(def.x * 16 + 8), wy(def.y * 16 + 14 - 14));
                _setup_sprite(sprite);
                sprite.set_z_order(-(def.y * 16 + 14));
                _npcs.push_back({ def.x, def.y, def.dialog, sprite, &item });
            }

            for(int index = 0; index < current_map->spawns_count; ++index)
            {
                int spawn = current_map->spawn_base + index;

                if(! _state.enemy_alive[spawn])
                {
                    continue;
                }

                const map_data::spawn_def& def = current_map->spawns[index];
                world_enemy enemy;
                enemy.spawn = spawn;
                enemy.symbol = def.symbol;
                enemy.home_x = def.x * 16 + 8;
                enemy.home_y = def.y * 16 + 12;
                enemy.x = enemy.home_x;
                enemy.y = enemy.home_y;
                enemy.timer = _random.get_int(60);
                const bn::sprite_item& item = symbol_sprite(def.symbol);
                int height = item.shape_size().height();
                enemy.y_offset = height == 16 ? 7 : 15;
                enemy.sprite = item.create_sprite(0, 0);
                _setup_sprite(*enemy.sprite);
                enemy.shadow = bn::sprite_items::shadow.create_sprite(0, 0);
                _setup_sprite(*enemy.shadow);
                enemy.shadow->set_z_order(32000);
                _enemies.push_back(bn::move(enemy));
            }

            _region = region_of(_x);
            _update_hero_sprite(false);
            _update_enemies(false);
            _update_camera();
        }

        scene_type run()
        {
            bn::bg_palettes::set_transparent_color(bn::color(3, 2, 6));

            if(! (_state.flags & flag::woke_up))
            {
                _wake_up();
            }
            else
            {
                fade_in(20);

                if(_session.loaded_from_save || _session.show_banner)
                {
                    _session.loaded_from_save = false;
                    _session.show_banner = false;
                    _show_region_banner();
                }
            }

            _session.battle_symbol = -1;

            while(true)
            {
                ++_state.play_frames;
                ++_counter;

                if(_banner_frames > 0 && --_banner_frames == 0)
                {
                    _banner_text.clear();
                    _layer.clear_rect(0, 0, 30, 4);
                    _layer.commit();
                }

                if(bn::keypad::start_pressed())
                {
                    if(scene_type next; _pause_menu(next))
                    {
                        return next;
                    }
                }
                else if(bn::keypad::a_pressed())
                {
                    _interact();
                }
                else
                {
                    _move_hero();
                }

                _update_hero_sprite(true);

                if(_check_warps())
                {
                    return scene_type::world;
                }

                if(int touched = _update_enemies(true); touched >= 0)
                {
                    if(_start_battle(touched))
                    {
                        return scene_type::battle;
                    }
                }

                _update_camera();
                _animate_props();
                bn::core::update();
            }
        }

    private:
        session& _session;
        game_state& _state;
        bn::camera_ptr _camera;
        bn::regular_bg_ptr _map;
        bn::regular_bg_ptr _overlay;
        bn::sprite_ptr _hero;
        bn::sprite_ptr _hero_shadow;
        bn::sprite_ptr _crystal;
        bn::sprite_ptr _crystal_shadow;
        window_layer _layer;
        bn::vector<npc, 8> _npcs;
        bn::vector<world_enemy, max_world_enemies> _enemies;
        bn::random _random;
        text_sprites _banner_text;
        bn::fixed _x;
        bn::fixed _y;
        direction _dir = direction::down;
        int _step_counter = 0;
        int _counter = 0;
        int _region = 0;
        int _banner_frames = 0;
        bool _moving = false;

        // Moves to another map when the hero steps on a warp.
        bool _check_warps()
        {
            int tx = _x.floor_integer() / 16;
            int ty = (_y - 2).floor_integer() / 16;

            for(int index = 0; index < current_map->warps_count; ++index)
            {
                const map_data::warp_def& warp = current_map->warps[index];

                if(tx >= warp.x && tx < warp.x + warp.w && ty >= warp.y && ty < warp.y + warp.h)
                {
                    fade_out(16);
                    _state.map = uint8_t(warp.target_map);
                    _state.x = warp.target_x * 16 + 8;
                    _state.y = warp.target_y * 16 + 12;
                    _state.dir = uint8_t(_dir);
                    _session.show_banner = true;
                    _session.invulnerable_frames = 90;
                    return true;
                }
            }

            return false;
        }

        // Kaito wakes up in his new body, lying on straw in an alley.
        void _wake_up()
        {
            _hero.set_tiles(bn::sprite_items::hero_walk.tiles_item(), 9);
            _hero.set_x(_hero.x() - 8);
            _hero.set_y(_hero.y() + 4);
            _hero_shadow.set_visible(false);
            fade_in(90);

            auto talk = [this](const bn::string_view* pages, int count, bool portrait) {
                dialog_spec spec;
                spec.pages = pages;
                spec.count = count;
                spec.portrait = portrait ? &bn::sprite_items::portrait_hero : nullptr;
                spec.speaker = "Kaito";
                show_dialog(_layer, spec, [this]{ _idle_update(); });
            };

            bn::string_view waking[] = {
                "(...Cold. Hard ground. Something\nscratchy... straw?)",
            };
            talk(waking, 1, false);

            // Sit up.
            wait(20);
            _hero_shadow.set_visible(true);
            _dir = direction::down;
            _update_hero_sprite(false);
            wait(30);

            bn::string_view realizing[] = {
                "These hands... they're so thin.\nAnd these clothes are just rags.",
                "This isn't my body. I'm a kid...\nan orphan sleeping in an alley?",
                "Lumina really did it. A new life\nin another world... starting at zero.",
                "Okay. I'm hungry, I'm broke, and\nI'm weak. Let's go see this town.",
            };
            talk(realizing, 4, true);
            _state.flags |= flag::woke_up;
            _show_region_banner();
        }

        void _setup_sprite(bn::sprite_ptr& sprite)
        {
            sprite.set_camera(_camera);
            sprite.set_bg_priority(2);
        }

        void _idle_update()
        {
            ++_counter;
            _animate_props();
        }

        void _animate_props()
        {
            // Crystal floats and sparkles.
            int crystal_y = current_map->crystal_y * 16 + 14;
            int bob = (_counter / 16) % 4;
            bob = bob == 3 ? 1 : bob;
            _crystal.set_y(wy(crystal_y - 11 - bob));

            if(_counter % 8 == 0)
            {
                _crystal.set_tiles(bn::sprite_items::crystal.tiles_item(), (_counter / 8) % 4);
            }
        }

        void _show_region_banner()
        {
            _banner_text.clear();
            bn::string_view name = region_name(_region);
            int width = (text_width(name) + 31) / 8;
            int x = (30 - width) / 2;
            _layer.clear_rect(0, 0, 30, 4);
            _layer.draw_window(x, 0, width, 4);
            _layer.commit();
            print_centered(120, 8, name, _banner_text, text_color::yellow);
            _banner_frames = 120;
        }

        void _move_hero()
        {
            int ix = 0;
            int iy = 0;

            if(bn::keypad::left_held())
            {
                ix = -1;
            }
            else if(bn::keypad::right_held())
            {
                ix = 1;
            }

            if(bn::keypad::up_held())
            {
                iy = -1;
            }
            else if(bn::keypad::down_held())
            {
                iy = 1;
            }

            _moving = ix || iy;

            if(! _moving)
            {
                return;
            }

            // Facing: prefer the most recently relevant axis (horizontal wins on diagonals).
            if(ix < 0)
            {
                _dir = direction::left;
            }
            else if(ix > 0)
            {
                _dir = direction::right;
            }
            else if(iy < 0)
            {
                _dir = direction::up;
            }
            else
            {
                _dir = direction::down;
            }

            bn::fixed speed = bn::keypad::b_held() ? bn::fixed(2) : bn::fixed(1.25);

            if(ix && iy)
            {
                speed *= bn::fixed(0.75);
            }

            bn::fixed nx = _x + speed * ix;

            if(! blocked(nx, _y) && ! _npc_at(nx, _y))
            {
                _x = nx;
            }

            bn::fixed ny = _y + speed * iy;

            if(! blocked(_x, ny) && ! _npc_at(_x, ny))
            {
                _y = ny;
            }

            _x = bn::clamp(_x, bn::fixed(8), bn::fixed(map_pixel_width - 8));
            _y = bn::clamp(_y, bn::fixed(8), bn::fixed(map_pixel_height - 2));

            int region = region_of(_x);

            if(region != _region)
            {
                _region = region;
                _show_region_banner();
            }
        }

        bool _npc_at(bn::fixed x, bn::fixed y) const
        {
            for(const npc& current : _npcs)
            {
                bn::fixed nx = current.tx * 16 + 8;
                bn::fixed ny = current.ty * 16 + 14;

                if(bn::abs(nx - x) < 12 && bn::abs(ny - y) < 8)
                {
                    return true;
                }
            }

            return false;
        }

        void _update_hero_sprite(bool animate)
        {
            if(_moving && animate)
            {
                ++_step_counter;
            }
            else
            {
                _step_counter = 0;
            }

            int step = _moving && animate ? walk_step(_step_counter) : 0;
            _hero.set_tiles(bn::sprite_items::hero_walk.tiles_item(), walk_frame(_dir, step));
            _hero.set_horizontal_flip(_dir == direction::left);
            _hero.set_position(wx(_x), wy(_y - 14));
            _hero.set_z_order(-_y.integer());
            _hero_shadow.set_position(wx(_x), wy(_y - 1));

            if(_session.invulnerable_frames > 0)
            {
                --_session.invulnerable_frames;
                _hero.set_visible((_session.invulnerable_frames / 4) % 2 == 0);
            }
            else
            {
                _hero.set_visible(true);
            }
        }

        void _update_camera()
        {
            bn::fixed cx = bn::clamp(wx(_x), bn::fixed(-map_pixel_width / 2 + 120),
                                     bn::fixed(map_pixel_width / 2 - 120));
            bn::fixed cy = bn::clamp(wy(_y - 8), bn::fixed(-map_pixel_height / 2 + 80),
                                     bn::fixed(map_pixel_height / 2 - 80));
            _camera.set_position(cx.round_integer(), cy.round_integer());
        }

        // Returns the index of the touched enemy or -1.
        int _update_enemies(bool move)
        {
            int touched = -1;

            for(int index = 0, limit = _enemies.size(); index < limit; ++index)
            {
                world_enemy& enemy = _enemies[index];

                if(move)
                {
                    _move_enemy(enemy);
                }

                ++enemy.anim;

                int frame = (enemy.anim / 12) % 4;
                enemy.sprite->set_tiles(symbol_sprite(enemy.symbol).tiles_item(), frame);
                enemy.sprite->set_position(wx(enemy.x), wy(enemy.y - enemy.y_offset));
                enemy.sprite->set_horizontal_flip(enemy.dx < 0);
                enemy.sprite->set_z_order(-enemy.y.integer());
                enemy.shadow->set_position(wx(enemy.x), wy(enemy.y));

                if(move && _session.invulnerable_frames == 0 && touched < 0)
                {
                    bn::fixed range = enemy.symbol == golem_symbol ? 16 : 11;

                    if(bn::abs(enemy.x - _x) < range && bn::abs(enemy.y - _y) < range)
                    {
                        touched = index;
                    }
                }
            }

            return touched;
        }

        void _move_enemy(world_enemy& enemy)
        {
            if(enemy.symbol == golem_symbol)
            {
                return;
            }

            bn::fixed to_x = _x - enemy.x;
            bn::fixed to_y = _y - enemy.y;
            bool chasing = bn::abs(to_x) < 72 && bn::abs(to_y) < 56 && _session.invulnerable_frames == 0 &&
                    bn::abs(enemy.x - enemy.home_x) < 120 && bn::abs(enemy.y - enemy.home_y) < 100;

            if(chasing)
            {
                bn::fixed speed = enemy.symbol == 3 ? bn::fixed(0.8) : bn::fixed(0.55);
                enemy.dx = to_x > 2 ? speed : (to_x < -2 ? -speed : bn::fixed(0));
                enemy.dy = to_y > 2 ? speed : (to_y < -2 ? -speed : bn::fixed(0));
            }
            else if(--enemy.timer <= 0)
            {
                enemy.timer = 40 + _random.get_int(80);

                bn::fixed home_dx = enemy.home_x - enemy.x;
                bn::fixed home_dy = enemy.home_y - enemy.y;

                if(bn::abs(home_dx) > 40 || bn::abs(home_dy) > 40)
                {
                    bn::fixed speed = bn::fixed(0.4);
                    enemy.dx = home_dx > 0 ? speed : -speed;
                    enemy.dy = home_dy > 0 ? speed : -speed;
                }
                else
                {
                    switch(_random.get_int(6))
                    {

                    case 0:
                        enemy.dx = bn::fixed(0.4);
                        enemy.dy = 0;
                        break;

                    case 1:
                        enemy.dx = bn::fixed(-0.4);
                        enemy.dy = 0;
                        break;

                    case 2:
                        enemy.dx = 0;
                        enemy.dy = bn::fixed(0.4);
                        break;

                    case 3:
                        enemy.dx = 0;
                        enemy.dy = bn::fixed(-0.4);
                        break;

                    default:
                        enemy.dx = 0;
                        enemy.dy = 0;
                        break;
                    }
                }
            }

            bn::fixed nx = enemy.x + enemy.dx;

            // Monsters keep away from the town gate.
            if(! blocked(nx, enemy.y) && ! _npc_at(nx, enemy.y) && nx > 112)
            {
                enemy.x = nx;
            }

            bn::fixed ny = enemy.y + enemy.dy;

            if(! blocked(enemy.x, ny) && ! _npc_at(enemy.x, ny))
            {
                enemy.y = ny;
            }
        }

        void _interact()
        {
            bn::fixed fx = _x;
            bn::fixed fy = _y - 4;

            switch(_dir)
            {

            case direction::down:
                fy += 14;
                break;

            case direction::up:
                fy -= 14;
                break;

            case direction::left:
                fx -= 14;
                break;

            default:
                fx += 14;
                break;
            }

            int tx = fx.floor_integer() / 16;
            int ty = fy.floor_integer() / 16;

            if(has_crystal() && tx == current_map->crystal_x && ty == current_map->crystal_y)
            {
                _crystal_interaction();
                return;
            }

            for(npc& current : _npcs)
            {
                if(current.tx == tx && current.ty == ty)
                {
                    // Turn the NPC towards the hero.
                    direction facing = _dir == direction::down ? direction::up :
                                       (_dir == direction::up ? direction::down :
                                       (_dir == direction::left ? direction::right : direction::left));
                    current.sprite.set_tiles(current.item->tiles_item(), walk_frame(facing, 0));
                    current.sprite.set_horizontal_flip(facing == direction::left);
                    _npc_dialog(current.dialog);
                    current.sprite.set_tiles(current.item->tiles_item(), 0);
                    current.sprite.set_horizontal_flip(false);
                    return;
                }
            }
        }

        void _dialog(const bn::string_view* pages, int count, bn::string_view speaker)
        {
            dialog_spec spec;
            spec.pages = pages;
            spec.count = count;
            spec.speaker = speaker;
            show_dialog(_layer, spec, [this]{ _idle_update(); });
        }

        void _npc_dialog(int dialog)
        {
            bn::string_view name = npc_name(dialog);

            switch(dialog)
            {

            case 0:
            {
                bn::string_view pages[] = {
                    "Hm? Aren't you the orphan who\nsleeps in the alley? You look...",
                    "...livelier today. Different eyes.\nWell, good. Listen, boy.",
                    "Slimes have been bouncing around\nthe meadow past the east gate.",
                    "Bring them down and the guild will\npay a few coins. Mind the forest.",
                    "And pray at the goddess crystal in\nthe plaza. It mends body and soul.",
                };
                _state.flags |= flag::talked_elder;
                _dialog(pages, 5, name);
                break;
            }

            case 1:
            {
                bn::string_view pages[] = {
                    "Huh? You're talking! You never say\na word when you sleep behind here.",
                    "...Carriages of iron that hit\npeople? Did you hit your head??",
                };
                _dialog(pages, 2, name);
                break;
            }

            case 2:
            {
                bn::string_view pages[] = {
                    "May Lumina's light watch over you.\nLet me tend to your wounds.",
                };
                _dialog(pages, 1, name);
                _state.hero.hp = _state.hero.max_hp;
                _state.hero.mp = _state.hero.max_mp;
                show_message(_layer, "HP and MP fully restored!");
                break;
            }

            case 3:
                _shop(name);
                break;

            default:
            {
                bn::string_view pages[] = {
                    "Nya~ Going outside the walls?\nHold B to run, it's a big world!",
                    "A golem guards the ruins in the\nwoods. Train hard first, nya!",
                };
                _dialog(pages, 2, name);
                break;
            }
            }
        }

        void _shop(bn::string_view name)
        {
            bn::string_view hello[] = { "Welcome, welcome! Potions, fresh\nfrom the alchemist!" };
            _dialog(hello, 1, name);

            while(true)
            {
                text_sprites gold_text;
                _layer.draw_window(18, 0, 12, 4);
                _layer.commit();
                print_right(224, 8, bn::format<24>("{} G", _state.hero.gold), gold_text, text_color::yellow);

                constexpr bn::string_view items[] = { "Potion  10G", "Ether   25G", "Leave" };
                menu_spec spec;
                spec.x = 1;
                spec.y = 1;
                spec.width = 13;
                spec.items = items;
                spec.count = 3;
                spec.disabled_mask = _state.hero.max_mp > 0 ? 0 : 2;   // Ethers are useless without magic.
                int choice = run_menu(_layer, spec, [this]{ _idle_update(); });
                _layer.clear_rect(18, 0, 12, 4);
                _layer.commit();
                gold_text.clear();

                if(choice < 0 || choice == 2)
                {
                    break;
                }

                int price = choice == 0 ? 10 : 25;

                if(_state.hero.gold < price)
                {
                    show_message(_layer, "Not enough gold!");
                }
                else if((choice == 0 ? _state.hero.potions : _state.hero.ethers) >= 9)
                {
                    show_message(_layer, "You can't carry any more.");
                }
                else
                {
                    _state.hero.gold -= price;

                    if(choice == 0)
                    {
                        ++_state.hero.potions;
                    }
                    else
                    {
                        ++_state.hero.ethers;
                    }

                    show_message(_layer, "Thank you kindly!");
                }
            }
        }

        void _crystal_interaction()
        {
            _state.hero.hp = _state.hero.max_hp;
            _state.hero.mp = _state.hero.max_mp;

            bn::string_view pages[] = {
                "The goddess crystal glows warmly...\nHP and MP fully restored!",
            };
            dialog_spec spec;
            spec.pages = pages;
            spec.count = 1;
            show_dialog(_layer, spec, [this]{ _idle_update(); });
            _save_prompt();
        }

        void _save_prompt()
        {
            text_sprites question;
            _layer.draw_window(0, 13, 30, 7);
            _layer.commit();
            print(12, 114, "Record your journey? (Save)", question);

            bool yes = ask_yes_no(_layer, 22, 7);
            question.clear();
            _layer.clear_rect(0, 13, 30, 7);
            _layer.commit();

            if(yes)
            {
                _store_position();
                save::write(_state);
                show_message(_layer, "Your journey has been recorded.");
            }
        }

        void _store_position()
        {
            _state.x = _x.round_integer();
            _state.y = _y.round_integer();
            _state.dir = uint8_t(_dir);
        }

        // Returns true if the scene must end.
        bool _pause_menu(scene_type& next)
        {
            constexpr bn::string_view items[] = { "Status", "Skills", "Items", "Save", "Title" };
            int selected = 0;

            while(true)
            {
                menu_spec spec;
                spec.x = 21;
                spec.y = 1;
                spec.width = 8;
                spec.items = items;
                spec.count = 5;
                spec.initial = selected;
                spec.keep_window = true;
                selected = run_menu(_layer, spec, [this]{ _idle_update(); });

                if(selected < 0)
                {
                    break;
                }

                if(selected == 0)
                {
                    _status_screen();
                }
                else if(selected == 1)
                {
                    _skills_screen();
                }
                else if(selected == 2)
                {
                    _items_menu();
                }
                else if(selected == 3)
                {
                    _layer.clear_rect(21, 1, 8, 12);
                    _layer.commit();
                    _save_prompt();
                }
                else
                {
                    _layer.clear_rect(21, 1, 8, 12);
                    _layer.commit();

                    text_sprites question;
                    _layer.draw_window(0, 13, 30, 7);
                    _layer.commit();
                    print(12, 114, "Return to the title screen?", question);
                    print(12, 130, "Unsaved progress will be lost.", question, text_color::grey);
                    bool yes = ask_yes_no(_layer, 22, 7);
                    question.clear();
                    _layer.clear_rect(0, 13, 30, 7);
                    _layer.commit();

                    if(yes)
                    {
                        fade_out(20);
                        next = scene_type::title;
                        return true;
                    }
                }
            }

            _layer.clear_rect(21, 1, 8, 12);
            _layer.commit();
            return false;
        }

        void _status_screen()
        {
            const hero_stats& hero = _state.hero;
            _layer.draw_window(0, 0, 30, 20);
            _layer.commit();

            bn::sprite_ptr portrait = bn::sprite_items::portrait_hero.create_sprite(sx(12 + 32), sy(10 + 32));
            portrait.set_bg_priority(0);

            text_sprites texts;
            print(84, 8, "Kaito", texts, text_color::pink);
            print(84, 26, bn::format<24>("HP {}/{}", hero.hp, hero.max_hp), texts);
            _layer.draw_bar(24, 4, 4, hero.hp, hero.max_hp, bar_kind::hp);
            print(84, 44, bn::format<24>("Gold {}", hero.gold), texts, text_color::yellow);
            int seconds = int(_state.play_frames / 60);
            print_right(228, 44, bn::format<24>("{}:{}{}", seconds / 3600, (seconds / 60 % 60) / 10,
                                               seconds / 60 % 10), texts, text_color::grey);

            print_small(12, 80, "WEAPON", texts, text_color::grey);
            print_small(12, 90, hero.weapon == weapon::none ? "None (bare fists)" : "???", texts);
            print_small(12, 104, "BODY", texts, text_color::grey);
            print_small(12, 114, "School uniform", texts);

            int skill_ids[max_skills];
            int skills = sorted_skills(hero, skill_ids);
            print_small(124, 80, "SKILLS", texts, text_color::grey);
            print_small(124, 90, skills ? bn::format<24>("{} learned", skills) : bn::string<24>("None yet"), texts);

            if(skills)
            {
                print_small(124, 104, "BEST", texts, text_color::grey);
                print_small(124, 114, skill(skill_ids[0]).name, texts);
                print_small(124, 124, bn::format<8>("Lv {}", hero.skill_level[skill_ids[0]]), texts,
                            text_color::yellow);
            }

            _layer.commit();
            bn::core::update();

            while(! bn::keypad::a_pressed() && ! bn::keypad::b_pressed() && ! bn::keypad::start_pressed())
            {
                _idle_update();
                bn::core::update();
            }

            _layer.clear();
            _layer.commit();
        }

        // Discovered skills, highest level first. Scrolls when there are more than fit on screen.
        void _skills_screen()
        {
            const hero_stats& hero = _state.hero;
            int ids[max_skills];
            int count = sorted_skills(hero, ids);
            constexpr int rows_per_page = 5;
            int first = 0;
            text_sprites texts;
            bool redraw = true;

            while(true)
            {
                if(redraw)
                {
                    redraw = false;
                    texts.clear();
                    _layer.clear();
                    _layer.draw_window(0, 0, 30, 20);
                    print(12, 6, "Skills", texts, text_color::pink);

                    if(count == 0)
                    {
                        print(12, 40, "No skills yet.", texts);
                        print(12, 58, "Practice makes perfect!", texts, text_color::grey);
                    }
                    else
                    {
                        print_right(228, 6, bn::format<16>("{} learned", count), texts, text_color::grey);

                        for(int row = 0; row < rows_per_page && first + row < count; ++row)
                        {
                            int id = ids[first + row];
                            int level = hero.skill_level[id];
                            int y = 28 + row * 26;
                            print(16, y, skill(id).name, texts);
                            print_right(224, y, bn::format<8>("Lv {}", level), texts, text_color::yellow);

                            if(level < max_skill_level)
                            {
                                _layer.draw_bar(3, (y + 17) / 8, 24, hero.skill_xp[id], skill_xp_needed(level),
                                                bar_kind::exp);
                            }
                        }

                        if(first > 0)
                        {
                            print(220, 14, "^", texts, text_color::grey);
                        }

                        if(first + rows_per_page < count)
                        {
                            print(220, 146, "v", texts, text_color::grey);
                        }
                    }

                    _layer.commit();
                    bn::core::update();
                }

                if(bn::keypad::a_pressed() || bn::keypad::b_pressed() || bn::keypad::start_pressed())
                {
                    break;
                }

                if(bn::keypad::down_pressed() && first + rows_per_page < count)
                {
                    ++first;
                    redraw = true;
                }
                else if(bn::keypad::up_pressed() && first > 0)
                {
                    --first;
                    redraw = true;
                }

                _idle_update();
                bn::core::update();
            }

            _layer.clear();
            _layer.commit();
        }

        void _items_menu()
        {
            while(true)
            {
                hero_stats& hero = _state.hero;
                bn::string<24> potion = bn::format<24>("Potion x{}", hero.potions);
                bn::string<24> ether = bn::format<24>("Ether  x{}", hero.ethers);
                bn::string_view items[] = { potion, ether };
                menu_spec spec;
                spec.x = 12;
                spec.y = 3;
                spec.width = 10;
                spec.items = items;
                spec.count = 2;
                spec.disabled_mask = (hero.potions ? 0 : 1) | (hero.ethers && hero.max_mp > 0 ? 0 : 2);
                int choice = run_menu(_layer, spec, [this]{ _idle_update(); });

                if(choice < 0)
                {
                    break;
                }

                if(choice == 0)
                {
                    if(hero.hp >= hero.max_hp)
                    {
                        show_message(_layer, "HP is already full.");
                        continue;
                    }

                    --hero.potions;
                    int healed = bn::min(int(action(act_potion).power), hero.max_hp - hero.hp);
                    hero.hp += healed;
                    show_message(_layer, bn::format<40>("Kaito recovered {} HP!", healed));
                }
                else
                {
                    if(hero.mp >= hero.max_mp)
                    {
                        show_message(_layer, "MP is already full.");
                        continue;
                    }

                    --hero.ethers;
                    int restored = bn::min(int(action(act_ether).power), hero.max_mp - hero.mp);
                    hero.mp += restored;
                    show_message(_layer, bn::format<40>("Kaito recovered {} MP!", restored));
                }
            }
        }

        bool _start_battle(int enemy_index)
        {
            world_enemy& enemy = _enemies[enemy_index];

            if(enemy.symbol == golem_symbol)
            {
                bn::string_view pages[] = {
                    "A colossal stone golem blocks the\nruins. Its eyes begin to glow...",
                };
                dialog_spec spec;
                spec.pages = pages;
                spec.count = 1;
                show_dialog(_layer, spec, [this]{ _idle_update(); });

                text_sprites question;
                _layer.draw_window(0, 13, 30, 7);
                _layer.commit();
                print(12, 114, "Challenge the Stone Golem?", question);
                bool yes = ask_yes_no(_layer, 22, 7);
                question.clear();
                _layer.clear_rect(0, 13, 30, 7);
                _layer.commit();

                if(! yes)
                {
                    // Step back.
                    _y += 12;
                    _session.invulnerable_frames = 30;
                    return false;
                }
            }

            _store_position();
            _session.battle_symbol = enemy.spawn;
            _session.battle_formation = enemy.symbol;
            _session.battle_forest = region_of(_x) == 2;
            _session.battle_won = false;
            _session.battle_fled = false;

            // Anime style encounter flash: quick white flashes, then a mosaic swirl to black.
            for(int flash = 0; flash < 2; ++flash)
            {
                set_fade(bn::color(31, 31, 31), 3, 4);
                bn::core::update();
                bn::core::update();
                clear_fade();
                bn::core::update();
                bn::core::update();
            }

            fade_out(16, bn::color(31, 31, 31));
            return true;
        }
    };
}

scene_type world_scene(session& session)
{
    if(session.battle_symbol >= 0)
    {
        if(session.battle_won)
        {
            session.state.enemy_alive[session.battle_symbol] = false;
            session.invulnerable_frames = 45;
        }
        else if(session.battle_fled)
        {
            session.invulnerable_frames = 120;
        }
    }

    world current(session);
    return current.run();
}

}
