#ifndef FAULT_HANDLER_H
#define FAULT_HANDLER_H

#include "nav_types.h"

/**
 * @brief Initialize fault manager structures.
 */
void fault_init(void);

/**
 * @brief Record a fault event in the ring buffer.
 *
 * @param[in] fault_code Fault identifier.
 * @param[in] severity Severity category.
 * @param[in] timestamp_ms Event timestamp in milliseconds.
 */
void fault_log(nav_uint16_t fault_code, FaultSeverity_e severity, nav_uint32_t timestamp_ms);

/**
 * @brief Retrieve the currently active highest-severity fault.
 *
 * @return Active fault status.
 */
FaultStatus_t fault_get_active(void);

/**
 * @brief Clear active fault and related state.
 */
void fault_clear(void);

/**
 * @brief Execute mitigation actions for critical/fatal faults.
 *
 * @param[in] status Fault status to handle.
 */
void fault_handle_critical(const FaultStatus_t * status);

#endif /* FAULT_HANDLER_H */
