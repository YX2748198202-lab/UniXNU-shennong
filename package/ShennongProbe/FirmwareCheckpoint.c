// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <Uefi.h>
#include <Library/HobLib.h>

#define H1_FIRMWARE_MARKER
#include "H1Sec.c"

EFI_STATUS
EFIAPI
FirmwareCheckpoint(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    (VOID)ImageHandle;
    (VOID)SystemTable;
    VOID *Hob = GetFirstGuidHob(&gFdtHobGuid);
    if (Hob != NULL && GET_GUID_HOB_DATA_SIZE(Hob) == sizeof(UINT64)) {
        UINT64 Address = *(CONST UINT64 *)GET_GUID_HOB_DATA(Hob);
        H1FirmwareMarker((CONST unsigned char *)(UINTN)Address,
                         (CONST unsigned char *)(UINTN)FIRMWARE_IMAGE_BASE, 3);
    }
    for (;;) {
        __asm__ volatile("wfe");
    }
}
