/* generated vector source file - do not edit */
        #include "bsp_api.h"
        /* Do not build these data structures if no interrupts are currently allocated because IAR will have build errors. */
        #if VECTOR_DATA_IRQ_COUNT > 0
        BSP_DONT_REMOVE const fsp_vector_t g_vector_table[BSP_ICU_VECTOR_NUM_ENTRIES] BSP_PLACE_IN_SECTION(BSP_SECTION_APPLICATION_VECTORS) =
        {
                        [8] = r_icu_isr, /* ICU IRQ6 (External pin interrupt 6) */
            [11] = fcu_frdyi_isr, /* FCU FRDYI (Flash ready interrupt) */
            [18] = sau_uart_txi_isr, /* SAU0 UART TXI0 (SAU UART TX 0/I2C 00/SPI 00) */
            [27] = sau_uart_rxi_isr, /* SAU0 UART RXI0 (SAU UART RX 0/I2C 01/SPI 01) */
            [42] = iica_master_txrxi_isr, /* IICA1 TXRXI (End of IICA1 communication) */
        };
        #if BSP_FEATURE_ICU_HAS_IELSR
        const bsp_interrupt_event_t g_interrupt_event_link_select[BSP_ICU_VECTOR_NUM_ENTRIES] =
        {
            [8] = BSP_PRV_VECT_ENUM(EVENT_ICU_IRQ6,GROUP0), /* ICU IRQ6 (External pin interrupt 6) */
            [11] = BSP_PRV_VECT_ENUM(EVENT_FCU_FRDYI,GROUP3), /* FCU FRDYI (Flash ready interrupt) */
            [18] = BSP_PRV_VECT_ENUM(EVENT_SAU0_UART_TXI0,GROUP2), /* SAU0 UART TXI0 (SAU UART TX 0/I2C 00/SPI 00) */
            [27] = BSP_PRV_VECT_ENUM(EVENT_SAU0_UART_RXI0,GROUP3), /* SAU0 UART RXI0 (SAU UART RX 0/I2C 01/SPI 01) */
            [42] = BSP_PRV_VECT_ENUM(EVENT_IICA1_TXRXI,FIXED), /* IICA1 TXRXI (End of IICA1 communication) */
        };
        #endif
        #endif
