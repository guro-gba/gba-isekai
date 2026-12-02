#ifndef IK_SAVE_H
#define IK_SAVE_H

#include "ik_game_state.h"

namespace ik::save
{
    // Returns true if SRAM contains a valid save (magic, version and checksum match).
    [[nodiscard]] bool exists();

    // Loads the save into state. Returns false (leaving state untouched) if there's no valid save.
    bool load(game_state& state);

    void write(const game_state& state);

    void erase();
}

#endif
