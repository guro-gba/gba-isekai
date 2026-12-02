#ifndef IK_SCENES_H
#define IK_SCENES_H

#include "ik_game_state.h"

namespace ik
{
    [[nodiscard]] scene_type title_scene(session& session);
    [[nodiscard]] scene_type intro_scene(session& session);
    [[nodiscard]] scene_type world_scene(session& session);
    [[nodiscard]] scene_type battle_scene(session& session);
    [[nodiscard]] scene_type game_over_scene(session& session);
}

#endif
