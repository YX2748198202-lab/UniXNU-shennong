// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <PiDxe.h>
#include <Library/HobLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/Bds.h>
#include <Protocol/BlockIo.h>
#include <Protocol/FaultTolerantWrite.h>
#include <Protocol/SimpleFileSystem.h>

#define H1_FIRMWARE_MARKER
#ifdef FIRMWARE_MENU_WITNESS
STATIC EFI_HANDLE mMenuParent;
EFI_STATUS PresentBoardMenu(EFI_HANDLE Parent);
#endif
#ifdef FIRMWARE_REPORT_LIVE_MEMORY
#define FIRMWARE_MEMORY
#include "FirmwareMemory.h"
#elif defined(FIRMWARE_H2)
#define H2_BDS_STATUS
#endif
#include "H1Sec.c"

#ifdef H2_BDS_STATUS
STATIC EFI_HANDLE mBoardBdsImage;
EFI_STATUS BootDarwinFromFirmwareVolume(EFI_HANDLE Parent, VOID (*ReportStage)(unsigned, EFI_STATUS));

STATIC BOOLEAN mH2Display;
STATIC unsigned mH2Stage;

STATIC VOID
ReportH2Stage(unsigned Stage, EFI_STATUS Status)
{
    mH2Stage = Stage;
    if (mH2Display) {
        H2FirmwareStatus(Stage, Status);
    }
}
#endif

#ifdef FIRMWARE_MEMORY
STATIC VOID
ShowFirmwareMemory(CONST unsigned char *Fdt, CONST unsigned char *Image)
{
    STATIC CONST uint8_t LetterG[MeasureHeight] = {14,17,16,23,17,17,14};
    STATIC CONST uint8_t LetterH[MeasureHeight] = {17,17,17,31,17,17,17};
    STATIC CONST uint8_t LetterS[MeasureHeight] = {15,16,16,14,1,1,30};
    enum { ReportRows = MeasureFirstRow + MemoryBankLimit * MeasureSpacing +
                        MeasureHeight * MeasureScaleY };
    _Static_assert(ReportRows <= BandRows * FirmwareBandCount, "report exceeds splash guard");
    _Static_assert(1170 + 7 * (MeasureWidth + 1) * MeasureScaleX + MeasureWidth * MeasureScaleX
                   <= DisplayPixels, "summary exceeds a scan line");

    FIRMWARE_MEMORY_REPORT Report;
    ReadFirmwareMemory(Fdt, (UINTN)Image, *(const uint64_t *)(Image + 16), &Report);
    volatile uint32_t *Pixel = (volatile uint32_t *)(UINTN)DisplayBase;
    for (unsigned Index = 0; Index < ReportRows * DisplayPixels; ++Index) {
        Pixel[Index] = 0xff202020u;
    }
    PutValueAt(Pixel,   20, 0, HexGlyphs[10], Report.Flags, 2);
    PutValueAt(Pixel,  120, 0, HexGlyphs[11], Report.Banks, 6);
    PutValueAt(Pixel,  310, 0, HexGlyphs[12], (Report.AddressCells << 4) | Report.SizeCells, 2);
    PutValueAt(Pixel,  410, 0, HexGlyphs[13], Report.FdtSize, 6);
    PutValueAt(Pixel,  600, 0, HexGlyphs[14], Report.EmptyBanks, 6);
    PutValueAt(Pixel,  790, 0, HexGlyphs[15], Report.Reservations, 6);
    PutValueAt(Pixel,  980, 0, LetterG, Report.UnknownReservations, 6);
    PutValueAt(Pixel, 1170, 0, LetterH, Report.ImageOverlaps, 6);
    for (unsigned Index = 0; Index < MIN(Report.Banks, MemoryBankLimit); ++Index) {
        PutValueAt(Pixel, 100, Index + 1, HexGlyphs[11], Report.Bank[Index].Base, 16);
        PutValueAt(Pixel, 570, Index + 1, LetterS, Report.Bank[Index].Size, 16);
    }
    FlushMarker(ReportRows * DisplayPixels);
}
#endif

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
        CONST unsigned char *Fdt = (CONST unsigned char *)(UINTN)Address;
        CONST unsigned char *Image = (CONST unsigned char *)(UINTN)FIRMWARE_IMAGE_BASE;
#ifdef FIRMWARE_MEMORY
        // Recheck the mapped window before reading the HOB's pointer in DXE.
        if ((Address & 7) == 0 && Address >= FIRMWARE_FDT_BASE &&
            Address <= FIRMWARE_FDT_END - FdtLimit && H1FirmwareMarker(Fdt, Image, 4)) {
            ShowFirmwareMemory(Fdt, Image);
        }
#elif defined(H2_BDS_STATUS)
        mH2Display = H1FirmwareMarker(Fdt, Image, 4);
#else
        H1FirmwareMarker(Fdt, Image, 4);
#endif
    }
#ifdef H2_BDS_STATUS
    EFI_STATUS Status = BootDarwinFromFirmwareVolume(mBoardBdsImage, ReportH2Stage);
    ReportH2Stage(mH2Stage, Status);
#endif
#ifdef FIRMWARE_MENU_WITNESS
    if (Hob != NULL && GET_GUID_HOB_DATA_SIZE(Hob) == sizeof(UINT64)) {
        PresentBoardMenu(mMenuParent);
    }
#endif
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
#ifdef FIRMWARE_MENU_WITNESS
    mMenuParent = ImageHandle;
#endif
#ifdef H2_BDS_STATUS
    mBoardBdsImage = ImageHandle;
#endif
    return gBS->InstallMultipleProtocolInterfaces(&ImageHandle, &gEfiBdsArchProtocolGuid,
                                                 &mBoardBds, NULL);
}
