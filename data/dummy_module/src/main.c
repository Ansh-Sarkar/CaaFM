#include <stdio.h>
#include "nav_constants.h"
#include "nav_types.h"
#include "sensor_interface.h"
#include "trajectory.h"
#include "fault_handler.h"

/**
 * @brief Build telemetry packet from nav state and fault status.
 *
 * @param[in] nav_state Navigation state.
 * @param[in] fault_status Active fault status.
 * @param[out] out_packet Packet output.
 * @param[in,out] io_len Input max length, output used length.
 * @return 0 on success.
 */
extern nav_int32_t telemetry_build_packet(
    const NavState_t * nav_state,
    const FaultStatus_t * fault_status,
    nav_uint8_t * out_packet,
    nav_uint16_t * io_len);

/**
 * @brief Send packet to downlink channel.
 *
 * @param[in] packet Payload bytes.
 * @param[in] length Packet size.
 * @return 0 on success.
 */
extern nav_int32_t telemetry_send(const nav_uint8_t * packet, nav_uint16_t length);

/**
 * @brief Execute one navigation cycle.
 *
 * @param[in,out] nav_state Navigation state to update.
 * @param[in] loop_time_ms Current loop timestamp.
 */
static void run_nav_cycle(NavState_t * nav_state, nav_uint32_t loop_time_ms)
{
    SensorData_t sensor_sample;
    FaultStatus_t active_fault;
    nav_uint8_t packet[TELEMETRY_PACKET_MAX];
    nav_uint16_t packet_len = (nav_uint16_t)TELEMETRY_PACKET_MAX;
    nav_int32_t rc;

    rc = sensor_read(&sensor_sample);
    if (rc != 0)
    {
        fault_log((nav_uint16_t)0x1001U, FAULT_WARNING, loop_time_ms);
    }

    trajectory_update(nav_state);
    active_fault = fault_get_active();

    if (active_fault.severity > (nav_uint8_t)FAULT_WARNING)
    {
        fault_handle_critical(&active_fault);
    }

    rc = telemetry_build_packet(nav_state, &active_fault, packet, &packet_len);
    if (rc == 0)
    {
        (void)telemetry_send(packet, packet_len);
    }
}

/**
 * @brief Program entry point for nav computer simulation.
 *
 * @return Exit status.
 */
int main(void)
{
    NavState_t nav_state = {0.0F, 0.0F, 1200.0F, 0.0F, 0.0F, 0.0F, 0.0F, 0.0F, 90.0F};
    nav_uint32_t loop_time_ms = 0U;
    nav_int32_t loop_counter = 0;
    nav_int32_t init_rc;

    init_rc = sensor_init();
    if (init_rc != 0)
    {
        fault_log((nav_uint16_t)0x2001U, FAULT_FATAL, 0U);
        return 1;
    }

    if (sensor_self_test() != 0)
    {
        fault_log((nav_uint16_t)0x2002U, FAULT_CRITICAL, 0U);
    }

    (void)sensor_calibrate();
    trajectory_init();
    fault_init();

    while (loop_counter < 120)
    {
        run_nav_cycle(&nav_state, loop_time_ms);

        if (fault_get_active().severity) /* VIOLATION: MISRA-C Rule 14.4 - Condition of if-statement not essentially boolean */
        {
            fault_log((nav_uint16_t)0x3001U, FAULT_WARNING, loop_time_ms);
        }

        if ((loop_counter % 10) == 0)
        {
            printf("NAV DBG: loop=%ld alt=%.2f yaw=%.2f\n",
                   (long)loop_counter,
                   (double)nav_state.position_z_m,
                   (double)nav_state.attitude_yaw_deg); /* VIOLATION: MISRA-C Rule 21.6 - Use of banned standard library function */
        }

        loop_counter++;
        loop_time_ms += MAIN_LOOP_PERIOD_MS;

        if ((loop_counter % 5) == 0)
        {
            nav_state.position_x_m += 0.25F;
            nav_state.position_y_m += 0.10F;
            nav_state.position_z_m += 0.02F;
        }

        if (nav_state.position_z_m > MAX_ALTITUDE_M)
        {
            fault_log((nav_uint16_t)0x4001U, FAULT_CRITICAL, loop_time_ms);
            nav_state.position_z_m = MAX_ALTITUDE_M;
        }
    }

    return 0;
}
