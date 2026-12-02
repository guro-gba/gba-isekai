#include "bn_bg_palettes.h"
#include "bn_keypad.h"
#include "bn_random.h"
#include "bn_regular_bg_ptr.h"
#include "bn_sprite_ptr.h"

#include "bn_regular_bg_items_title_bg.h"
#include "bn_sprite_items_fx_heal.h"
#include "bn_sprite_items_portrait_goddess.h"
#include "bn_sprite_items_portrait_hero.h"

#include "ik_save.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    struct petal
    {
        bn::sprite_ptr sprite;
        bn::fixed x;
        bn::fixed y;
        bn::fixed speed;
        int phase;
    };
}

scene_type title_scene(session& session)
{
    bn::bg_palettes::set_transparent_color(bn::color(3, 2, 6));
    bn::regular_bg_ptr bg = bn::regular_bg_items::title_bg.create_bg(8, 48);
    bg.set_priority(3);

    bn::sprite_ptr hero = bn::sprite_items::portrait_hero.create_sprite(sx(4 + 32), sy(160 - 32));
    bn::sprite_ptr goddess = bn::sprite_items::portrait_goddess.create_sprite(sx(236 - 32), sy(160 - 32));
    goddess.set_horizontal_flip(true);
    hero.set_bg_priority(2);
    goddess.set_bg_priority(2);

    // Floating light motes.
    bn::random random;
    bn::vector<petal, 8> petals;

    for(int index = 0; index < 8; ++index)
    {
        bn::sprite_ptr sprite = bn::sprite_items::fx_heal.create_sprite(0, 0, index % 4);
        sprite.set_bg_priority(2);
        petals.push_back({ sprite, random.get_int(240), random.get_int(160), bn::fixed(random.get_int(64) + 32) / 128,
                           random.get_int(64) });
    }

    auto update_petals = [&]{
        for(petal& p : petals)
        {
            p.y -= p.speed;
            ++p.phase;

            if(p.y < -8)
            {
                p.y = 168;
                p.x = random.get_int(240);
            }

            int wobble = ((p.phase / 16) % 4) - 1;
            wobble = wobble > 1 ? 0 : wobble;
            p.sprite.set_position(sx(p.x.integer() + wobble), sy(p.y.integer()));
        }
    };

    text_sprites subtitle;
    print_centered(120, 72, "~ Reborn in Another World ~", subtitle, text_color::pink);

    text_sprites press_start;
    window_layer layer(1);

    fade_in(20);

    int counter = 0;

    while(true)
    {
        ++counter;

        if(counter % 32 == 1)
        {
            if((counter / 32) % 2 == 0)
            {
                print_centered(120, 100, "PRESS START", press_start, text_color::yellow);
            }
            else
            {
                press_start.clear();
            }
        }

        update_petals();

        if(bn::keypad::start_pressed() || bn::keypad::a_pressed())
        {
            press_start.clear();

            bool has_save = save::exists();
            constexpr bn::string_view items[] = { "New Game", "Continue" };
            menu_spec spec;
            spec.x = 10;
            spec.y = 11;
            spec.width = 10;
            spec.items = items;
            spec.count = 2;
            spec.disabled_mask = has_save ? 0 : 2;
            spec.initial = has_save ? 1 : 0;
            int choice = run_menu(layer, spec, update_petals);

            if(choice == 0)
            {
                new_game(session.state);
                session.loaded_from_save = false;
                session.battle_symbol = -1;
                session.invulnerable_frames = 0;
                fade_out(24, bn::color(31, 31, 31));
                return scene_type::intro;
            }

            if(choice == 1 && save::load(session.state))
            {
                respawn_enemies(session.state);
                session.loaded_from_save = true;
                session.battle_symbol = -1;
                session.invulnerable_frames = 0;
                fade_out(24);
                return scene_type::world;
            }

            counter = 0;
        }

        bn::core::update();
    }
}

}
