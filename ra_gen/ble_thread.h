/* generated thread header file - do not edit */
#ifndef BLE_THREAD_H_
#define BLE_THREAD_H_
#include "bsp_api.h"
                #include "FreeRTOS.h"
                #include "task.h"
                #include "semphr.h"
                #include "hal_data.h"
                #ifdef __cplusplus
                extern "C" void ble_thread_entry(void * pvParameters);
                #else
                extern void ble_thread_entry(void * pvParameters);
                #endif
#include "r_sau_uart.h"
            #include "r_uart_api.h"

#include "r_flash_lp.h"
#include "r_flash_api.h"
#include "rm_vee_flash.h"
#include "rm_ble_abs.h"
#include "rm_ble_abs_api.h"
FSP_HEADER
/** UART on SAU Instance. */
            extern const uart_instance_t      g_uart0;

            /** Access the UART instance using these structures when calling API functions directly (::p_api is not used). */
            extern sau_uart_instance_ctrl_t     g_uart0_ctrl;
            extern const uart_cfg_t g_uart0_cfg;
            extern const sau_uart_extended_cfg_t g_uart0_cfg_extend;

            #ifndef R_BLE_GTL_UartCallback
            void R_BLE_GTL_UartCallback(uart_callback_args_t * p_args);
            #endif

/* Flash on Flash LP Instance. */
extern const flash_instance_t g_flash0;

/** Access the Flash LP instance using these structures when calling API functions directly (::p_api is not used). */
extern flash_lp_instance_ctrl_t g_flash0_ctrl;
extern const flash_cfg_t g_flash0_cfg;

#ifndef rm_vee_flash_callback
void rm_vee_flash_callback(flash_callback_args_t * p_args);
#endif
extern const rm_vee_instance_t g_vee;
extern rm_vee_flash_instance_ctrl_t g_vee_ctrl;
extern const rm_vee_cfg_t g_vee_cfg;

/** Callback used by VEE Instance. */
#ifndef vee_callback
void vee_callback(rm_vee_callback_args_t * p_args);
#endif
/** BLE_ABS on BLE Instance. */
extern const ble_abs_instance_t g_ble_abs0;

/** Access the BLE_ABS instance using these structures when calling API functions directly (::p_api is not used). */
extern ble_abs_instance_ctrl_t g_ble_abs0_ctrl;
extern const ble_abs_cfg_t g_ble_abs0_cfg;

/** Callback used by ble_abs_gtl Instance. */
#ifndef gap_cb
void gap_cb(uint16_t type, ble_status_t result, st_ble_evt_data_t *p_data);
#endif

#ifndef vs_cb
void vs_cb(uint16_t type, ble_status_t result, st_ble_vs_evt_data_t *p_data);
#endif

#ifndef gs_abs_gatts_cb_param
extern ble_abs_gatt_server_callback_set_t gs_abs_gatts_cb_param[];
#else
ble_abs_gatt_server_callback_set_t gs_abs_gatts_cb_param[];
#endif

#ifndef gs_abs_gattc_cb_param
extern ble_abs_gatt_client_callback_set_t gs_abs_gattc_cb_param[];
#else
ble_abs_gatt_client_callback_set_t gs_abs_gattc_cb_param[];
#endif
FSP_FOOTER
#endif /* BLE_THREAD_H_ */
