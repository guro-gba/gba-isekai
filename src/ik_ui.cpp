#include "ik_ui.h"

#include "bn_bg_palettes.h"
#include "bn_bg_tiles.h"
#include "bn_blending.h"
#include "bn_memory.h"
#include "bn_regular_bg_item.h"
#include "bn_regular_bg_map_cell_info.h"
#include "bn_sprite_palettes.h"

#include "bn_bg_palette_items_ui_palette.h"
#include "bn_regular_bg_tiles_items_ui_tiles.h"
#include "bn_sprite_items_cursor.h"
#include "bn_sprite_items_target_arrow.h"
#include "bn_sprite_palette_items_font_pal_blue.h"
#include "bn_sprite_palette_items_font_pal_green.h"
#include "bn_sprite_palette_items_font_pal_grey.h"
#include "bn_sprite_palette_items_font_pal_pink.h"
#include "bn_sprite_palette_items_font_pal_red.h"
#include "bn_sprite_palette_items_font_pal_white.h"
#include "bn_sprite_palette_items_font_pal_yellow.h"

#include "ik_font_8x16_sprite_font.h"
#include "ik_font_8x8_sprite_font.h"

namespace ik
{

namespace
{
    // UI tile indices (see build_ui() in tools/gen_assets.py).
    constexpr int tile_empty = 0;
    constexpr int tile_tl = 1;
    constexpr int tile_t = 2;
    constexpr int tile_tr = 3;
    constexpr int tile_l = 4;
    constexpr int tile_fill = 5;
    constexpr int tile_r = 6;
    constexpr int tile_bl = 7;
    constexpr int tile_b = 8;
    constexpr int tile_br = 9;
    constexpr int tile_hp_bar = 10;
    constexpr int tile_mp_bar = 19;
    constexpr int tile_exp_bar = 28;
    constexpr int tile_bar_cap_l = 37;
    constexpr int tile_bar_cap_r = 38;

    bn::optional<bn::sprite_text_generator> global_text_generator;
    bn::optional<bn::sprite_text_generator> small_text_generator;

    const bn::sprite_palette_item& palette_for(text_color color)
    {
        switch(color)
        {

        case text_color::yellow:
            return bn::sprite_palette_items::font_pal_yellow;

        case text_color::grey:
            return bn::sprite_palette_items::font_pal_grey;

        case text_color::pink:
            return bn::sprite_palette_items::font_pal_pink;

        case text_color::green:
            return bn::sprite_palette_items::font_pal_green;

        case text_color::red:
            return bn::sprite_palette_items::font_pal_red;

        case text_color::blue:
            return bn::sprite_palette_items::font_pal_blue;

        default:
            return bn::sprite_palette_items::font_pal_white;
        }
    }

    bn::regular_bg_ptr create_window_bg(bn::regular_bg_map_item& map_item, int priority)
    {
        bn::regular_bg_item item(bn::regular_bg_tiles_items::ui_tiles, bn::bg_palette_items::ui_palette, map_item);
        bn::regular_bg_ptr result = item.create_bg(8, 48);
        result.set_priority(priority);
        result.set_blending_enabled(true);
        bn::blending::set_transparency_alpha(0.8);
        return result;
    }
}

window_layer::window_layer(int priority) :
    _cells(new cells_data()),
    _map_item(_cells->cells[0], bn::size(columns, rows)),
    _bg(create_window_bg(_map_item, priority)),
    _map(_bg.map())
{
    clear();
    commit();
}

void window_layer::clear()
{
    bn::memory::clear(_cells->cells);
}

void window_layer::clear_rect(int x, int y, int width, int height)
{
    for(int row = y; row < y + height; ++row)
    {
        for(int column = x; column < x + width; ++column)
        {
            _set(column, row, tile_empty);
        }
    }
}

void window_layer::draw_window(int x, int y, int width, int height)
{
    for(int row = 0; row < height; ++row)
    {
        for(int column = 0; column < width; ++column)
        {
            int tile = tile_fill;
            bool top = row == 0;
            bool bottom = row == height - 1;
            bool left = column == 0;
            bool right = column == width - 1;

            if(top)
            {
                tile = left ? tile_tl : (right ? tile_tr : tile_t);
            }
            else if(bottom)
            {
                tile = left ? tile_bl : (right ? tile_br : tile_b);
            }
            else if(left)
            {
                tile = tile_l;
            }
            else if(right)
            {
                tile = tile_r;
            }

            _set(x + column, y + row, tile);
        }
    }
}

void window_layer::draw_bar(int x, int y, int tiles, int value, int max_value, bar_kind kind)
{
    int base = kind == bar_kind::hp ? tile_hp_bar : (kind == bar_kind::mp ? tile_mp_bar : tile_exp_bar);
    int total = tiles * 8;
    int filled = max_value > 0 ? (value * total + max_value - 1) / max_value : 0;
    filled = bn::clamp(filled, 0, total);

    _set(x - 1, y, tile_bar_cap_l);

    for(int index = 0; index < tiles; ++index)
    {
        int pixels = bn::clamp(filled - index * 8, 0, 8);
        _set(x + index, y, base + pixels);
    }

    _set(x + tiles, y, tile_bar_cap_r);
}

void window_layer::commit()
{
    _map.reload_cells_ref();
}

void window_layer::_set(int x, int y, int tile)
{
    if(x < 0 || x >= columns || y < 0 || y >= rows)
    {
        return;
    }

    bn::regular_bg_map_cell& cell = _cells->cells[_map_item.cell_index(x, y)];
    bn::regular_bg_map_cell_info info(cell);
    info.set_tile_index(tile);
    info.set_palette_id(0);
    cell = info.cell();
}

void init_text()
{
    global_text_generator.emplace(variable_8x16_sprite_font);
    global_text_generator->set_bg_priority(0);
    global_text_generator->set_z_order(-10);
    small_text_generator.emplace(variable_8x8_sprite_font);
    small_text_generator->set_bg_priority(0);
    small_text_generator->set_z_order(-10);
}

bn::sprite_text_generator& text_generator()
{
    return *global_text_generator;
}

void print(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output, text_color color)
{
    bn::sprite_text_generator& generator = *global_text_generator;
    generator.set_palette_item(palette_for(color));
    generator.set_left_alignment();
    // generate_top_left() works in screen coordinates (top left origin).
    generator.generate_top_left(x, y, text, output);
}

void print_centered(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                    text_color color)
{
    print(x - text_width(text) / 2, y, text, output, color);
}

void print_right(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output, text_color color)
{
    print(x - text_width(text), y, text, output, color);
}

void print_small(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output, text_color color)
{
    bn::sprite_text_generator& generator = *small_text_generator;
    generator.set_palette_item(palette_for(color));
    generator.set_left_alignment();
    generator.generate_top_left(x, y, text, output);
}

void print_small_right(int x, int y, const bn::string_view& text, bn::ivector<bn::sprite_ptr>& output,
                       text_color color)
{
    print_small(x - small_text_generator->width(text), y, text, output, color);
}

int text_width(const bn::string_view& text)
{
    return global_text_generator->width(text);
}

void set_fade(bn::color color, int step, int frames)
{
    bn::fixed intensity = bn::fixed(step) / frames;
    bn::bg_palettes::set_fade(color, intensity);
    bn::sprite_palettes::set_fade(color, intensity);
}

void clear_fade()
{
    bn::bg_palettes::set_fade_intensity(0);
    bn::sprite_palettes::set_fade_intensity(0);
}

void fade_out(int frames, bn::color color)
{
    for(int step = 1; step <= frames; ++step)
    {
        set_fade(color, step, frames);
        bn::core::update();
    }
}

void fade_in(int frames, bn::color color)
{
    for(int step = frames - 1; step >= 0; --step)
    {
        set_fade(color, step, frames);
        bn::core::update();
    }
}

void wait(int frames)
{
    for(int index = 0; index < frames; ++index)
    {
        bn::core::update();
    }
}

int run_menu(window_layer& layer, const menu_spec& spec)
{
    return run_menu(layer, spec, []{});
}

bool ask_yes_no(window_layer& layer, int x, int y)
{
    constexpr bn::string_view items[] = { "Yes", "No" };
    menu_spec spec;
    spec.x = x;
    spec.y = y;
    spec.width = 6;
    spec.items = items;
    spec.count = 2;
    return run_menu(layer, spec) == 0;
}

void show_dialog(window_layer& layer, const dialog_spec& spec)
{
    show_dialog(layer, spec, []{});
}

void show_message(window_layer& layer, const bn::string_view& text)
{
    dialog_spec spec;
    spec.pages = &text;
    spec.count = 1;
    show_dialog(layer, spec);
}

namespace detail
{
    bn::sprite_ptr create_cursor()
    {
        bn::sprite_ptr result = bn::sprite_items::cursor.create_sprite(0, 0);
        result.set_bg_priority(0);
        result.set_z_order(-20);
        return result;
    }

    bn::sprite_ptr create_page_arrow()
    {
        bn::sprite_ptr result = bn::sprite_items::target_arrow.create_sprite(0, 0);
        result.set_bg_priority(0);
        result.set_z_order(-20);
        return result;
    }

    void set_page_arrow_frame(bn::sprite_ptr& arrow, int frame)
    {
        arrow.set_tiles(bn::sprite_items::target_arrow.tiles_item(), frame);
    }

    int line_count(const bn::string_view& page)
    {
        int result = page.empty() ? 0 : 1;

        for(char character : page)
        {
            if(character == '\n')
            {
                ++result;
            }
        }

        return bn::min(result, 2);
    }

    bn::string_view line(const bn::string_view& page, int index)
    {
        int start = 0;
        int current = 0;
        int size = page.size();

        for(int position = 0; position < size; ++position)
        {
            if(page[position] == '\n')
            {
                if(current == index)
                {
                    return page.substr(start, position - start);
                }

                ++current;
                start = position + 1;
            }
        }

        return current == index ? page.substr(start) : bn::string_view();
    }
}

}
