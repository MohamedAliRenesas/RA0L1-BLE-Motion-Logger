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
 * @brief functions for exchange of messages using the SPIHDDR protocol, master side - header file
 *
 ****************************************************************************************
 */
 
#ifndef _SPIHDDR_MASTER_
#define _SPIHDDR_MASTER_

/****************************************************************************************
 * INCLUDE FILES
 ***************************************************************************************/
#include <stdint.h>
#include "r_spi_api.h"
#include "r_ioport.h"
#include "r_ioport_api.h"
#include "r_icu.h"
#include "r_ble_gtl.h"
#include "r_ble_cfg.h"

/****************************************************************************************
 * DEFINES
 ***************************************************************************************/

/* Function macros to assert and de-assert Slave Select pins, make sure SPIHDDR_CS_PIN is set output-High */
#define SPIHDDR_CS_PIN          BSP_IO_PORT_04_PIN_13
#define SPIHDDR_DREADY_PIN      BLE_CFG_DREADY_PIN
#define DREADY_HIGH             1
#define DREADY_LOW              0
#define DBG_PIN             BSP_IO_PORT_00_PIN_06
#define DBG_PIN1            BSP_IO_PORT_00_PIN_07

#define PIN_ASSERT(x)	      R_IOPORT_PinWrite(&g_ioport_ctrl, x, BSP_IO_LEVEL_HIGH)
#define PIN_DE_ASSERT(x)	  R_IOPORT_PinWrite(&g_ioport_ctrl, x, BSP_IO_LEVEL_LOW)

#define DREADY_DELAY_TIME             100
#define DREADY_DELAY                  R_BSP_SoftwareDelay(DREADY_DELAY_TIME, BSP_DELAY_UNITS_MICROSECONDS)
#define SPI_MSG_HDR                   0xBBAA


#define EXT_HOST_COMMAND_SPI_HEADER_TX                (0x9E)
#define EXT_HOST_COMMAND_SPI_HEADER_RX                (0x61)
#define EXT_HOST_GTL_INITIATOR                        (0x05)

typedef struct {
  unsigned short bType;
  unsigned short bDstid;
  unsigned short bSrcid;
  unsigned short bLength;
} ble_hdr;

typedef struct {
  unsigned short bType;
  unsigned short bDstid;
  unsigned short bSrcid;
  unsigned short bLength;
  unsigned char  bData[1];
} ble_msg_spi;

/***********************************************************************************************************************
 * Public Functions Prototypes
 **********************************************************************************************************************/

uint8_t spihddr_get_state_of_pin(uint16_t pin);
uint8_t spihddr_master_fsm_state_is_idle(void);

fsp_err_t r_ble_gtl_spihddr_master_rx(spi_ctrl_t *const p_api_ctrl, uint8_t *p_ret_msg, uint8_t *r_size);
fsp_err_t r_ble_gtl_spihddr_master_tx(spi_ctrl_t *const p_api_ctrl, void const *p_src, uint32_t const length);
#endif //_SPIHDDR_MASTER_
