#include "bn_bg_palettes.h"
#include "bn_core.h"

#include "ik_scenes.h"
#include "ik_ui.h"

int main()
{
    bn::core::init();
    bn::bg_palettes::set_transparent_color(bn::color(3, 2, 6));
    ik::init_text();

    ik::session& session = ik::current_session();
    ik::scene_type next = ik::scene_type::title;

    while(true)
    {
        switch(next)
        {

        case ik::scene_type::title:
            next = ik::title_scene(session);
            break;

        case ik::scene_type::intro:
            next = ik::intro_scene(session);
            break;

        case ik::scene_type::world:
            next = ik::world_scene(session);
            break;

        case ik::scene_type::battle:
            next = ik::battle_scene(session);
            break;

        case ik::scene_type::game_over:
            next = ik::game_over_scene(session);
            break;

        default:
            next = ik::scene_type::title;
            break;
        }
    }
}
