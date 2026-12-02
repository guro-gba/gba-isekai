#include "bn_bg_palettes.h"
#include "bn_random.h"
#include "bn_sprite_ptr.h"

#include "bn_sprite_items_fx_heal.h"
#include "bn_sprite_items_portrait_goddess.h"
#include "bn_sprite_items_portrait_hero.h"

#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

scene_type intro_scene(session& session)
{
    // A soft white "heaven" void with drifting sparkles.
    bn::bg_palettes::set_transparent_color(bn::color(26, 24, 31));
    window_layer layer(0);

    bn::random random;
    bn::vector<bn::sprite_ptr, 12> sparkles;

    for(int index = 0; index < 12; ++index)
    {
        bn::sprite_ptr sprite = bn::sprite_items::fx_heal.create_sprite(
                    sx(random.get_int(240)), sy(random.get_int(100)), index % 4);
        sprite.set_bg_priority(1);
        sparkles.push_back(sprite);
    }

    int counter = 0;
    auto update = [&]{
        ++counter;

        for(int index = 0; index < sparkles.size(); ++index)
        {
            bn::sprite_ptr& sprite = sparkles[index];
            sprite.set_y(sprite.y() - bn::fixed(1) / 4);

            if(sprite.y() < -88)
            {
                sprite.set_position(sx(random.get_int(240)), 0);
            }

            if((counter + index * 5) % 10 == 0)
            {
                sprite.set_tiles(bn::sprite_items::fx_heal.tiles_item(), (counter / 10 + index) % 4);
            }
        }
    };

    fade_in(30, bn::color(31, 31, 31));

    struct line
    {
        bool goddess;
        bn::string_view text;
    };

    constexpr line script[] = {
        { false, "...Huh? Where am I?\nWasn't I just walking home?" },
        { true, "Welcome, Kaito. I am Lumina,\ngoddess of the world of Elnora." },
        { true, "I'm sorry to tell you this...\nA runaway truck ended your life." },
        { false, "Truck-kun?! Seriously?!\nThat's such a cliche..." },
        { true, "As an apology, I will reincarnate\nyou in my world, with a gift." },
        { true, "You will find that magic comes\neasily to you. Fire... and healing." },
        { true, "But beware. A stone golem has\nawoken in the northeast ruins." },
        { true, "Grow stronger, then defeat it.\nPray at my crystals to rest." },
        { false, "A real isekai adventure...\nAlright, leave it to me!" },
    };

    for(const line& current : script)
    {
        dialog_spec spec;
        spec.pages = &current.text;
        spec.count = 1;
        spec.portrait = current.goddess ? &bn::sprite_items::portrait_goddess : &bn::sprite_items::portrait_hero;
        spec.speaker = current.goddess ? "Lumina" : "Kaito";
        show_dialog(layer, spec, update);
    }

    session.state.flags |= flag::intro_seen;
    fade_out(40, bn::color(31, 31, 31));
    return scene_type::world;
}

}
