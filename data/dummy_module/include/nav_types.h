#ifndef NAV_TYPES_H
#define NAV_TYPES_H

#include <stdint.h>

typedef uint8_t nav_uint8_t;
typedef uint16_t nav_uint16_t;
typedef uint32_t nav_uint32_t;
typedef int8_t nav_int8_t;
typedef int16_t nav_int16_t;
typedef int32_t nav_int32_t;
typedef float nav_float32_t;
typedef double nav_float64_t;

typedef enum
{
    FAULT_NONE = 0,
    FAULT_WARNING,
    FAULT_CRITICAL,
    FAULT_FATAL
} FaultSeverity_e;

typedef struct
{
    nav_float32_t accel_x_mps2;
    nav_float32_t accel_y_mps2;
    nav_float32_t accel_z_mps2;
    nav_float32_t gyro_x_rps;
    nav_float32_t gyro_y_rps;
    nav_float32_t gyro_z_rps;
    nav_uint32_t timestamp_ms;
} SensorData_t;

typedef struct
{
    nav_float32_t position_x_m;
    nav_float32_t position_y_m;
    nav_float32_t position_z_m;
    nav_float32_t velocity_x_mps;
    nav_float32_t velocity_y_mps;
    nav_float32_t velocity_z_mps;
    nav_float32_t attitude_roll_deg;
    nav_float32_t attitude_pitch_deg;
    nav_float32_t attitude_yaw_deg;
} NavState_t;

typedef struct
{
    nav_int32_t x_mm;
    nav_int32_t y_mm;
    nav_int32_t z_mm;
    nav_uint32_t t_ms;
} TrajectoryPoint_t;

typedef struct
{
    nav_uint16_t fault_code;
    nav_uint8_t severity;
    nav_uint32_t timestamp_ms;
} FaultStatus_t;

#endif /* NAV_TYPES_H */
