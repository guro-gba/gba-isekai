#ifndef IK_UI_H
#define IK_UI_H

#include "bn_core.h"
#include "bn_color.h"
#include "bn_keypad.h"
#include "bn_optional.h"
#include "bn_regular_bg_map_ptr.h"
#include "bn_regular_bg_ptr.h"
#include "bn_sprite_item.h"
#include "bn_sprite_palette_item.h"
#include "bn_sprite_ptr.h"
#include "bn_sprite_text_generator.h"
#include "bn_string_view.h"
#include "bn_unique_ptr.h"
#include "bn_vector.h"

#include "bn_regular_bg_map_cell.h"
#include "bn_regular_bg_map_item.h"

namespace ik
{

// Text sprites vector used everywhere in the UI.
using text_sprites = bn::vector<bn::sprite_ptr, 40>;

enum class text_color
{
    white,
    yellow,
    grey,
    pink,
    green,
    red,
    blue,
};

enum class bar_kind
{
    hp,
    mp,
    exp,
};

// Dynamic background layer used to draw anime style translucent windows and gauges.
class window_layer
{

public:
    static constexpr int columns = 32;
    static constexpr int rows = 32;

    explicit window_layer(int priority = 0);

    void clear();

    void clear_rect(int x, int y, int width, int height);

    // Coordinates and sizes in 8x8 tiles.
    void draw_window(int x, int y, int width, int height);

    void draw_bar(int x, int y, int tiles, int value, int max_value, bar_kind kind);

    // Sets a raw UI tile (see build_ui() in tools/gen_assets.py for the tile ids).
    void set_tile(int x, int y, int tile)
    {
        _set(x, y, tile);
    }

    // Uploads the changes to VRAM.
    void commit();

    [[nodiscard]] bn::regular_bg_ptr& bg()
    {
        return _bg;
    }

private:
    struct cells_data
    {
        alignas(int) bn::regular_bg_map_cell cells[columns * rows];
    };

    bn::unique_ptr<cells_data> _cells;
    bn::regular_bg_map_item _map_item;
    bn::regular_bg_ptr _bg;
    bn::regular_bg_map_ptr _map;

    void _set(int x, int y, int tile);
};

// Global text helpers (8x16 variable width font).
void init_text();

[[nodiscard]] bn::sprite_text_generator& text_generator();

// Prints text with its top left corner at the given screen pixel position (0..239, 0..159).
void print(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
           text_color color = text_color::white);

void print_centered(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                    text_color color = text_color::white);

void print_right(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                 text_color color = text_color::white);

[[nodiscard]] int text_width(const bn::string_view& text);

// Small 8x8 font variants (used by compact panels).
void print_small(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                 text_color color = text_color::white);

void print_small_right(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                       text_color color = text_color::white);

// Converts screen pixel coordinates (top left origin) to Butano coordinates (center origin).
[[nodiscard]] constexpr int sx(int x)
{
    return x - 120;
}

[[nodiscard]] constexpr int sy(int y)
{
    return y - 80;
}

// Screen fades (blocking).
void fade_out(int frames, bn::color color = bn::color(0, 0, 0));
void fade_in(int frames, bn::color color = bn::color(0, 0, 0));
void set_fade(bn::color color, int step, int frames);
void clear_fade();

// Waits the given amount of frames.
void wait(int frames);

struct menu_spec
{
    int x = 0;              // Window position and width in tiles.
    int y = 0;
    int width = 8;
    const bn::string_view* items = nullptr;
    int count = 0;
    uint32_t disabled_mask = 0;
    bool cancelable = true;
    int initial = 0;
    bool keep_window = false;   // Don't clear the window when the menu ends.
};

// Runs a vertical menu inside a window. Returns the selected index or -1 if canceled.
// update() is called once per frame (use it to keep animations running).
template<typename Update>
int run_menu(window_layer& layer, const menu_spec& spec, Update&& update);

int run_menu(window_layer& layer, const menu_spec& spec);

// Yes / No prompt at the given tile position. Returns true for yes.
bool ask_yes_no(window_layer& layer, int x, int y);

struct dialog_spec
{
    const bn::string_view* pages = nullptr;   // Each page has up to 2 lines separated by '\n'.
    int count = 0;
    const bn::sprite_item* portrait = nullptr;
    bn::string_view speaker;
};

// Shows a typewriter dialog box at the bottom of the screen (blocking).
template<typename Update>
void show_dialog(window_layer& layer, const dialog_spec& spec, Update&& update);

void show_dialog(window_layer& layer, const dialog_spec& spec);

void show_message(window_layer& layer, const bn::string_view& text);

// Internal helpers used by the templates below.
namespace detail
{
    [[nodiscard]] bn::sprite_ptr create_cursor();
    [[nodiscard]] bn::sprite_ptr create_page_arrow();
    void set_page_arrow_frame(bn::sprite_ptr& arrow, int frame);
    [[nodiscard]] int line_count(const bn::string_view& page);
    [[nodiscard]] bn::string_view line(const bn::string_view& page, int index);
}

// ---------------------------------------------------------------------------------------------------------------------

template<typename Update>
int run_menu(window_layer& layer, const menu_spec& spec, Update&& update)
{
    int height = spec.count * 2 + 2;
    layer.draw_window(spec.x, spec.y, spec.width, height);
    layer.commit();

    text_sprites sprites;
    int text_x = spec.x * 8 + 16;

    for(int index = 0; index < spec.count; ++index)
    {
        bool disabled = spec.disabled_mask & (1u << index);
        print(text_x, spec.y * 8 + 8 + index * 16, spec.items[index], sprites,
              disabled ? text_color::grey : text_color::white);
    }

    bn::sprite_ptr cursor = detail::create_cursor();
    int selected = spec.initial;
    int counter = 0;
    int result = -1;

    while(true)
    {
        if(counter == 0)
        {
            // Ignore the key press that opened the menu.
        }
        else if(bn::keypad::up_pressed())
        {
            selected = (selected + spec.count - 1) % spec.count;
        }
        else if(bn::keypad::down_pressed())
        {
            selected = (selected + 1) % spec.count;
        }
        else if(bn::keypad::a_pressed())
        {
            if(! (spec.disabled_mask & (1u << selected)))
            {
                result = selected;
                break;
            }
        }
        else if(spec.cancelable && bn::keypad::b_pressed())
        {
            result = -1;
            break;
        }

        ++counter;

        int bob = (counter / 8) % 2;
        cursor.set_position(sx(spec.x * 8 + 6 + bob), sy(spec.y * 8 + 12 + selected * 16));
        update();
        bn::core::update();
    }

    if(! spec.keep_window)
    {
        layer.clear_rect(spec.x, spec.y, spec.width, height);
        layer.commit();
    }

    return result;
}

template<typename Update>
void show_dialog(window_layer& layer, const dialog_spec& spec, Update&& update)
{
    constexpr int box_y = 13;
    bool has_portrait = spec.portrait != nullptr;
    int text_x = 12;

    layer.draw_window(0, box_y, 30, 7);

    bn::optional<bn::sprite_ptr> portrait;

    if(has_portrait)
    {
        // Visual novel style: the bust stands on top of the text box.
        portrait = spec.portrait->create_sprite(sx(8 + 32), sy(box_y * 8 - 32));
        portrait->set_bg_priority(0);
        portrait->set_z_order(10);
    }

    if(! spec.speaker.empty())
    {
        int name_w = (text_width(spec.speaker) + 23) / 8;
        int name_x = has_portrait ? 10 : 1;
        layer.draw_window(name_x, box_y - 4, name_w, 4);
    }

    layer.commit();

    text_sprites name_sprites;

    if(! spec.speaker.empty())
    {
        int name_x = has_portrait ? 10 : 1;
        print(name_x * 8 + 8, (box_y - 3) * 8, spec.speaker, name_sprites, text_color::pink);
    }

    bn::sprite_ptr arrow = detail::create_page_arrow();
    arrow.set_visible(false);
    arrow.set_position(sx(224), sy(150));

    for(int page_index = 0; page_index < spec.count; ++page_index)
    {
        const bn::string_view& page = spec.pages[page_index];
        int lines = detail::line_count(page);
        text_sprites line_sprites[2];
        int shown_chars[2] = { 0, 0 };
        int current_line = 0;
        int counter = 0;
        bool done = false;

        while(! done)
        {
            ++counter;

            if(current_line < lines)
            {
                bool skip = counter > 1 && (bn::keypad::a_pressed() || bn::keypad::b_pressed());
                bn::string_view current = detail::line(page, current_line);
                int target = skip ? current.size() : bn::min(current.size(), shown_chars[current_line] + 1);

                if(skip)
                {
                    // Reveal everything.
                    for(int line_index = current_line; line_index < lines; ++line_index)
                    {
                        bn::string_view text = detail::line(page, line_index);
                        line_sprites[line_index].clear();
                        print(text_x, (box_y + 1) * 8 + line_index * 16 + 2, text, line_sprites[line_index]);
                        shown_chars[line_index] = text.size();
                    }

                    current_line = lines;
                }
                else if(counter % 2 == 0)
                {
                    shown_chars[current_line] = target;
                    line_sprites[current_line].clear();
                    print(text_x, (box_y + 1) * 8 + current_line * 16 + 2, current.substr(0, target),
                          line_sprites[current_line]);

                    if(target >= current.size())
                    {
                        ++current_line;
                    }
                }
            }
            else
            {
                arrow.set_visible(true);
                detail::set_page_arrow_frame(arrow, (counter / 12) % 2);

                if(counter > 1 && (bn::keypad::a_pressed() || bn::keypad::b_pressed()))
                {
                    done = true;
                }
            }

            update();
            bn::core::update();
        }

        arrow.set_visible(false);
    }

    layer.clear_rect(0, box_y - 4, 30, 11);
    layer.commit();
}

}

#endif
