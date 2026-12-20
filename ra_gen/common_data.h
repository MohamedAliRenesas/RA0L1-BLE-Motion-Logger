/* generated common header file - do not edit */
#ifndef COMMON_DATA_H_
#define COMMON_DATA_H_
#include <stdint.h>
#include "bsp_api.h"
#include "FreeRTOS.h"
                #include "queue.h"
#include "tinycrypt/cbc_mode.h"
        #include "tinycrypt/ccm_mode.h"
        #include "tinycrypt/gcm_mode.h"
        #include "tinycrypt/cmac_mode.h"
        #include "tinycrypt/constants.h"
        #include "tinycrypt/ctr_mode.h"
        #include "tinycrypt/ctr_prng.h"
        #include "tinycrypt/ecc_dh.h"
        #include "tinycrypt/ecc_dsa.h"
        #include "tinycrypt/ecc_platform_specific.h"
        #include "tinycrypt/ecc.h"
        #include "tinycrypt/hmac_prng.h"
        #include "tinycrypt/hmac.h"
        #include "tinycrypt/sha256.h"
        #include "tinycrypt/utils.h"
#include "r_icu.h"
#include "r_external_irq_api.h"
#include "r_ioport.h"
#include "bsp_pin_cfg.h"
FSP_HEADER
#include "r_ble_gtl.h"
            #define BLE_CFG_DEVICE_ROLE                (R_BLE_GTL_PERIPHERAL_ROLE)
            #define BLE_DA1453x_SLEEP_FLOW_CONTROL     (0)
            #define R_BLE_GTL_SIGNED_IMAGE             (0)
/** External IRQ on ICU Instance. */
extern const external_irq_instance_t g_external_irq6;

/** Access the ICU instance using these structures when calling API functions directly (::p_api is not used). */
extern icu_instance_ctrl_t g_external_irq6_ctrl;
extern const external_irq_cfg_t g_external_irq6_cfg;

#ifndef motion_irq
void motion_irq(external_irq_callback_args_t * p_args);
#endif
#define IOPORT_CFG_NAME g_bsp_pin_cfg
#define IOPORT_CFG_OPEN R_IOPORT_Open
#define IOPORT_CFG_CTRL g_ioport_ctrl

/* IOPORT Instance */
extern const ioport_instance_t g_ioport;

/* IOPORT control structure. */
extern ioport_instance_ctrl_t g_ioport_ctrl;
extern QueueHandle_t g_imu_buf;
void g_common_init(void);
FSP_FOOTER
#endif /* COMMON_DATA_H_ */
