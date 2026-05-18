#ifndef SENSOR_INTERFACE_H
#define SENSOR_INTERFACE_H

#include "nav_types.h"

/**
 * @brief Initialize the sensor subsystem.
 *
 * @return 0 on success, negative on failure.
 */
nav_int32_t sensor_init(void);

/**
 * @brief Read one synchronized sensor sample.
 *
 * @param[out] out_data Destination sample.
 * @return 0 on success, negative on failure.
 */
nav_int32_t sensor_read(SensorData_t * out_data);

/**
 * @brief Run calibration routine for bias/scale correction.
 *
 * @return 0 on success, negative on failure.
 */
nav_int32_t sensor_calibrate(void);

/**
 * @brief Execute built-in sensor self-test.
 *
 * @return 0 on pass, negative on failure.
 */
nav_int32_t sensor_self_test(void);

/**
 * @brief Retrieve sensor status word.
 *
 * @return Status bitmask.
 */
nav_uint32_t sensor_get_status(void);

#endif /* SENSOR_INTERFACE_H */
