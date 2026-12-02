// Opening: Kaito's last walk home (three full screen illustrations with narration), then his meeting with the
// goddess Lumina while the camera slowly pans up her full body portrait.

#include "bn_bg_palettes.h"
#include "bn_regular_bg_item.h"
#include "bn_regular_bg_ptr.h"

#include "bn_regular_bg_items_cut_impact.h"
#include "bn_regular_bg_items_cut_truck.h"
#include "bn_regular_bg_items_cut_walk.h"
#include "bn_regular_bg_items_goddess_tall.h"

#include "ik_scenes.h"
#include "ik_ui.h"

namespace ik
{

namespace
{
    void narrate(window_layer& layer, const bn::string_view* pages, int count)
    {
        dialog_spec spec;
        spec.pages = pages;
        spec.count = count;
        show_dialog(layer, spec);
    }

    void cutscene()
    {
        bn::bg_palettes::set_transparent_color(bn::color(1, 1, 2));
        window_layer layer(0);

        {
            bn::regular_bg_ptr image = bn::regular_bg_items::cut_walk.create_bg(8, 48);
            image.set_priority(2);
            fade_in(40);

            constexpr bn::string_view pages[] = {
                "Kaito Sato, seventeen years old.\nAn ordinary high school student.",
                "Walking home at sunset, eyes on\nhis phone, like any other day...",
            };
            narrate(layer, pages, 2);
            fade_out(20);
        }

        {
            bn::regular_bg_ptr image = bn::regular_bg_items::cut_truck.create_bg(8, 48);
            image.set_priority(2);
            fade_in(8, bn::color(31, 31, 31));

            constexpr bn::string_view pages[] = {
                "...He never saw the light turn red.",
                "HONK!! Screeching brakes.\nA white delivery truck.",
            };
            narrate(layer, pages, 2);
        }

        {
            bn::regular_bg_ptr image = bn::regular_bg_items::cut_impact.create_bg(8, 48);
            image.set_priority(2);

            // Flash.
            for(int flash = 0; flash < 3; ++flash)
            {
                set_fade(bn::color(31, 31, 31), 4, 4);
                wait(3);
                clear_fade();
                wait(3);
            }

            wait(30);

            constexpr bn::string_view pages[] = {
                "And then, everything went white.",
            };
            narrate(layer, pages, 1);
            fade_out(60, bn::color(31, 31, 31));
        }
    }

    void goddess()
    {
        bn::bg_palettes::set_transparent_color(bn::color(31, 30, 31));
        window_layer layer(0);

        // 256x512 background with 288 pixels of art: scroll from her gown (y 128) up to her face (y 0).
        bn::regular_bg_ptr image = bn::regular_bg_items::goddess_tall.create_bg(0, 176 - 128);
        image.set_priority(2);
        bn::fixed scroll = 128;

        auto update = [&]{
            if(scroll > 0)
            {
                scroll -= bn::fixed(0.16);

                if(scroll < 0)
                {
                    scroll = 0;
                }

                image.set_y(176 - scroll);
            }
        };

        for(int step = 39; step >= 0; --step)
        {
            set_fade(bn::color(31, 31, 31), step, 40);
            update();
            bn::core::update();
        }

        struct line
        {
            bool goddess;
            bn::string_view text;
        };

        constexpr line script[] = {
            { false, "...Where am I? Is this heaven?\nAm I... dead?" },
            { true, "Welcome, Kaito Sato. I am Lumina,\ngoddess of the world of Elnora." },
            { true, "I'm afraid that truck ended your\nlife on Earth. I'm so sorry." },
            { false, "Truck-kun?! Seriously?!\nThat's such a cliche..." },
            { true, "Your old body is gone. But in my\nworld, a boy has just passed away." },
            { true, "An orphan in the town of Haruna.\nCold, hungry and all alone." },
            { true, "His soul has moved on. If you\nwish, his body can carry yours." },
            { false, "Reincarnated as a street kid...\nNot exactly a hero's start." },
            { true, "Every hero starts somewhere.\nAnd you will have my gift:" },
            { true, "In Elnora, you will grow with\nevery skill you practice." },
            { true, "But beware. A stone golem has\nwoken in the ruins east of town." },
            { true, "Live well, Kaito. Pray at my\ncrystals whenever you need rest." },
            { false, "A second life, huh...\nAlright. Leave it to me!" },
        };

        for(const line& current : script)
        {
            dialog_spec spec;
            spec.pages = &current.text;
            spec.count = 1;
            spec.speaker = current.goddess ? "Lumina" : "Kaito";
            show_dialog(layer, spec, update);
        }

        fade_out(60, bn::color(31, 31, 31));
        wait(20);
        set_fade(bn::color(0, 0, 0), 1, 1);
    }
}

scene_type intro_scene(session& session)
{
    cutscene();
    goddess();
    session.state.flags |= flag::intro_seen;
    return scene_type::world;
}

}
