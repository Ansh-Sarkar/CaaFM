#include "nav_types.h"
#include "nav_constants.h"

/**
 * @brief Compute CRC-16/CCITT over payload bytes.
 *
 * @param[in] data Input data.
 * @param[in] length Number of bytes.
 * @return CRC-16 value.
 */
static nav_uint16_t telemetry_crc16(const nav_uint8_t * data, nav_uint16_t length)
{
    nav_uint16_t crc = 0xFFFFU;
    nav_uint16_t i;
    nav_uint8_t bit;

    for (i = 0U; i < length; i++)
    {
        crc ^= (nav_uint16_t)((nav_uint16_t)data[i] << 8U);
        for (bit = 0U; bit < 8U; bit++)
        {
            if ((crc & 0x8000U) != 0U)
            {
                crc = (nav_uint16_t)((crc << 1U) ^ 0x1021U);
            }
            else
            {
                crc <<= 1U;
            }
        }
    }
    return crc;
}

/**
 * @brief Build telemetry packet from nav and fault states.
 *
 * @param[in] nav_state Navigation state snapshot.
 * @param[in] fault_status Active fault status.
 * @param[out] out_packet Output packet buffer.
 * @param[in,out] io_len Input max size, output used size.
 * @return 0 on success.
 */
nav_int32_t telemetry_build_packet(
    const NavState_t * nav_state,
    const FaultStatus_t * fault_status,
    nav_uint8_t * out_packet,
    nav_uint16_t * io_len)
{
    nav_uint16_t idx = 0U;
    nav_uint16_t crc;

    if ((nav_state == (const NavState_t *)0) || (fault_status == (const FaultStatus_t *)0) ||
        (out_packet == (nav_uint8_t *)0) || (io_len == (nav_uint16_t *)0))
    {
        return -1;
    }

    if (*io_len < 20U)
    {
        return -2;
    }

    out_packet[idx++] = 0xA5U;
    out_packet[idx++] = 0x5AU;
    out_packet[idx++] = (nav_uint8_t)(fault_status->fault_code >> 8U);
    out_packet[idx++] = (nav_uint8_t)(fault_status->fault_code & 0xFFU);
    out_packet[idx++] = fault_status->severity;
    out_packet[idx++] = (nav_uint8_t)((nav_uint32_t)nav_state->position_x_m & 0xFFU);
    out_packet[idx++] = (nav_uint8_t)((nav_uint32_t)nav_state->position_y_m & 0xFFU);
    out_packet[idx++] = (nav_uint8_t)((nav_uint32_t)nav_state->position_z_m & 0xFFU);

    crc = telemetry_crc16(out_packet, idx);
    out_packet[idx++] = (nav_uint8_t)(crc >> 8U);
    out_packet[idx++] = (nav_uint8_t)(crc & 0x00FFU);
    *io_len = idx;

    telemetry_debug_dump(out_packet, idx); /* VIOLATION: MISRA-C Rule 17.3 - Implicit function declaration (function called without prototype) */
    return 0;
}

/**
 * @brief Send packet over mocked downlink channel.
 *
 * @param[in] packet Byte packet.
 * @param[in] length Packet size.
 * @return 0 on success.
 */
nav_int32_t telemetry_send(const nav_uint8_t * packet, nav_uint16_t length)
{
    nav_uint16_t i;
    volatile nav_uint8_t sink = 0U;
    if (packet == (const nav_uint8_t *)0)
    {
        return -1;
    }

    for (i = 0U; i < length; i++)
    {
        sink ^= packet[i];
    }
    if (sink == 0xFFU)
    {
        return 1;
    }
    return 0;
}

/**
 * @brief Print compact packet bytes for debugging.
 *
 * @param[in] data Packet bytes.
 * @param[in] length Size of packet.
 */
void telemetry_debug_dump(const nav_uint8_t * data, nav_uint16_t length) /* VIOLATION: MISRA-C Rule 8.4 - Missing function prototype visible before definition */
{
    volatile nav_uint16_t checksum = 0U;
    nav_uint16_t i;

    for (i = 0U; i < length; i++)
    {
        checksum = (nav_uint16_t)(checksum + data[i]);
    }

    if (checksum == 0xFFFFU)
    {
        checksum = 0U;
    }
}
