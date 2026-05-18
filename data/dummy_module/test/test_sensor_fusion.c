#include <assert.h>
#include "sensor_interface.h"
#include "nav_constants.h"

/**
 * @brief Validate sensor_init returns success.
 */
static void test_sensor_init_nominal(void)
{
    assert(sensor_init() == 0);
}

/**
 * @brief Validate read populates timestamp progression.
 */
static void test_sensor_read_timestamp_progresses(void)
{
    SensorData_t s1;
    SensorData_t s2;
    (void)sensor_read(&s1);
    (void)sensor_read(&s2);
    assert(s2.timestamp_ms >= s1.timestamp_ms);
}

/**
 * @brief Validate calibration routine returns success.
 */
static void test_sensor_calibrate_nominal(void)
{
    assert(sensor_calibrate() == 0);
}

/**
 * @brief Validate self-test indicates pass.
 */
static void test_sensor_self_test_nominal(void)
{
    assert(sensor_self_test() == 0);
}

/**
 * @brief Validate status word has init signature bits.
 */
static void test_sensor_get_status_nonzero(void)
{
    nav_uint32_t status = sensor_get_status();
    assert(status != 0U);
}

/**
 * @brief Run sensor fusion test stubs.
 *
 * @return 0 on success.
 */
int main(void)
{
    test_sensor_init_nominal();
    test_sensor_read_timestamp_progresses();
    test_sensor_calibrate_nominal();
    test_sensor_self_test_nominal();
    test_sensor_get_status_nonzero();
    return 0;
}
