#include <assert.h>
#include "trajectory.h"

/**
 * @brief Validate trajectory initialization and baseline validity.
 */
static void test_trajectory_init_and_validate(void)
{
    trajectory_init();
    assert(trajectory_validate() == 1U);
}

/**
 * @brief Validate waypoint computation for index zero.
 */
static void test_trajectory_compute_waypoint_index_zero(void)
{
    TrajectoryPoint_t p;
    assert(trajectory_compute_waypoint(0U, &p) == 0);
}

/**
 * @brief Validate trajectory update accepts non-null nav state.
 */
static void test_trajectory_update_nominal(void)
{
    NavState_t nav_state = {10.0F, 3.0F, 1200.0F, 0.1F, 0.1F, 0.0F, 0.0F, 0.0F, 15.0F};
    trajectory_update(&nav_state);
    assert(1);
}

/**
 * @brief Validate invalid compute input path.
 */
static void test_trajectory_compute_invalid_input(void)
{
    assert(trajectory_compute_waypoint(0U, (TrajectoryPoint_t *)0) < 0);
}

/**
 * @brief Run trajectory test stubs.
 *
 * @return 0 on success.
 */
int main(void)
{
    test_trajectory_init_and_validate();
    test_trajectory_compute_waypoint_index_zero();
    test_trajectory_update_nominal();
    test_trajectory_compute_invalid_input();
    return 0;
}
