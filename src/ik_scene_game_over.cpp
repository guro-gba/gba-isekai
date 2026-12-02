#include "bn_bg_palettes.h"
#include "bn_keypad.h"
#include "bn_sprite_ptr.h"

#include "bn_sprite_items_portrait_goddess.h"

#include "ik_save.h"
#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

scene_type game_over_scene(session& session)
{
    bn::bg_palettes::set_transparent_color(bn::color(2, 1, 5));
    window_layer layer(1);
    clear_fade();

    text_sprites title;
    print_centered(120, 30, "GAME OVER", title, text_color::red);

    bool has_save = save::exists();

    // The goddess gives the hero another chance.
    constexpr bn::string_view pages[] = {
        "Oh dear... Don't give up, Kaito.\nI will bring you back once more.",
    };
    dialog_spec spec;
    spec.pages = pages;
    spec.count = 1;
    spec.portrait = &bn::sprite_items::portrait_goddess;
    spec.speaker = "Lumina";
    show_dialog(layer, spec);

    constexpr bn::string_view items[] = { "Load last save", "Return to title" };
    menu_spec menu;
    menu.x = 8;
    menu.y = 7;
    menu.width = 15;
    menu.items = items;
    menu.count = 2;
    menu.cancelable = false;
    menu.disabled_mask = has_save ? 0 : 1;
    menu.initial = has_save ? 0 : 1;
    int choice = run_menu(layer, menu);
    title.clear();

    if(choice == 0 && save::load(session.state))
    {
        respawn_enemies(session.state);
        session.loaded_from_save = true;
        session.battle_symbol = -1;
        session.invulnerable_frames = 0;
        fade_out(20);
        return scene_type::world;
    }

    fade_out(20);
    return scene_type::title;
}

}
