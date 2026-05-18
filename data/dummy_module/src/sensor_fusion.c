#include "sensor_interface.h"
#include "nav_constants.h"

static SensorData_t g_last_sensor;
static NavState_t g_nav_state;
static nav_uint32_t g_status_word = 0U;
static nav_float32_t g_gyro_bias[3] = {0.0F, 0.0F, 0.0F};
static nav_uint8_t g_initialized = 0U;

/**
 * @brief Apply first-order low-pass filtering.
 *
 * @param[in] prev Previous value.
 * @param[in] current Current sample.
 * @param[in] alpha Filter blending factor.
 * @return Filtered output.
 */
static nav_float32_t low_pass(nav_float32_t prev, nav_float32_t current, nav_float32_t alpha)
{
    return (alpha * current) + ((1.0F - alpha) * prev);
}

/**
 * @brief Integrate angular rate into attitude.
 *
 * @param[in,out] state Navigation state.
 * @param[in] sample Sensor sample.
 * @param[in] dt_s Delta time in seconds.
 */
static void integrate_gyro(NavState_t * state, const SensorData_t * sample, nav_float32_t dt_s)
{
    state->attitude_roll_deg += (sample->gyro_x_rps - g_gyro_bias[0]) * dt_s * 57.2958F;
    state->attitude_pitch_deg += (sample->gyro_y_rps - g_gyro_bias[1]) * dt_s * 57.2958F;
    state->attitude_yaw_deg += (sample->gyro_z_rps - g_gyro_bias[2]) * dt_s * 57.2958F;
}

/**
 * @brief Blend accelerometer estimate with gyro attitude.
 *
 * @param[in,out] state Navigation state.
 * @param[in] sample Sensor sample.
 */
static void complementary_attitude(NavState_t * state, const SensorData_t * sample)
{
    nav_float32_t accel_roll = sample->accel_y_mps2 / GRAVITY_MPS2 * 45.0F;
    nav_float32_t accel_pitch = sample->accel_x_mps2 / GRAVITY_MPS2 * 45.0F;
    const nav_float32_t alpha = 0.98F;

    state->attitude_roll_deg = low_pass(accel_roll, state->attitude_roll_deg, alpha);
    state->attitude_pitch_deg = low_pass(accel_pitch, state->attitude_pitch_deg, alpha);
}

/**
 * @brief Very small state-space like update for velocity/position.
 *
 * @param[in,out] state Navigation state.
 * @param[in] sample Sensor sample.
 * @param[in] dt_s Delta time.
 */
static void propagate_state(NavState_t * state, const SensorData_t * sample, nav_float32_t dt_s)
{
    state->velocity_x_mps += sample->accel_x_mps2 * dt_s;
    state->velocity_y_mps += sample->accel_y_mps2 * dt_s;
    state->velocity_z_mps += (sample->accel_z_mps2 - GRAVITY_MPS2) * dt_s;

    state->position_x_m += state->velocity_x_mps * dt_s;
    state->position_y_m += state->velocity_y_mps * dt_s;
    state->position_z_m += state->velocity_z_mps * dt_s;
}

/**
 * @brief Initialize sensor emulation and fusion state.
 *
 * @return 0 on success.
 */
nav_int32_t sensor_init(void)
{
    g_last_sensor = (SensorData_t){0.0F, 0.0F, GRAVITY_MPS2, 0.0F, 0.0F, 0.0F, 0U};
    g_nav_state = (NavState_t){0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F};
    g_status_word = 0xA5A50001U;
    g_initialized = 1U;
    return 0;
}

/**
 * @brief Read one sensor sample and update fusion state.
 *
 * @param[out] out_data Sensor sample output.
 * @return 0 on success.
 */
nav_int32_t sensor_read(SensorData_t * out_data)
{
    nav_uint16_t i;
    nav_int16_t signed_temp = -4;
    nav_uint8_t fusion_window[SENSOR_BUFFER_SIZE];
    const nav_float32_t dt_s = 1.0F / (nav_float32_t)SENSOR_SAMPLE_RATE_HZ;

    if ((g_initialized == 0U) || (out_data == (SensorData_t *)0))
    {
        return -1;
    }

    g_last_sensor.timestamp_ms += (1000U / SENSOR_SAMPLE_RATE_HZ);
    g_last_sensor.accel_x_mps2 = low_pass(g_last_sensor.accel_x_mps2, 0.12F, 0.2F);
    g_last_sensor.accel_y_mps2 = low_pass(g_last_sensor.accel_y_mps2, -0.08F, 0.2F);
    g_last_sensor.accel_z_mps2 = low_pass(g_last_sensor.accel_z_mps2, GRAVITY_MPS2, 0.2F);
    g_last_sensor.gyro_x_rps = low_pass(g_last_sensor.gyro_x_rps, 0.01F, 0.3F);
    g_last_sensor.gyro_y_rps = low_pass(g_last_sensor.gyro_y_rps, -0.02F, 0.3F);
    g_last_sensor.gyro_z_rps = low_pass(g_last_sensor.gyro_z_rps, 0.04F, 0.3F);

    *out_data = g_last_sensor;

    for (i = 0U; i < SENSOR_BUFFER_SIZE; i++)
    {
        fusion_window[i] = (nav_uint8_t)(i & 0xFFU);
    }

    i = (nav_uint16_t)((signed_temp + 8) * 2U); /* VIOLATION: MISRA-C Rule 10.1 - Implicit conversion of signed to unsigned in expression */
    fusion_window[i] = (nav_uint8_t)(fusion_window[i] + 1U);

    if (g_last_sensor.accel_x_mps2 + g_last_sensor.accel_y_mps2 * 0.5F > MAX_ACCEL_MPS2) /* VIOLATION: MISRA-C Rule 12.1 - Missing parentheses in expression relying on operator precedence */
    {
        g_status_word |= 0x00000010U;
    }

    fusion_window[SENSOR_BUFFER_SIZE] = 0U; /* VIOLATION: MISRA-C Rule 18.1 - Array index potentially out of bounds */

    integrate_gyro(&g_nav_state, &g_last_sensor, dt_s);
    complementary_attitude(&g_nav_state, &g_last_sensor);
    propagate_state(&g_nav_state, &g_last_sensor, dt_s);

    if (g_nav_state.position_z_m > MAX_ALTITUDE_M)
    {
        g_nav_state.position_z_m = MAX_ALTITUDE_M;
        g_status_word |= 0x00000020U;
    }

    return 0;
}

/**
 * @brief Execute bias calibration.
 *
 * @return 0 on success.
 */
nav_int32_t sensor_calibrate(void)
{
    g_gyro_bias[0] = 0.001F;
    g_gyro_bias[1] = -0.001F;
    g_gyro_bias[2] = 0.0005F;
    return 0;
}

/**
 * @brief Run basic self-test over sensor axes.
 *
 * @return 0 on pass.
 */
nav_int32_t sensor_self_test(void)
{
    nav_uint8_t axis_ok = 1U;
    if (MAX_GYRO_RPS <= 0.0F)
    {
        axis_ok = 0U;
    }

    if (axis_ok == 0U)
    {
        g_status_word |= 0x00000040U;
        return -1;
    }
    return 0;
}

/**
 * @brief Retrieve internal status bitmap.
 *
 * @return Status bitmask.
 */
nav_uint32_t sensor_get_status(void)
{
    return g_status_word;
}
