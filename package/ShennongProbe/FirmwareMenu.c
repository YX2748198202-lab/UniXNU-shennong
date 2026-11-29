// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <PiDxe.h>
#include <Library/BaseMemoryLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/BlockIo.h>
#include <Protocol/DevicePath.h>
#include <Protocol/FirmwareVolume2.h>
#include <Protocol/LoadedImage.h>
#include <Protocol/SimpleFileSystem.h>

#define MENU_BLOCK_SIZE 512
#define MENU_VOLUME_BYTES 1474560

STATIC CONST EFI_GUID mMenuApp = {
    0x9b665204, 0xa133, 0x47a2, {0x93, 0x96, 0x9e, 0x2b, 0x37, 0x0a, 0x4e, 0x25}
};
STATIC CONST EFI_GUID mMenuFat = {
    0xfc729c13, 0x8f8b, 0x43d3, {0xa5, 0xfc, 0xbc, 0x53, 0x2b, 0xe2, 0xa7, 0x96}
};

STATIC CONST UINT8 *mVolume;

#pragma pack(1)
STATIC struct {
    VENDOR_DEVICE_PATH Vendor;
    EFI_DEVICE_PATH_PROTOCOL End;
} mMenuPath = {
    {{HARDWARE_DEVICE_PATH, HW_VENDOR_DP, {sizeof(VENDOR_DEVICE_PATH), 0}},
     {0xfc729c13, 0x8f8b, 0x43d3, {0xa5, 0xfc, 0xbc, 0x53, 0x2b, 0xe2, 0xa7, 0x96}}},
    {END_DEVICE_PATH_TYPE, END_ENTIRE_DEVICE_PATH_SUBTYPE, {sizeof(EFI_DEVICE_PATH_PROTOCOL), 0}}
};
#pragma pack()

STATIC EFI_BLOCK_IO_MEDIA mMenuMedia = {
    .MediaPresent = TRUE,
    .ReadOnly = TRUE,
    .BlockSize = MENU_BLOCK_SIZE,
    .IoAlign = 1,
    .LastBlock = MENU_VOLUME_BYTES / MENU_BLOCK_SIZE - 1
};

STATIC EFI_STATUS EFIAPI
MenuReset(EFI_BLOCK_IO_PROTOCOL *This, BOOLEAN ExtendedVerification)
{
    (VOID)This;
    (VOID)ExtendedVerification;
    return EFI_SUCCESS;
}

STATIC EFI_STATUS EFIAPI
MenuRead(EFI_BLOCK_IO_PROTOCOL *This, UINT32 MediaId, EFI_LBA Lba, UINTN Size, VOID *Buffer)
{
    if (MediaId != This->Media->MediaId) {
        return EFI_MEDIA_CHANGED;
    }
    if (Buffer == NULL || Lba > This->Media->LastBlock) {
        return EFI_INVALID_PARAMETER;
    }
    if (Size % MENU_BLOCK_SIZE != 0) {
        return EFI_BAD_BUFFER_SIZE;
    }
    if (Size / MENU_BLOCK_SIZE > This->Media->LastBlock + 1 - Lba) {
        return EFI_INVALID_PARAMETER;
    }
    CopyMem(Buffer, mVolume + (UINTN)Lba * MENU_BLOCK_SIZE, Size);
    return EFI_SUCCESS;
}

STATIC EFI_STATUS EFIAPI
MenuWrite(EFI_BLOCK_IO_PROTOCOL *This, UINT32 MediaId, EFI_LBA Lba, UINTN Size, VOID *Buffer)
{
    (VOID)This;
    (VOID)MediaId;
    (VOID)Lba;
    (VOID)Size;
    (VOID)Buffer;
    return EFI_WRITE_PROTECTED;
}

STATIC EFI_STATUS EFIAPI
MenuFlush(EFI_BLOCK_IO_PROTOCOL *This)
{
    (VOID)This;
    return EFI_SUCCESS;
}

STATIC EFI_BLOCK_IO_PROTOCOL mMenuBlockIo = {
    EFI_BLOCK_IO_PROTOCOL_REVISION, &mMenuMedia, MenuReset, MenuRead, MenuWrite, MenuFlush
};

STATIC EFI_STATUS
ReadMenuSection(EFI_FIRMWARE_VOLUME2_PROTOCOL *Volume, CONST EFI_GUID *Guid,
                EFI_SECTION_TYPE Type, VOID **Data, UINTN *Length)
{
    UINT32 Authentication;
    EFI_STATUS Status = Volume->ReadSection(Volume, Guid, Type, 0, Data, Length, &Authentication);
    if (!EFI_ERROR(Status) && (Authentication & EFI_AUTH_STATUS_TEST_FAILED) != 0) {
        gBS->FreePool(*Data);
        return EFI_SECURITY_VIOLATION;
    }
    return Status;
}

EFI_STATUS
PresentBoardMenu(EFI_HANDLE Parent)
{
    EFI_LOADED_IMAGE_PROTOCOL *Loaded;
    EFI_STATUS Status = gBS->HandleProtocol(Parent, &gEfiLoadedImageProtocolGuid, (VOID **)&Loaded);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    EFI_FIRMWARE_VOLUME2_PROTOCOL *Volume;
    Status = gBS->HandleProtocol(Loaded->DeviceHandle, &gEfiFirmwareVolume2ProtocolGuid, (VOID **)&Volume);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    VOID *Bytes = NULL;
    UINTN Length = 0;
    Status = ReadMenuSection(Volume, &mMenuFat, EFI_SECTION_RAW, &Bytes, &Length);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    if (Length != MENU_VOLUME_BYTES || ((UINT8 *)Bytes)[510] != 0x55 || ((UINT8 *)Bytes)[511] != 0xaa) {
        gBS->FreePool(Bytes);
        return EFI_COMPROMISED_DATA;
    }

    mVolume = Bytes;
    EFI_HANDLE RamHandle = NULL;
    Status = gBS->InstallMultipleProtocolInterfaces(&RamHandle,
               &gEfiDevicePathProtocolGuid, &mMenuPath,
               &gEfiBlockIoProtocolGuid, &mMenuBlockIo, NULL);
    if (EFI_ERROR(Status)) {
        mVolume = NULL;
        gBS->FreePool(Bytes);
        return Status;
    }

    // The protocol keeps its FV-extracted buffer alive through board BDS.
    Status = gBS->ConnectController(RamHandle, NULL, NULL, TRUE);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    EFI_HANDLE *Volumes;
    UINTN Count;
    Status = gBS->LocateHandleBuffer(ByProtocol, &gEfiSimpleFileSystemProtocolGuid,
                                     NULL, &Count, &Volumes);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    BOOLEAN Expected = Count == 1 && Volumes[0] == RamHandle;
    gBS->FreePool(Volumes);
    if (!Expected) {
        return EFI_SECURITY_VIOLATION;
    }

    Bytes = NULL;
    Length = 0;
    Status = ReadMenuSection(Volume, &mMenuApp, EFI_SECTION_PE32, &Bytes, &Length);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    EFI_HANDLE App = NULL;
    Status = gBS->LoadImage(FALSE, Parent, NULL, Bytes, Length, &App);
    gBS->FreePool(Bytes);
    if (EFI_ERROR(Status)) {
        if (App != NULL) {
            gBS->UnloadImage(App);
        }
        return Status;
    }
    return gBS->StartImage(App, NULL, NULL);
}
