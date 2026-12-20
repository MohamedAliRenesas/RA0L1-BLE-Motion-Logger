/* generated thread source file - do not edit */
#include "imu_thread.h"

#if 1
                static StaticTask_t imu_thread_memory;
                #if defined(__ARMCC_VERSION)           /* AC6 compiler */
                static uint8_t imu_thread_stack[1024] BSP_PLACE_IN_SECTION(BSP_UNINIT_SECTION_PREFIX ".stack.thread") BSP_ALIGN_VARIABLE(BSP_STACK_ALIGNMENT);
                #else
                static uint8_t imu_thread_stack[1024] BSP_PLACE_IN_SECTION(BSP_UNINIT_SECTION_PREFIX ".stack.imu_thread") BSP_ALIGN_VARIABLE(BSP_STACK_ALIGNMENT);
                #endif
                #endif
                TaskHandle_t imu_thread;
                void imu_thread_create(void);
                static void imu_thread_func(void * pvParameters);
                void rtos_startup_err_callback(void * p_instance, void * p_data);
                void rtos_startup_common_init(void);
const tau_pwm_channel_cfg_t g_timer_channel_cfg2 =
{
    .channel             = 2,
#define OPERATION_TIMER_MODE_ONE_SHOT (0xFFFFFFFF)
#if (OPERATION_TIMER_MODE_ONE_SHOT == OPERATION_TIMER_MODE_PWM)
    /* Actual pulse width: 0.00204796875 seconds. */  .duty_cycle_counts = (uint16_t) 0xffff,
#else
    /* Actual duty cycle percent: 0%. */.duty_cycle_counts = (uint16_t) 0x0,
#endif
#undef OPERATION_TIMER_MODE_ONE_SHOT
    .output_level        = TAU_PWM_OUTPUT_LEVEL_HIGH,
    .output_polarity     = TAU_PWM_OUTPUT_POLARITY_ACTIVE_HIGH,
    .cycle_end_ipl       = (BSP_IRQ_DISABLED),
#if defined(VECTOR_NUMBER_TAU0_TMI02)
    .cycle_end_irq       = VECTOR_NUMBER_TAU0_TMI02,
#else
    .cycle_end_irq       = FSP_INVALID_VECTOR,
#endif
};
tau_pwm_instance_ctrl_t g_timer_pwm_ctrl;




const tau_pwm_extended_cfg_t g_timer_pwm_extend =
{
    .operation_clock                 = TAU_PWM_OPERATION_CLOCK_CK00,
#define TRIGGER_TAU_PWM_SOURCE_PIN_INPUT (0xFFFFFFFF)
#if (TRIGGER_TAU_PWM_SOURCE_PIN_INPUT == TRIGGER_TAU_PWM_SOURCE_PIN_INPUT)
    .trigger_source                  = TAU_PWM_SOURCE_PIN_INPUT,
#else
    .trigger_source                  = TAU_PWM_SOURCE_ELC_EVENT,
#endif
#undef TRIGGER_TAU_PWM_SOURCE_PIN_INPUT
    .detect_edge                     = TAU_PWM_DETECT_EDGE_FALLING,
    .p_slave_channel_cfgs       =     {
#define RA_NOT_DEFINED (0xFFFFFFFF)
#if (RA_NOT_DEFINED != 2)
    &g_timer_channel_cfg2,
#endif
#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif

#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif

#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif

#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif

#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif

#if (RA_NOT_DEFINED != RA_NOT_DEFINED)
    &g_timer_channel_cfgRA_NOT_DEFINED,
#endif
#undef RA_NOT_DEFINED
    }
};
const timer_cfg_t g_timer_pwm_cfg =
{
    .mode                = TIMER_MODE_PWM,
    /* Actual pulse period: 0.001 seconds. */  .period_counts = (uint32_t) 0x7d00,  .source_div = (timer_source_div_t)BSP_CFG_TAU_CK00,
    .channel             = 0,
    .p_callback          = NULL,
    /** If NULL then do not add & */
#if defined(NULL)
    .p_context           = NULL,
#else
    .p_context           = (void *) &NULL,
#endif
    .p_extend            = &g_timer_pwm_extend,
    .cycle_end_ipl       = (BSP_IRQ_DISABLED),
#if defined(VECTOR_NUMBER_TAU0_TMI00)
    .cycle_end_irq       = VECTOR_NUMBER_TAU0_TMI00,
#else
    .cycle_end_irq       = FSP_INVALID_VECTOR,
#endif
};
/* Instance structure to use this module. */
const timer_instance_t g_timer_pwm =
{
    .p_ctrl        = &g_timer_pwm_ctrl,
    .p_cfg         = &g_timer_pwm_cfg,
    .p_api         = &g_timer_on_tau_pwm
};
#if BSP_TZ_NONSECURE_BUILD
 #if defined(BSP_CFG_CLOCKS_SECURE) && BSP_CFG_CLOCKS_SECURE
  #error "The LPM module requires CGC registers to be non-secure when it is used in a TrustZone Non-secure project."
 #endif
#endif

lpm_instance_ctrl_t g_lpm0_ctrl;

const lpm_cfg_t g_lpm0_cfg =
{
    .low_power_mode     = LPM_MODE_STANDBY,
    .standby_wake_sources       = LPM_STANDBY_WAKE_SOURCE_IRQ6 |  (lpm_standby_wake_source_t) 0,
#if BSP_FEATURE_ICU_HAS_WUPEN2
    .standby_wake_sources_2     =  (lpm_standby_wake_source_2_t) 0,
#endif
#if BSP_FEATURE_LPM_HAS_SNOOZE
    .snooze_cancel_sources      = LPM_SNOOZE_CANCEL_SOURCE_NONE,
    .snooze_request_source      = (lpm_snooze_request_t) 0,
#if BSP_FEATURE_LPM_SNZEDCR_MASK > 0
    .snooze_end_sources         =  (lpm_snooze_end_t) 0,
#endif
    .dtc_state_in_snooze        = LPM_SNOOZE_DTC_DISABLE,
#endif
#if BSP_FEATURE_LPM_HAS_SBYCR_OPE
    .output_port_enable         = 0,
#endif
#if BSP_FEATURE_LPM_HAS_DEEP_STANDBY
    .io_port_state                = 0,
    .power_supply_state           = 0,
    .deep_standby_cancel_source   =  (lpm_deep_standby_cancel_source_t) 0,
    .deep_standby_cancel_edge     =  (lpm_deep_standby_cancel_edge_t) 0,
#if BSP_FEATURE_LPM_HAS_DPSBYCR_DCSSMODE
    .deep_standby_soft_start_mode = 0,
#endif
#endif
#if BSP_FEATURE_LPM_HAS_PDRAMSCR
    .ram_retention_cfg.ram_retention = (uint16_t) ( 0),
    .ram_retention_cfg.tcm_retention = false,
#endif
#if BSP_FEATURE_LPM_HAS_DPSBYCR_SRKEEP
    .ram_retention_cfg.standby_ram_retention = false,
#endif
#if BSP_FEATURE_LPM_HAS_LDO_SKEEP
    .ldo_standby_cfg.pll1_ldo = false,
    .ldo_standby_cfg.pll2_ldo = false,
    .ldo_standby_cfg.hoco_ldo = false,
#endif
#if BSP_FEATURE_LPM_HAS_FLASH_MODE_SELECT
    .lpm_flash_mode_select = LPM_FLASH_MODE_SELECT_ACTIVE,
#endif
#if BSP_FEATURE_LPM_HAS_HOCO_STARTUP_SPEED_MODE
    .lpm_hoco_startup_speed = LPM_HOCO_STARTUP_SPEED_NORMAL_SPEED,
#endif
#if BSP_FEATURE_LPM_HAS_STANDBY_SOSC_SELECT
    .lpm_standby_sosc = LPM_STANDBY_SOSC_ENABLE,
#endif
#if BSP_FEATURE_LPM_HAS_DSLPWUPIRQEN0
    .deep_sleep_wake_source0 = (lpm_deep_sleep_wake_source_t) ( 0),
#endif
#if BSP_FEATURE_LPM_HAS_DSLPWUPIRQEN1
    .deep_sleep_wake_source1 = (lpm_deep_sleep_wake_source_t) ( 0),
#endif
#if BSP_FEATURE_LPM_HAS_DSLPWUPIRQEN2
    .deep_sleep_wake_source2 = (lpm_deep_sleep_wake_source_t) ( 0),
#endif
    .p_extend           = NULL,
};

const lpm_instance_t g_lpm0 =
{
    .p_api = &g_lpm_on_lpm,
    .p_ctrl = &g_lpm0_ctrl,
    .p_cfg = &g_lpm0_cfg
};
iica_master_instance_ctrl_t g_iica_master_ctrl;
const iica_master_extended_cfg_t g_iica_master_extend =
{
    .clock_settings.digital_filter = 0,
    /* Actual calculated bitrate: 99379. IICWH0 duty cycle: 53. IICWL0 duty cycle: 47. */ .clock_settings.iicwl_value = 76,.clock_settings.iicwh_value = 85, .clock_settings.cks_value = 1,
#if defined(PIN_SDAA1)
    .sda_pin_settings.pin = PIN_SDAA1,
#else
    .sda_pin_settings.pin = (bsp_io_port_pin_t) UINT16_MAX,
#endif
#if defined(CFG_SDAA1)
    .sda_pin_settings.cfg = CFG_SDAA1 | (uint32_t) IOPORT_PERIPHERAL_PIN_IO,
#else
    .sda_pin_settings.cfg = (uint32_t) IOPORT_CFG_PORT_DIRECTION_INPUT,
#endif
#if defined(PIN_SCLA1)
    .scl_pin_settings.pin = PIN_SCLA1,
#else
    .scl_pin_settings.pin = (bsp_io_port_pin_t) UINT16_MAX,
#endif
#if defined(CFG_SCLA1)
    .scl_pin_settings.cfg = CFG_SCLA1 | (uint32_t) IOPORT_PERIPHERAL_PIN_IO,
#else
    .scl_pin_settings.cfg = (uint32_t) IOPORT_CFG_PORT_DIRECTION_INPUT,
#endif
};
const i2c_master_cfg_t g_iica_master_cfg =
{
    .channel             = 1,
    .rate                = I2C_MASTER_RATE_STANDARD,
    .slave               = 0x68,
    .addr_mode           = I2C_MASTER_ADDR_MODE_7BIT,
    .p_callback          = iica_cb,
    .p_context           = NULL,
#if defined(VECTOR_NUMBER_IICA1_TXRXI)
    .tei_irq             = VECTOR_NUMBER_IICA1_TXRXI,
#else
    .tei_irq             = FSP_INVALID_VECTOR,
#endif
    .ipl                 = (2),
    .p_extend            = &g_iica_master_extend,
};
/* Instance structure to use this module. */
const i2c_master_instance_t g_iica_master =
{
    .p_ctrl        = &g_iica_master_ctrl,
    .p_cfg         = &g_iica_master_cfg,
    .p_api         = &g_iica_master_on_iica
};
extern uint32_t g_fsp_common_thread_count;

                const rm_freertos_port_parameters_t imu_thread_parameters =
                {
                    .p_context = (void *) NULL,
                };

                void imu_thread_create (void)
                {
                    /* Increment count so we will know the number of threads created in the RA Configuration editor. */
                    g_fsp_common_thread_count++;

                    /* Initialize each kernel object. */
                    

                    #if 1
                    imu_thread = xTaskCreateStatic(
                    #else
                    BaseType_t imu_thread_create_err = xTaskCreate(
                    #endif
                        imu_thread_func,
                        (const char *)"IMU Thread",
                        1024/4, // In words, not bytes
                        (void *) &imu_thread_parameters, //pvParameters
                        1,
                        #if 1
                        (StackType_t *)&imu_thread_stack,
                        (StaticTask_t *)&imu_thread_memory
                        #else
                        & imu_thread
                        #endif
                    );

                    #if 1
                    if (NULL == imu_thread)
                    {
                        rtos_startup_err_callback(imu_thread, 0);
                    }
                    #else
                    if (pdPASS != imu_thread_create_err)
                    {
                        rtos_startup_err_callback(imu_thread, 0);
                    }
                    #endif
                }
                static void imu_thread_func (void * pvParameters)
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
                    imu_thread_entry(pvParameters);
                }
