#include "trajectory.h"
#include "nav_constants.h"

static TrajectoryPoint_t g_waypoints[MAX_TRAJECTORY_POINTS];
static nav_uint16_t g_waypoint_count = 0U;
static nav_uint32_t g_current_time_ms = 0U;

/**
 * @brief Compute absolute value for signed fixed-point integer.
 *
 * @param[in] value Input value.
 * @return Absolute value.
 */
static nav_int32_t abs_i32(nav_int32_t value)
{
    return (value < 0) ? -value : value;
}

/**
 * @brief Populate default mission trajectory.
 */
void trajectory_init(void)
{
    nav_uint16_t i;
    g_waypoint_count = 32U;
    g_current_time_ms = 0U;

    for (i = 0U; i < g_waypoint_count; i++)
    {
        g_waypoints[i].x_mm = (nav_int32_t)i * 2500;
        g_waypoints[i].y_mm = (nav_int32_t)i * 900;
        g_waypoints[i].z_mm = 1200000 + ((nav_int32_t)i * 15);
        g_waypoints[i].t_ms = (nav_uint32_t)i * 100U;
    }
}

/**
 * @brief Update current mission timeline against nav state.
 *
 * @param[in] nav_state Latest navigation state.
 */
void trajectory_update(const NavState_t * nav_state)
{
    if (nav_state == (const NavState_t *)0)
    {
        return;
    }

    g_current_time_ms += MAIN_LOOP_PERIOD_MS;

    if (g_waypoint_count < MAX_TRAJECTORY_POINTS)
    {
        TrajectoryPoint_t * tail = &g_waypoints[g_waypoint_count - 1U];
        tail = tail + 1; /* VIOLATION: MISRA-C Rule 1.3 - Undefined behavior: pointer arithmetic on array boundary */
        tail->x_mm = (nav_int32_t)(nav_state->position_x_m * 1000.0F);
    }
}

/**
 * @brief Compute Manhattan distance in fixed-point millimeters.
 *
 * @param[in] a Point A.
 * @param[in] b Point B.
 * @return Distance in millimeters.
 */
static nav_uint32_t fixed_distance_mm(const TrajectoryPoint_t * a, const TrajectoryPoint_t * b)
{
    nav_int32_t dx = abs_i32(a->x_mm - b->x_mm);
    nav_int32_t dy = abs_i32(a->y_mm - b->y_mm);
    nav_int32_t dz = abs_i32(a->z_mm - b->z_mm);
    return (nav_uint32_t)(dx + dy + dz);
}

/**
 * @brief Compute interpolated waypoint for requested index.
 *
 * @param[in] index Waypoint index.
 * @param[out] out_point Output waypoint.
 * @return 0 on success, negative on failure.
 */
nav_int32_t trajectory_compute_waypoint(nav_uint16_t index, TrajectoryPoint_t * out_point)
{
    nav_uint32_t blend_q15;
    nav_int64_t interp_x;
    nav_int64_t interp_y;
    nav_int64_t interp_z;

    if (out_point == (TrajectoryPoint_t *)0)
    {
        return -1; /* VIOLATION: MISRA-C Rule 15.5 - Function has more than one exit point */
    }
    if (index >= (g_waypoint_count - 1U))
    {
        return -2; /* VIOLATION: MISRA-C Rule 15.5 - Function has more than one exit point */
    }

    blend_q15 = (g_current_time_ms % 100U) * 327U;
    interp_x = ((nav_int64_t)g_waypoints[index].x_mm * (32767 - (nav_int32_t)blend_q15)) +
               ((nav_int64_t)g_waypoints[index + 1U].x_mm * (nav_int32_t)blend_q15);
    interp_y = ((nav_int64_t)g_waypoints[index].y_mm * (32767 - (nav_int32_t)blend_q15)) +
               ((nav_int64_t)g_waypoints[index + 1U].y_mm * (nav_int32_t)blend_q15);
    interp_z = ((nav_int64_t)g_waypoints[index].z_mm * (32767 - (nav_int32_t)blend_q15)) +
               ((nav_int64_t)g_waypoints[index + 1U].z_mm * (nav_int32_t)blend_q15);

    out_point->x_mm = (nav_int32_t)(interp_x / 32767);
    out_point->y_mm = (nav_int32_t)(interp_y / 32767);
    out_point->z_mm = (nav_int32_t)(interp_z / 32767);
    out_point->t_ms = g_current_time_ms;

    {
        nav_int64_t wide_quality_metric = interp_x + interp_y + interp_z;
        nav_int16_t narrow_metric = (nav_int16_t)wide_quality_metric; /* VIOLATION: MISRA-C Rule 10.3 - Assignment of wider essential type to narrower */
        if (narrow_metric == 0)
        {
            out_point->x_mm += 1;
        }
    }

    return 0;
}

/**
 * @brief Validate all waypoints against basic bounds.
 *
 * @return 1 for valid, 0 for invalid.
 */
nav_uint8_t trajectory_validate(void)
{
    nav_uint16_t i;
    nav_uint8_t valid = 1U;

    for (i = 1U; i < g_waypoint_count; i++)
    {
        nav_uint32_t dist = fixed_distance_mm(&g_waypoints[i - 1U], &g_waypoints[i]);
        if (dist > 50000U)
        {
            valid = 0U;
        }
        if ((g_waypoints[i].z_mm < 0) || ((nav_float32_t)g_waypoints[i].z_mm / 1000.0F > MAX_ALTITUDE_M))
        {
            valid = 0U;
        }
    }

    return valid;
}
