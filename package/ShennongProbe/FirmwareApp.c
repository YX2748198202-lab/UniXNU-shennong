// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <Uefi.h>
#include <PiDxe.h>
#include <Library/HobLib.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Protocol/GraphicsOutput.h>

#include "H1Sec.c"

typedef struct {
    CHAR8 Letter;
    UINT8 Rows[7];
} GLYPH;

STATIC CONST GLYPH mGlyphs[] = {
    {'A', {14, 17, 17, 31, 17, 17, 17}}, {'E', {31, 16, 16, 30, 16, 16, 31}},
    {'F', {31, 16, 16, 30, 16, 16, 16}}, {'G', {14, 17, 16, 23, 17, 17, 14}},
    {'I', {14, 4, 4, 4, 4, 4, 14}},     {'N', {17, 25, 21, 19, 17, 17, 17}},
    {'P', {30, 17, 17, 30, 16, 16, 16}}, {'R', {30, 17, 17, 30, 20, 18, 17}},
    {'U', {17, 17, 17, 17, 17, 17, 14}}, {'X', {17, 17, 10, 4, 10, 17, 17}},
};

STATIC EFI_STATUS
DrawText(EFI_GRAPHICS_OUTPUT_PROTOCOL *Graphics, CONST CHAR8 *Text, UINTN Y, UINTN Scale)
{
    EFI_GRAPHICS_OUTPUT_BLT_PIXEL White = {0xf4, 0xf4, 0xf4, 0};
    UINTN Left = 100;
    while (*Text != '\0') {
        for (UINTN Index = 0; Index < ARRAY_SIZE(mGlyphs); ++Index) {
            if (mGlyphs[Index].Letter != *Text) {
                continue;
            }
            for (UINTN Row = 0; Row < 7; ++Row) {
                for (UINTN Column = 0; Column < 5; ++Column) {
                    if ((mGlyphs[Index].Rows[Row] & (1U << (4 - Column))) == 0) {
                        continue;
                    }
                    EFI_STATUS Status = Graphics->Blt(
                        Graphics, &White, EfiBltVideoFill, 0, 0,
                        Left + Scale * Column, Y + Scale * Row, Scale, Scale, 0
                        );
                    if (EFI_ERROR(Status)) {
                        return Status;
                    }
                }
            }
            break;
        }
        Left += 6 * Scale;
        ++Text;
    }
    return EFI_SUCCESS;
}

EFI_STATUS EFIAPI
FirmwareApp(EFI_HANDLE ImageHandle, EFI_SYSTEM_TABLE *SystemTable)
{
    (VOID)ImageHandle;
    (VOID)SystemTable;
    VOID *Hob = GetFirstGuidHob(&gFdtHobGuid);
    if (Hob == NULL || GET_GUID_HOB_DATA_SIZE(Hob) != sizeof(UINT64)) {
        return EFI_NOT_FOUND;
    }
    UINT64 Address = *(CONST UINT64 *)GET_GUID_HOB_DATA(Hob);
    if (!FindSplash((CONST unsigned char *)(UINTN)Address,
                    (CONST unsigned char *)(UINTN)FIRMWARE_IMAGE_BASE)) {
        return EFI_UNSUPPORTED;
    }

    EFI_GRAPHICS_OUTPUT_PROTOCOL *Graphics;
    EFI_STATUS Status = gBS->LocateProtocol(&gEfiGraphicsOutputProtocolGuid, NULL, (VOID **)&Graphics);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    if (Graphics->Mode == NULL || Graphics->Mode->Info == NULL ||
        Graphics->Mode->FrameBufferBase != DisplayBase ||
        Graphics->Mode->FrameBufferSize > DisplayReservation ||
        Graphics->Mode->FrameBufferSize < DisplayPixels * 600 * sizeof(UINT32) ||
        Graphics->Mode->Info->HorizontalResolution != DisplayPixels ||
        Graphics->Mode->Info->PixelsPerScanLine != DisplayPixels ||
        Graphics->Mode->Info->VerticalResolution < 600 ||
        Graphics->Mode->Info->PixelFormat != PixelBlueGreenRedReserved8BitPerColor) {
        return EFI_UNSUPPORTED;
    }

    // Use the GOP mode established from the pinned board configuration.
    EFI_GRAPHICS_OUTPUT_BLT_PIXEL Background = {0x36, 0x24, 0x14, 0};
    Status = Graphics->Blt(Graphics, &Background, EfiBltVideoFill, 0, 0, 0, 0,
                           DisplayPixels, 600, 0);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    Status = DrawText(Graphics, "UNIXNU UEFI", 190, 13);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    Status = DrawText(Graphics, "EFI APP RUNNING", 345, 9);
    if (EFI_ERROR(Status)) {
        return Status;
    }

    __asm__ volatile("dsb sy" ::: "memory");
    for (;;) {
        __asm__ volatile("wfe");
    }
}
