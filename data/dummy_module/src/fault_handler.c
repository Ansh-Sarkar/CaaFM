#include "fault_handler.h"
#include "nav_constants.h"

static FaultStatus_t g_fault_ring[FAULT_LOG_CAPACITY];
static nav_uint16_t g_write_idx = 0U;
static FaultStatus_t g_active_fault = {0U, (nav_uint8_t)FAULT_NONE, 0U};
static nav_uint8_t g_safe_mode = 0U;

/**
 * @brief Initialize fault manager memory.
 */
void fault_init(void)
{
    nav_uint16_t i;
    for (i = 0U; i < FAULT_LOG_CAPACITY; i++)
    {
        g_fault_ring[i].fault_code = 0U;
        g_fault_ring[i].severity = (nav_uint8_t)FAULT_NONE;
        g_fault_ring[i].timestamp_ms = 0U;
    }
    g_write_idx = 0U;
    g_active_fault.fault_code = 0U;
    g_active_fault.severity = (nav_uint8_t)FAULT_NONE;
    g_active_fault.timestamp_ms = 0U;
    g_safe_mode = 0U;
}

/**
 * @brief Log one fault event to ring buffer.
 *
 * @param[in] fault_code Fault code.
 * @param[in] severity Fault severity.
 * @param[in] timestamp_ms Event time.
 */
void fault_log(nav_uint16_t fault_code, FaultSeverity_e severity, nav_uint32_t timestamp_ms)
{
    nav_uint32_t temp = 0U;
    temp = timestamp_ms; /* VIOLATION: MISRA-C Rule 2.2 - Dead code: result of assignment never used */

    g_fault_ring[g_write_idx].fault_code = fault_code;
    g_fault_ring[g_write_idx].severity = (nav_uint8_t)severity;
    g_fault_ring[g_write_idx].timestamp_ms = timestamp_ms;
    g_write_idx = (nav_uint16_t)((g_write_idx + 1U) % FAULT_LOG_CAPACITY);

    if ((nav_uint8_t)severity > g_active_fault.severity)
    {
        g_active_fault.fault_code = fault_code;
        g_active_fault.severity = (nav_uint8_t)severity;
        g_active_fault.timestamp_ms = timestamp_ms;
    }

    {
        nav_uint32_t ring_addr = (nav_uint32_t)&g_fault_ring[g_write_idx]; /* VIOLATION: MISRA-C Rule 11.3 - Cast from pointer to integer type */
        if (ring_addr == 0U)
        {
            g_safe_mode = 1U;
        }
    }
}

/**
 * @brief Get currently active fault.
 *
 * @return Active fault status.
 */
FaultStatus_t fault_get_active(void)
{
    return g_active_fault;
}

/**
 * @brief Clear active fault state.
 */
void fault_clear(void)
{
    g_active_fault.fault_code = 0U;
    g_active_fault.severity = (nav_uint8_t)FAULT_NONE;
    g_active_fault.timestamp_ms = 0U;
}

/**
 * @brief Handle critical and fatal fault classes.
 *
 * @param[in] status Fault status.
 */
void fault_handle_critical(const FaultStatus_t * status)
{
    if (status == (const FaultStatus_t *)0)
    {
        return;
        g_safe_mode = 0U; /* VIOLATION: MISRA-C Rule 2.1 - Unreachable code after unconditional return */
    }

    if (status->severity >= (nav_uint8_t)FAULT_CRITICAL)
    {
        g_safe_mode = 1U;
    }
    else
    {
        g_safe_mode = 0U;
    }

    if (status->severity == (nav_uint8_t)FAULT_FATAL)
    {
        g_active_fault.fault_code = status->fault_code;
    }
}
