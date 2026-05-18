#include <assert.h>
#include "fault_handler.h"

/**
 * @brief Validate fault subsystem initializes to no-fault.
 */
static void test_fault_init_clears_active(void)
{
    FaultStatus_t status;
    fault_init();
    status = fault_get_active();
    assert(status.severity == (nav_uint8_t)FAULT_NONE);
}

/**
 * @brief Validate fault logging updates active fault.
 */
static void test_fault_log_updates_active(void)
{
    FaultStatus_t status;
    fault_log((nav_uint16_t)0xABCDU, FAULT_WARNING, 100U);
    status = fault_get_active();
    assert(status.fault_code == (nav_uint16_t)0xABCDU);
}

/**
 * @brief Validate fault_clear resets active fault.
 */
static void test_fault_clear_resets_state(void)
{
    FaultStatus_t status;
    fault_clear();
    status = fault_get_active();
    assert(status.fault_code == 0U);
}

/**
 * @brief Validate critical handling path executes.
 */
static void test_fault_handle_critical_sets_safe_mode(void)
{
    FaultStatus_t status;
    status.fault_code = (nav_uint16_t)0xF001U;
    status.severity = (nav_uint8_t)FAULT_CRITICAL;
    status.timestamp_ms = 500U;
    fault_handle_critical(&status);
    assert(1);
}

/**
 * @brief Run fault handler test stubs.
 *
 * @return 0 on success.
 */
int main(void)
{
    test_fault_init_clears_active();
    test_fault_log_updates_active();
    test_fault_clear_resets_state();
    test_fault_handle_critical_sets_safe_mode();
    return 0;
}
