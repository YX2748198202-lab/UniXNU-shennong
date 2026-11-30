// SPDX-License-Identifier: BSD-2-Clause-Patent
#include "FirmwareMemory.h"
#include <Library/BaseMemoryLib.h>
#include <Library/FdtLib.h>

STATIC UINT64
ReadCells(CONST UINT32 *Property, UINT32 Cells)
{
    UINT64 Value = Fdt32ToCpu(Property[0]);
    if (Cells == 2) {
        Value = (Value << 32) | Fdt32ToCpu(Property[1]);
    }
    return Value;
}

STATIC UINT32
GetCells(CONST VOID *Fdt, INT32 Node, CONST CHAR8 *Name)
{
    INT32 Length;
    CONST UINT32 *Property = FdtGetProp(Fdt, Node, Name, &Length);
    if (Property == NULL || Length != sizeof(*Property)) {
        return 0;
    }

    UINT32 Count = Fdt32ToCpu(*Property);
    return Count == 1 || Count == 2 ? Count : 0;
}

STATIC BOOLEAN
Enabled(CONST VOID *Fdt, INT32 Node)
{
    INT32 Length;
    CONST CHAR8 *Status = FdtGetProp(Fdt, Node, "status", &Length);
    if (Status == NULL) {
        return Length == -FDT_ERR_NOTFOUND;
    }
    return (Length == sizeof("okay") && CompareMem(Status, "okay", Length) == 0) ||
           (Length == sizeof("ok") && CompareMem(Status, "ok", Length) == 0);
}

STATIC VOID
RecordReservation(FIRMWARE_MEMORY_REPORT *Report, UINT64 Base, UINT64 Size,
                  UINT64 ImageBase, UINT64 ImageEnd)
{
    if (Size == 0 || Base > MAX_UINT64 - Size) {
        ++Report->UnknownReservations;
        return;
    }
    ++Report->Reservations;
    if (Base < ImageEnd && ImageBase < Base + Size) {
        ++Report->ImageOverlaps;
    }
}

STATIC VOID
ReadBanks(CONST VOID *Fdt, FIRMWARE_MEMORY_REPORT *Report)
{
    UINT32 AddressCells = Report->AddressCells;
    UINT32 SizeCells = Report->SizeCells;
    if (AddressCells == 0 || SizeCells == 0) {
        Report->Flags |= MemoryIncomplete;
        return;
    }

    INT32 Stride = (AddressCells + SizeCells) * sizeof(UINT32);
    INT32 Node = FdtFirstSubnode(Fdt, 0);
    for (; Node >= 0; Node = FdtNextSubnode(Fdt, Node)) {
        INT32 Length;
        CONST CHAR8 *Name = FdtGetName(Fdt, Node, &Length);
        if (Name == NULL) {
            Report->Flags |= MemoryIncomplete;
            continue;
        }
        if (!((Length == 6 && CompareMem(Name, "memory", 6) == 0) ||
              (Length > 7 && CompareMem(Name, "memory@", 7) == 0)) ||
            !Enabled(Fdt, Node)) {
            continue;
        }

        CONST UINT32 *Reg = FdtGetProp(Fdt, Node, "reg", &Length);
        if (Reg == NULL || Length <= 0 || Length % Stride != 0) {
            Report->Flags |= MemoryIncomplete;
            continue;
        }
        for (; Length > 0; Length -= Stride, Reg += AddressCells + SizeCells) {
            UINT64 Base = ReadCells(Reg, AddressCells);
            UINT64 Size = ReadCells(Reg + AddressCells, SizeCells);
            if (Size == 0) {
                ++Report->EmptyBanks;
            } else if (Base > MAX_UINT64 - Size) {
                Report->Flags |= MemoryIncomplete;
            } else {
                if (Report->Banks < MemoryBankLimit) {
                    Report->Bank[Report->Banks] = (MEMORY_BANK){Base, Size};
                } else {
                    Report->Flags |= MemoryBanksTruncated;
                }
                ++Report->Banks;
            }
        }
    }
    if (Node != -FDT_ERR_NOTFOUND || (Report->Banks == 0 && Report->EmptyBanks == 0)) {
        Report->Flags |= MemoryIncomplete;
    }
}

// Count the reserve-map entries separately from reserved-memory node ranges.
// Counts can include duplicate descriptions of the same physical interval.
STATIC BOOLEAN
ReadReserveMap(CONST VOID *Fdt, FIRMWARE_MEMORY_REPORT *Report,
               UINT64 ImageBase, UINT64 ImageEnd)
{
    UINT32 Offset = FdtOffsetMemRsvmap(Fdt);
    UINT32 End = MIN(FdtOffsetDtStruct(Fdt), FdtOffsetDtStrings(Fdt));
    if (Offset < sizeof(FDT_HEADER) || Offset % 8 != 0 || Offset > End) {
        return FALSE;
    }
    for (; End - Offset >= 16; Offset += 16) {
        CONST UINT32 *Entry = (CONST UINT32 *)((CONST UINT8 *)Fdt + Offset);
        UINT64 Base = ReadCells(Entry, 2);
        UINT64 Size = ReadCells(Entry + 2, 2);
        if (Base == 0 && Size == 0) {
            return TRUE;
        }
        RecordReservation(Report, Base, Size, ImageBase, ImageEnd);
    }
    return FALSE;
}

STATIC BOOLEAN
ReadReservedNodes(CONST VOID *Fdt, FIRMWARE_MEMORY_REPORT *Report,
                  UINT64 ImageBase, UINT64 ImageEnd)
{
    INT32 Root = FdtPathOffset(Fdt, "/reserved-memory");
    if (Root == -FDT_ERR_NOTFOUND) {
        return TRUE;
    }
    if (Root < 0) {
        return FALSE;
    }
    INT32 Length;
    FdtGetProp(Fdt, Root, "ranges", &Length);
    UINT32 AddressCells = GetCells(Fdt, Root, "#address-cells");
    UINT32 SizeCells = GetCells(Fdt, Root, "#size-cells");
    if (Length != 0 || AddressCells == 0 || SizeCells == 0 ||
        AddressCells != Report->AddressCells || SizeCells != Report->SizeCells) {
        return FALSE;
    }

    INT32 Stride = (AddressCells + SizeCells) * sizeof(UINT32);
    INT32 Node = FdtFirstSubnode(Fdt, Root);
    for (; Node >= 0; Node = FdtNextSubnode(Fdt, Node)) {
        if (!Enabled(Fdt, Node)) {
            continue;
        }
        CONST UINT32 *Reg = FdtGetProp(Fdt, Node, "reg", &Length);
        if (Reg == NULL || Length <= 0 || Length % Stride != 0) {
            ++Report->UnknownReservations;
            continue;
        }
        for (; Length > 0; Length -= Stride, Reg += AddressCells + SizeCells) {
            RecordReservation(Report, ReadCells(Reg, AddressCells),
                              ReadCells(Reg + AddressCells, SizeCells), ImageBase, ImageEnd);
        }
    }
    return Node == -FDT_ERR_NOTFOUND;
}

VOID
ReadFirmwareMemory(CONST VOID *Fdt, UINT64 ImageBase, UINT64 ImageSize,
                   FIRMWARE_MEMORY_REPORT *Report)
{
    ZeroMem(Report, sizeof(*Report));
    // The caller has already checked the FDT extent and the structure blocks.
    if (FdtCheckHeader(Fdt) != 0 || ImageSize == 0 || ImageBase > MAX_UINT64 - ImageSize) {
        Report->Flags = MemoryBadHeader;
        return;
    }

    Report->FdtSize = FdtTotalSize(Fdt);
    Report->AddressCells = GetCells(Fdt, 0, "#address-cells");
    Report->SizeCells = GetCells(Fdt, 0, "#size-cells");
    ReadBanks(Fdt, Report);

    UINT64 ImageEnd = ImageBase + ImageSize;
    BOOLEAN MapOk = ReadReserveMap(Fdt, Report, ImageBase, ImageEnd);
    BOOLEAN NodesOk = ReadReservedNodes(Fdt, Report, ImageBase, ImageEnd);
    if (!MapOk || !NodesOk) {
        Report->Flags |= MemoryReservationsIncomplete;
    }
}
