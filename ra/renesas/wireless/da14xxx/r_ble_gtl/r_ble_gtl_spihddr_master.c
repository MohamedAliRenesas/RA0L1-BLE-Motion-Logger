/*
* Copyright (c) 2020 - 2026 Renesas Electronics Corporation and/or its affiliates
*
* SPDX-License-Identifier: BSD-3-Clause
*/

/**
 ****************************************************************************************
 *
 * @file spihddr_master.c
 *
 * @brief functions for exchange of messages using the SPIHDDR protocol, master side.
 */

/***********************************************************************************************************************
 * Includes
 ***********************************************************************************************************************/
#include "rm_ble_abs_gtl_cfg.h"
#if defined (RM_BLE_ABS_GTL_TRANSPORT_INTERFACE_SPI)
#include "r_ble_gtl_spihddr_master.h"

uint16_t spi_count_of_available_bytes;
volatile bool spi_hddr_master_is_busy = false;

extern ioport_instance_ctrl_t g_ioport_ctrl;
extern icu_instance_ctrl_t g_external_irq0_ctrl;

/***********************************************************************************************************************
 * Private global variables and functions
 **********************************************************************************************************************/
uint8_t spihddr_get_state_of_pin(uint16_t pin)
{
    fsp_err_t err = FSP_SUCCESS;
    uint8_t dready_pin_state = 0;
    err = R_IOPORT_PinRead(&g_ioport_ctrl, pin, &dready_pin_state);
    if (err != FSP_SUCCESS)
    {
        return FSP_ERR_HW_LOCKED;
    }
    else
    {
        return dready_pin_state;
    }
}

/***********************************************************************************************************************
 * Public Functions Implementation
 **********************************************************************************************************************/
/**
****************************************************************************************
* @brief Send a message over the SPI using the SPI-HDDR protocol 0x9E
* @param[in] size: size of data to send in bytes
* @param[in] *msg_ptr: 	pointer to the first byte to be sent
****************************************************************************************
*/
fsp_err_t r_ble_gtl_spihddr_master_tx(spi_ctrl_t *const p_api_ctrl, void const *p_src, uint32_t const length)
{
    fsp_err_t err = FSP_SUCCESS;
    uint16_t i;
    uint8_t data_tx[2] = {0, 0};
    uint8_t data_rx[2] = {0, 0};

    R_ICU_ExternalIrqDisable(&g_external_irq0_ctrl); // Disable DREADY pin IRQ

    PIN_DE_ASSERT(SPIHDDR_CS_PIN); // Begin spi transaction

    /* Wait DREADY to go high */
    while (spihddr_get_state_of_pin(SPIHDDR_DREADY_PIN) == DREADY_LOW) {DREADY_DELAY;}

    /* Send the header for write */
    data_tx[0] = EXT_HOST_COMMAND_SPI_HEADER_TX;
    spi_hddr_master_is_busy = true;
    err = R_SCI_SPI_Write(p_api_ctrl, &data_tx, 1, SPI_BIT_WIDTH_8_BITS);
    while (spi_hddr_master_is_busy ) {DREADY_DELAY;} // Wait for the SPI transaction to complete
    if (err != FSP_SUCCESS)
    {
        PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
        return err;
    }

    /* Wait DREADY to go low */
    while (spihddr_get_state_of_pin(SPIHDDR_DREADY_PIN) == DREADY_HIGH) {DREADY_DELAY;}

    /* Read spi buffer from slave */
    spi_hddr_master_is_busy = true;
    err = R_SCI_SPI_Read(p_api_ctrl, &data_rx, 2, SPI_BIT_WIDTH_8_BITS);
    while (spi_hddr_master_is_busy ) {DREADY_DELAY;}  // Wait for the SPI transaction to complete
    if (err != FSP_SUCCESS)
    {
        PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
        return err;
    }
    
    /* Send the gtl header message */
    data_tx[0] = EXT_HOST_GTL_INITIATOR;
    spi_hddr_master_is_busy = true;
    err = R_SCI_SPI_Write(p_api_ctrl, &data_tx, 1, SPI_BIT_WIDTH_8_BITS);
    while (spi_hddr_master_is_busy) {DREADY_DELAY;}  // Wait for the SPI transaction to complete
    /* Send the actual message */
    spi_hddr_master_is_busy = true;
    err = R_SCI_SPI_Write(p_api_ctrl, p_src, length, SPI_BIT_WIDTH_8_BITS);
    while (spi_hddr_master_is_busy ) {DREADY_DELAY;}  // Wait for the SPI transaction to complete
    if (err != FSP_SUCCESS)
    {
        PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
        return err;
    }

    R_ICU_ExternalIrqEnable(&g_external_irq0_ctrl); // Enable DREADY pin IRQ

    PIN_ASSERT(SPIHDDR_CS_PIN); // End spi transaction
    return err;
}

/*
****************************************************************************************
* @brief Receive a message over the SPI using the SPI-HDDR protocol 0x61
* @param[in] size: size of data to receive in bytes
* @param[in] *msg_ptr: 	pointer to the first byte to be received    
****************************************************************************************
*/
fsp_err_t r_ble_gtl_spihddr_master_rx(spi_ctrl_t *const p_api_ctrl, uint8_t *p_ret_msg, uint8_t *r_size)
{
    ble_msg_spi spi_msg;
    uint8_t data_tx[2] = {0,0};
    uint8_t data_rx[2] = {0,0};
    fsp_err_t err = FSP_SUCCESS;
    uint16_t spi_count_of_available_bytes = 0;

    memset((uint8_t *)&spi_msg, 0x00, sizeof(ble_msg_spi));

    if (spihddr_get_state_of_pin(SPIHDDR_DREADY_PIN) == DREADY_HIGH)
    {
        R_ICU_ExternalIrqDisable(&g_external_irq0_ctrl); // Disable DREADY pin IRQ

        PIN_DE_ASSERT(SPIHDDR_CS_PIN); // Begin spi transaction

        data_tx[0] = EXT_HOST_COMMAND_SPI_HEADER_RX;
        spi_hddr_master_is_busy = true;
        err = R_SCI_SPI_Write (p_api_ctrl, data_tx, 1, SPI_BIT_WIDTH_8_BITS);
        while(spi_hddr_master_is_busy == true) {DREADY_DELAY;} // Wait for the SPI transaction to complete
        
        while (spihddr_get_state_of_pin(SPIHDDR_DREADY_PIN) == DREADY_HIGH) {DREADY_DELAY;}

        /* Read the available data from Slave */
        spi_hddr_master_is_busy = true;
        err = R_SCI_SPI_Read (p_api_ctrl, p_ret_msg, 2, SPI_BIT_WIDTH_8_BITS);
        while(spi_hddr_master_is_busy == true) {DREADY_DELAY;} // Wait for the SPI transaction to complete
        if (err != FSP_SUCCESS)
        {
            PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
            return FSP_ERR_UNSUPPORTED;
        }

        spi_count_of_available_bytes = p_ret_msg[0];
        spi_count_of_available_bytes = (p_ret_msg[1] << 8) + spi_count_of_available_bytes;
        
        {
            spi_hddr_master_is_busy = true;
            err = R_SCI_SPI_Read (p_api_ctrl, p_ret_msg, 9, SPI_BIT_WIDTH_8_BITS);
            while(spi_hddr_master_is_busy == true) {DREADY_DELAY;} // Wait for the SPI transaction to complete
            if (err != FSP_SUCCESS)
            {
                PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
                return FSP_ERR_UNSUPPORTED;
            }
            memcpy((uint8_t *)&spi_msg, p_ret_msg + 1, sizeof(ble_hdr));

            if (spi_msg.bLength > 0)
            {
                spi_hddr_master_is_busy = true;
                err = R_SCI_SPI_Read (p_api_ctrl, p_ret_msg + sizeof(ble_hdr) + 1, spi_msg.bLength, SPI_BIT_WIDTH_8_BITS);
                while(spi_hddr_master_is_busy == true) {DREADY_DELAY;} // Wait for the SPI transaction to complete
                if (err != FSP_SUCCESS)
                {
                    PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction
                    return FSP_ERR_UNSUPPORTED;
                }
            }
            // memcpy(p_msg, &p_ret_msg[0], sizeof(ble_hdr) + spi_msg.bLength); // This with will include 0x05 in the start.
            R_ICU_ExternalIrqEnable(&g_external_irq0_ctrl); // Enable DREADY pin IRQ
            *r_size = spi_count_of_available_bytes;
            PIN_ASSERT(SPIHDDR_CS_PIN); // End transaction       // deassert CS

        }        
    }
    else
    {
        return FSP_ERR_UNSUPPORTED;
    }
}

#endif // (RM_BLE_ABS_GTL_TRANSPORT_INTERFACE_SPI)
