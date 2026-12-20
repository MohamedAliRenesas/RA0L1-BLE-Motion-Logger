/* generated thread source file - do not edit */
#include "ble_thread.h"

#if 1
                static StaticTask_t ble_thread_memory;
                #if defined(__ARMCC_VERSION)           /* AC6 compiler */
                static uint8_t ble_thread_stack[1024] BSP_PLACE_IN_SECTION(BSP_UNINIT_SECTION_PREFIX ".stack.thread") BSP_ALIGN_VARIABLE(BSP_STACK_ALIGNMENT);
                #else
                static uint8_t ble_thread_stack[1024] BSP_PLACE_IN_SECTION(BSP_UNINIT_SECTION_PREFIX ".stack.ble_thread") BSP_ALIGN_VARIABLE(BSP_STACK_ALIGNMENT);
                #endif
                #endif
                TaskHandle_t ble_thread;
                void ble_thread_create(void);
                static void ble_thread_func(void * pvParameters);
                void rtos_startup_err_callback(void * p_instance, void * p_data);
                void rtos_startup_common_init(void);
sau_uart_instance_ctrl_t     g_uart0_ctrl;

            sau_uart_baudrate_setting_t  g_uart0_baud_setting =
            {
                /* Actual calculated bitrate: 115942 */
.stclk = 68,
.prs = 1,
               .operation_clock = SAU_UART_OPERATION_CLOCK_CK0,
            };

            /** UART extended configuration for UARTonSAU HAL driver */
            const sau_uart_extended_cfg_t g_uart0_cfg_extend =
            {
                .sequence        = SAU_UART_DATA_SEQUENCE_LSB,
                .signal_level    = SAU_UART_SIGNAL_LEVEL_STANDARD,
                .p_baudrate      = &g_uart0_baud_setting,
            };

            /** UART interface configuration */
            const uart_cfg_t g_uart0_cfg =
            {
                .channel         = 0,
                .data_bits       = UART_DATA_BITS_8,
                .parity          = UART_PARITY_OFF,
                .stop_bits       = UART_STOP_BITS_1,
                .p_callback      = R_BLE_GTL_UartCallback,
                .rxi_ipl         = (2),
                .txi_ipl         = (2),
                .eri_ipl         = (BSP_IRQ_DISABLED),
#if defined(VECTOR_NUMBER_SAU0_UART_RXI0)
                .rxi_irq         = VECTOR_NUMBER_SAU0_UART_RXI0,
#else
                .rxi_irq         = FSP_INVALID_VECTOR,
#endif
#if defined(VECTOR_NUMBER_SAU0_UART_TXI0)
                .txi_irq         = VECTOR_NUMBER_SAU0_UART_TXI0,
#else
                .txi_irq         = FSP_INVALID_VECTOR,
#endif
#if defined(VECTOR_NUMBER_SAU0_UART_ERRI0)
                .eri_irq         = VECTOR_NUMBER_SAU0_UART_ERRI0,
#else
                .eri_irq         = FSP_INVALID_VECTOR,
#endif
                .p_context       = NULL,
                .p_extend        = &g_uart0_cfg_extend,

#define RA_NOT_DEFINED (1)
#if (RA_NOT_DEFINED == RA_NOT_DEFINED)
                .p_transfer_tx   = NULL,
#else
                .p_transfer_tx   = &RA_NOT_DEFINED,
#endif
#if (RA_NOT_DEFINED == RA_NOT_DEFINED)
                .p_transfer_rx   = NULL,
#else
                .p_transfer_rx   = &RA_NOT_DEFINED,
#endif
#undef RA_NOT_DEFINED
            };

            /* Instance structure to use this module. */
            const uart_instance_t g_uart0 =
            {
                .p_ctrl          = &g_uart0_ctrl,
                .p_cfg           = &g_uart0_cfg,
                .p_api           = &g_uart_on_sau
            };
#define g_ble_abs_transport0_UART_INSTANCE g_uart0
flash_lp_instance_ctrl_t g_flash0_ctrl;
const flash_cfg_t g_flash0_cfg =
{
    .data_flash_bgo      = true,
    .p_callback          = rm_vee_flash_callback,
    .p_context           = &g_vee_ctrl,
    .ipl                 = (2),
#if defined(VECTOR_NUMBER_FCU_FRDYI)
    .irq                 = VECTOR_NUMBER_FCU_FRDYI,
#else
    .irq                 = FSP_INVALID_VECTOR,
#endif
};
/* Instance structure to use this module. */
const flash_instance_t g_flash0 =
{
    .p_ctrl        = &g_flash0_ctrl,
    .p_cfg         = &g_flash0_cfg,
    .p_api         = &g_flash_on_flash_lp
};
rm_vee_flash_instance_ctrl_t g_vee_ctrl;

const rm_vee_flash_cfg_t g_vee_cfg_ext = {
    .p_flash = &g_flash0
};

static uint16_t g_vee_record_offset[16 + 1] = {0};

const rm_vee_cfg_t g_vee_cfg =
{
    .start_addr    = BSP_FEATURE_FLASH_DATA_FLASH_START,
    .num_segments  = 2,
    .total_size    = BSP_DATA_FLASH_SIZE_BYTES,
    .ref_data_size = 0,
    .record_max_id = 16,
    .rec_offset    = &g_vee_record_offset[0],
    .p_callback    = vee_callback,
    .p_context     = NULL,
    .p_extend      = &g_vee_cfg_ext
};

/* Instance structure to use this module. */
const rm_vee_instance_t g_vee =
{
    .p_ctrl        = &g_vee_ctrl,
    .p_cfg         = &g_vee_cfg,
    .p_api         = &g_rm_vee_on_flash
};
ble_abs_instance_ctrl_t g_ble_abs0_ctrl;

st_ble_dev_addr_t g_own_ble_address; /* Runtime populated */

static ble_abs_pairing_parameter_t gs_abs_pairing_param =
{
 .io_capabilitie_local_device = BLE_GAP_IOCAP_NOINPUT_NOOUTPUT,
 .mitm_protection_policy      = BLE_GAP_SEC_MITM_BEST_EFFORT,
 .secure_connection_only      = BLE_GAP_SC_BEST_EFFORT,
 .local_key_distribute        = (uint8_t)( 0),
 .remote_key_distribute       = (uint8_t)( 0),
 .maximum_key_size            = 16,
};

const ble_abs_cfg_t g_ble_abs0_cfg =
{
    .gap_callback = gap_cb,
    .vendor_specific_callback = vs_cb,
    .p_pairing_parameter = &gs_abs_pairing_param,
    .p_gatt_server_callback_list = gs_abs_gatts_cb_param,
    .gatt_server_callback_list_number = 2,
    .p_gatt_client_callback_list = gs_abs_gattc_cb_param,
    .gatt_client_callback_list_number = 2,
#ifdef RM_BLE_ABS_GTL_TRANSPORT_INTERFACE_UART
    .p_uart_instance = &g_ble_abs_transport0_UART_INSTANCE,
    .p_spi_instance = NULL,
    .p_irq_instance = NULL,
#endif
#ifdef RM_BLE_ABS_GTL_TRANSPORT_INTERFACE_SPI
    .p_uart_instance = NULL,
    .p_spi_instance = &g_ble_abs_transport0_SPI_INSTANCE,
    .p_irq_instance = &g_ble_abs_transport0_IRQ_INSTANCE,
#endif
    .p_callback = NULL,
    .p_context = (void *) NULL,
    .p_extend = NULL,
};

/* Instance structure to use this module. */
const ble_abs_instance_t g_ble_abs0 =
{
    .p_ctrl        = &g_ble_abs0_ctrl,
    .p_cfg         = &g_ble_abs0_cfg,
    .p_api         = &g_ble_abs_on_ble
};

extern uint32_t g_fsp_common_thread_count;

                const rm_freertos_port_parameters_t ble_thread_parameters =
                {
                    .p_context = (void *) NULL,
                };

                void ble_thread_create (void)
                {
                    /* Increment count so we will know the number of threads created in the RA Configuration editor. */
                    g_fsp_common_thread_count++;

                    /* Initialize each kernel object. */
                    

                    #if 1
                    ble_thread = xTaskCreateStatic(
                    #else
                    BaseType_t ble_thread_create_err = xTaskCreate(
                    #endif
                        ble_thread_func,
                        (const char *)"BLE Thread",
                        1024/4, // In words, not bytes
                        (void *) &ble_thread_parameters, //pvParameters
                        2,
                        #if 1
                        (StackType_t *)&ble_thread_stack,
                        (StaticTask_t *)&ble_thread_memory
                        #else
                        & ble_thread
                        #endif
                    );

                    #if 1
                    if (NULL == ble_thread)
                    {
                        rtos_startup_err_callback(ble_thread, 0);
                    }
                    #else
                    if (pdPASS != ble_thread_create_err)
                    {
                        rtos_startup_err_callback(ble_thread, 0);
                    }
                    #endif
                }
                static void ble_thread_func (void * pvParameters)
                {
                    /* Initialize common components */
                    rtos_startup_common_init();

                    /* Initialize each module instance. */
                    

                    #if (1 == BSP_TZ_NONSECURE_BUILD) && (1 == 1)
                    /* When FreeRTOS is used in a non-secure TrustZone application, portALLOCATE_SECURE_CONTEXT must be called prior
                     * to calling any non-secure callable function in a thread. The parameter is unused in the FSP implementation.
                     * If no slots are available then configASSERT() will be called from vPortSVCHandler_C(). If this occurs, the
                     * application will need to either increase the value of the "Process Stack Slots" Property in the rm_tz_context
                     * module in the secure project or decrease the number of threads in the non-secure project that are allocating
                     * a secure context. Users can control which threads allocate a secure context via the Properties tab when
                     * selecting each thread. Note that the idle thread in FreeRTOS requires a secure context so the application
                     * will need at least 1 secure context even if no user threads make secure calls. */
                     portALLOCATE_SECURE_CONTEXT(0);
                    #endif

                    /* Enter user code for this thread. Pass task handle. */
                    ble_thread_entry(pvParameters);
                }
