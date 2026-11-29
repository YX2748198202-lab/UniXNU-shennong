// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <Uefi.h>
#include <Library/HobLib.h>

#ifdef FIRMWARE_UEFI_APP
#include <PiDxe.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/FirmwareVolume2.h>
#include <Protocol/LoadedImage.h>

STATIC EFI_GUID mAppFile = {0xb064810b, 0xa091, 0x4454, {0xae, 0xd1, 0xd3, 0xdf, 0xf3, 0x5f, 0xae, 0x94}};

STATIC EFI_STATUS
StartEmbeddedApp(EFI_HANDLE ImageHandle)
{
    EFI_LOADED_IMAGE_PROTOCOL *Loaded;
    EFI_STATUS Status = gBS->HandleProtocol(ImageHandle, &gEfiLoadedImageProtocolGuid, (VOID **)&Loaded);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    EFI_FIRMWARE_VOLUME2_PROTOCOL *Volume;
    Status = gBS->HandleProtocol(Loaded->DeviceHandle, &gEfiFirmwareVolume2ProtocolGuid, (VOID **)&Volume);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    VOID *File = NULL;
    UINTN Size = 0;
    UINT32 AuthenticationStatus;
    Status = Volume->ReadSection(Volume, &mAppFile, EFI_SECTION_PE32, 0, &File, &Size, &AuthenticationStatus);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    EFI_HANDLE App = NULL;
    if ((AuthenticationStatus & EFI_AUTH_STATUS_TEST_FAILED) != 0) {
        gBS->FreePool(File);
        return EFI_SECURITY_VIOLATION;
    }
    Status = gBS->LoadImage(FALSE, ImageHandle, NULL, File, Size, &App);
    gBS->FreePool(File);
    if (EFI_ERROR(Status)) {
        if (App != NULL) {
            gBS->UnloadImage(App);
        }
        return Status;
    }
    return gBS->StartImage(App, NULL, NULL);
}
#endif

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
#ifdef FIRMWARE_UEFI_APP
    StartEmbeddedApp(ImageHandle);
#endif
#ifdef FIRMWARE_BDS
    return EFI_SUCCESS;
#else
    for (;;) {
        __asm__ volatile("wfe");
    }
#endif
}
