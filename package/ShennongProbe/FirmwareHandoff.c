// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <PiDxe.h>
#include <Library/BaseMemoryLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/FirmwareVolume2.h>
#include <Protocol/LoadedImage.h>
#include <Protocol/SimpleFileSystem.h>
#include <Protocol/UniXNULoader.h>

STATIC EFI_GUID mDarwinBootFile = {
    0x9dc10c51, 0xbd4b, 0x473b, {0xab, 0x00, 0xe2, 0xde, 0x73, 0x83, 0x40, 0xa7}
};

EFI_STATUS
BootDarwinFromFirmwareVolume(EFI_HANDLE Parent, VOID (*ReportStage)(unsigned, EFI_STATUS))
{
    ReportStage(1, 0);
    EFI_LOADED_IMAGE_PROTOCOL *Loaded;
    EFI_STATUS Status = gBS->HandleProtocol(Parent, &gEfiLoadedImageProtocolGuid, (VOID **)&Loaded);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    EFI_HANDLE Volume = Loaded->DeviceHandle;
    EFI_FIRMWARE_VOLUME2_PROTOCOL *FirmwareVolume;
    Status = gBS->HandleProtocol(Volume, &gEfiFirmwareVolume2ProtocolGuid, (VOID **)&FirmwareVolume);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    ReportStage(2, 0);
#ifndef FIRMWARE_H2_MAPPED_INPUTS
    // Connect only the already identified in-memory firmware-volume handle.
    Status = gBS->ConnectController(Volume, NULL, NULL, FALSE);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *FileSystem;
    Status = gBS->HandleProtocol(Volume, &gEfiSimpleFileSystemProtocolGuid, (VOID **)&FileSystem);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    EFI_FILE_PROTOCOL *Root;
    Status = FileSystem->OpenVolume(FileSystem, &Root);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    // Check that the pinned FV driver exposes the target as a read-only file.
    EFI_FILE_PROTOCOL *File;
    Status = Root->Open(Root, &File, L"kernel.macho", EFI_FILE_MODE_READ | EFI_FILE_MODE_WRITE, 0);
    if (!EFI_ERROR(Status)) {
        File->Close(File);
        Root->Close(Root);
        return EFI_SECURITY_VIOLATION;
    }
    if (Status != EFI_WRITE_PROTECTED) {
        Root->Close(Root);
        return Status;
    }
    Status = Root->Open(Root, &File, L"kernel.macho", EFI_FILE_MODE_READ, 0);
    if (EFI_ERROR(Status)) {
        Root->Close(Root);
        return Status;
    }
    File->Close(File);
    Root->Close(Root);
#endif

    ReportStage(3, 0);
    VOID *Bytes = NULL;
    UINTN Length = 0;
    UINT32 Authentication;
    Status = FirmwareVolume->ReadSection(FirmwareVolume, &mDarwinBootFile, EFI_SECTION_PE32,
                                         0, &Bytes, &Length, &Authentication);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    EFI_HANDLE Driver = NULL;
    if ((Authentication & EFI_AUTH_STATUS_TEST_FAILED) == 0) {
        Status = gBS->LoadImage(FALSE, Parent, NULL, Bytes, Length, &Driver);
    } else {
        Status = EFI_SECURITY_VIOLATION;
    }
    gBS->FreePool(Bytes);
    if (EFI_ERROR(Status)) {
        if (Driver != NULL) {
            gBS->UnloadImage(Driver);
        }
        return Status;
    }
    ReportStage(4, 0);
    Status = gBS->StartImage(Driver, NULL, NULL);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    UNIXNU_LOADER_PROTOCOL *Loader;
    Status = gBS->HandleProtocol(Driver, &gUniXNULoaderProtocolGuid, (VOID **)&Loader);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    if (Loader->Revision != UNIXNU_LOADER_REVISION || Loader->Boot == NULL) {
        return EFI_INCOMPATIBLE_VERSION;
    }

    UNIXNU_LOADER_BOOT_REQUEST Request;
    ZeroMem(&Request, sizeof(Request));
    Request.Volume = Volume;
    Request.KernelPath = L"kernel.macho";
#ifdef FIRMWARE_KALLOC_BUDGET_WITNESS
    // Fixed-view policy replay fits the native 32-slot limit with this diagnostic budget.
    Request.BootArgs = L"kt_fixed_zones=120";
#endif
    ReportStage(5, 0);
    return Loader->Boot(Loader, &Request);
}
