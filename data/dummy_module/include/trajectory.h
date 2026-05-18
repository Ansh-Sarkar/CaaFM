#ifndef TRAJECTORY_H
#define TRAJECTORY_H

#include "nav_types.h"

/**
 * @brief Initialize trajectory planner state.
 */
void trajectory_init(void);

/**
 * @brief Update trajectory based on latest navigation state.
 *
 * @param[in] nav_state Current navigation state.
 */
void trajectory_update(const NavState_t * nav_state);

/**
 * @brief Compute waypoint at index into output point.
 *
 * @param[in] index Waypoint index.
 * @param[out] out_point Output waypoint.
 * @return 0 on success, negative on error.
 */
nav_int32_t trajectory_compute_waypoint(nav_uint16_t index, TrajectoryPoint_t * out_point);

/**
 * @brief Validate trajectory set against safety constraints.
 *
 * @return 1 for valid, 0 for invalid.
 */
nav_uint8_t trajectory_validate(void);

#endif /* TRAJECTORY_H */
