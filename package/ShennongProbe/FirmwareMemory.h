// SPDX-License-Identifier: BSD-2-Clause-Patent
#ifndef SHENNONG_FIRMWARE_MEMORY_H
#define SHENNONG_FIRMWARE_MEMORY_H

#include <Base.h>

enum {
    MemoryBankLimit = 4,
    MemoryBadHeader = 1,
    MemoryIncomplete = 2,
    MemoryReservationsIncomplete = 4,
    MemoryBanksTruncated = 8
};

typedef struct {
    UINT64 Base;
    UINT64 Size;
} MEMORY_BANK;

typedef struct {
    UINT32 Flags;
    UINT32 FdtSize;
    UINT32 AddressCells;
    UINT32 SizeCells;
    UINT32 Banks;
    UINT32 EmptyBanks;
    UINT32 Reservations;
    UINT32 UnknownReservations;
    UINT32 ImageOverlaps;
    MEMORY_BANK Bank[MemoryBankLimit];
} FIRMWARE_MEMORY_REPORT;

VOID ReadFirmwareMemory(CONST VOID *Fdt, UINT64 ImageBase, UINT64 ImageSize,
                        FIRMWARE_MEMORY_REPORT *Report);

#endif
