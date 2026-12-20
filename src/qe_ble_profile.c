/*
 *  File Name    : qe_ble_profile.c
 *  Description  : C source file containing the GATT profile table read by the DA14531 GTL driver
 *  Creation Date: 2025-12-15
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#include "qe_ble_profile.h"

/* Entry [0] is the profile header: the driver reads its encapsulated_attributes as the total number of entries */
attribute_t qe_ble_profile[QE_ATTRIBUTE_HANDLE_PROFILE_END] = {
	{ .handle = 0, .encapsulated_attributes = QE_ATTRIBUTE_HANDLE_PROFILE_END },
};
