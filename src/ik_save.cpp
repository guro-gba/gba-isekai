#include "ik_save.h"

#include "bn_sram.h"

namespace ik::save
{

namespace
{
    constexpr char magic[8] = { 'I', 'K', 'C', 'H', 'R', 'O', 'N', '1' };
    constexpr uint32_t version = 3;     // 2: skills replace character levels. 3: skills start at level 0.

    struct save_block
    {
        char magic[8];
        uint32_t version;
        uint32_t size;
        game_state state;
        uint32_t checksum;
    };

    // FNV-1a over the state bytes.
    uint32_t checksum(const game_state& state)
    {
        const auto* bytes = reinterpret_cast<const uint8_t*>(&state);
        uint32_t hash = 2166136261u;

        for(unsigned index = 0; index < sizeof(game_state); ++index)
        {
            hash ^= bytes[index];
            hash *= 16777619u;
        }

        return hash;
    }

    bool read_valid(save_block& block)
    {
        bn::sram::read(block);

        for(int index = 0; index < 8; ++index)
        {
            if(block.magic[index] != magic[index])
            {
                return false;
            }
        }

        return block.version == version && block.size == sizeof(game_state) &&
                block.checksum == checksum(block.state);
    }
}

bool exists()
{
    save_block block;
    return read_valid(block);
}

bool load(game_state& state)
{
    save_block block;

    if(! read_valid(block))
    {
        return false;
    }

    state = block.state;
    return true;
}

void write(const game_state& state)
{
    save_block block{};

    for(int index = 0; index < 8; ++index)
    {
        block.magic[index] = magic[index];
    }

    block.version = version;
    block.size = sizeof(game_state);
    block.state = state;
    block.checksum = checksum(state);
    bn::sram::write(block);
}

void erase()
{
    bn::sram::clear(int(sizeof(save_block)));
}

}
