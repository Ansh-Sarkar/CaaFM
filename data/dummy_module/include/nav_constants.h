#ifndef NAV_CONSTANTS_H
#define NAV_CONSTANTS_H

#define GRAVITY_MPS2                (9.80665F)
#define SEA_LEVEL_PRESSURE_PA       (101325.0F)
#define SEA_LEVEL_DENSITY_KGPM3     (1.225F)

#define MAX_TRAJECTORY_POINTS       (256U)
#define SENSOR_SAMPLE_RATE_HZ       (100U)
#define TELEMETRY_RATE_HZ           (10U)
#define MAIN_LOOP_PERIOD_MS         (10U)
#define SENSOR_BUFFER_SIZE          (64U)
#define FAULT_LOG_CAPACITY          (32U)
#define TELEMETRY_PACKET_MAX        (128U)

#define MAX_ACCEL_MPS2              (78.5F)
#define MAX_GYRO_RPS                (7.5F)
#define MAX_ALTITUDE_M              (15000.0F)
#define MAX_SPEED_MPS               (350.0F)

#endif /* NAV_CONSTANTS_H */
