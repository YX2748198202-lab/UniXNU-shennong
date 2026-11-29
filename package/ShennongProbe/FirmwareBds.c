// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <PiDxe.h>
#include <Library/HobLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/Bds.h>
#include <Protocol/BlockIo.h>
#include <Protocol/FaultTolerantWrite.h>
#include <Protocol/SimpleFileSystem.h>

#define H1_FIRMWARE_MARKER
#include "H1Sec.c"

STATIC VOID EFIAPI
BoardBdsEntry(EFI_BDS_ARCH_PROTOCOL *This)
{
    (VOID)This;
    VOID *Interface;
    // Mirrors the mandatory architecture protocols in the pinned DXE Core.
    // Some of their interfaces are NULL by design, so only check the status.
    EFI_GUID *Required[] = {
        &gEfiSecurityArchProtocolGuid, &gEfiCpuArchProtocolGuid,
        &gEfiMetronomeArchProtocolGuid, &gEfiTimerArchProtocolGuid,
        &gEfiBdsArchProtocolGuid, &gEfiWatchdogTimerArchProtocolGuid,
        &gEfiRuntimeArchProtocolGuid, &gEfiVariableArchProtocolGuid,
        &gEfiVariableWriteArchProtocolGuid, &gEfiCapsuleArchProtocolGuid,
        &gEfiMonotonicCounterArchProtocolGuid, &gEfiResetArchProtocolGuid,
        &gEfiRealTimeClockArchProtocolGuid,
    };
    for (UINTN Index = 0; Index < ARRAY_SIZE(Required); ++Index) {
        if (gBS->LocateProtocol(Required[Index], NULL, &Interface) != EFI_SUCCESS) {
            goto Halt;
        }
    }

    if (gBS->LocateProtocol(&gEfiBlockIoProtocolGuid, NULL, &Interface) != EFI_NOT_FOUND ||
        gBS->LocateProtocol(&gEfiSimpleFileSystemProtocolGuid, NULL, &Interface) != EFI_NOT_FOUND ||
        gBS->LocateProtocol(&gEfiFaultTolerantWriteProtocolGuid, NULL, &Interface) != EFI_NOT_FOUND) {
        goto Halt;
    }

    VOID *Hob = GetFirstGuidHob(&gFdtHobGuid);
    if (Hob != NULL && GET_GUID_HOB_DATA_SIZE(Hob) == sizeof(UINT64)) {
        UINT64 Address = *(CONST UINT64 *)GET_GUID_HOB_DATA(Hob);
        H1FirmwareMarker((CONST unsigned char *)(UINTN)Address,
                         (CONST unsigned char *)(UINTN)FIRMWARE_IMAGE_BASE, 4);
    }
Halt:
    for (;;) {
        __asm__ volatile("wfe");
    }
}

STATIC EFI_BDS_ARCH_PROTOCOL mBoardBds = {BoardBdsEntry};

EFI_STATUS EFIAPI
FirmwareBds(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    (VOID)SystemTable;
    return gBS->InstallMultipleProtocolInterfaces(&ImageHandle, &gEfiBdsArchProtocolGuid,
                                                 &mBoardBds, NULL);
}
