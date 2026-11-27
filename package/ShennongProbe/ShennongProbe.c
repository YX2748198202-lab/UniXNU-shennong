// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <Uefi.h>

#define READ_SYSREG(Reg, Value) __asm__ volatile ("mrs %0, " #Reg : "=r" (Value))

STATIC EFI_STATUS
Report (
  IN EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL  *Console,
  IN CONST CHAR16                     *Key,
  IN UINT64                           Value
  )
{
  STATIC CONST CHAR16  Hex[] = L"0123456789abcdef";
  CHAR16               Line[64];
  UINTN                Index;
  UINTN                Digit;

  for (Index = 0; Key[Index] != L'\0'; ++Index) {
    if (Index >= ARRAY_SIZE (Line) - 20) {
      return EFI_INVALID_PARAMETER;
    }

    Line[Index] = Key[Index];
  }

  Line[Index++] = L'=';
  for (Digit = 0; Digit < 16; ++Digit) {
    Line[Index++] = Hex[(Value >> ((15 - Digit) * 4)) & 0xf];
  }

  Line[Index++] = L'\r';
  Line[Index++] = L'\n';
  Line[Index]   = L'\0';
  return Console->OutputString (Console, Line);
}

EFI_STATUS
EFIAPI
ShennongProbeEntry (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL  *Console;
  EFI_STATUS                       Status;
  UINT64                           El;
  UINT64                           Value;

  (VOID)ImageHandle;
  if ((SystemTable == NULL) || (SystemTable->ConOut == NULL)) {
    return EFI_UNSUPPORTED;
  }

  Console = SystemTable->ConOut;
  Status  = Console->OutputString (Console, L"ShennongProbe/1: current UEFI core only\r\n");
  if (EFI_ERROR (Status)) {
    return Status;
  }

  READ_SYSREG (CurrentEL, El);
  Status = Report (Console, L"CurrentEL", El >> 2);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  if ((El != 4) && (El != 8)) {
    return EFI_UNSUPPORTED;
  }

  // Report before attempting the next read, so the last line is a diagnostic checkpoint.
  READ_SYSREG (MPIDR_EL1, Value);
  Status = Report (Console, L"MPIDR_EL1", Value);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  READ_SYSREG (CNTFRQ_EL0, Value);
  Status = Report (Console, L"CNTFRQ_EL0", Value);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  READ_SYSREG (ID_AA64MMFR0_EL1, Value);
  Status = Report (Console, L"ID_AA64MMFR0_EL1", Value);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  READ_SYSREG (ID_AA64ISAR1_EL1, Value);
  Status = Report (Console, L"ID_AA64ISAR1_EL1", Value);
  if (EFI_ERROR (Status)) {
    return Status;
  }

  READ_SYSREG (ID_AA64ISAR2_EL1, Value);
  Status = Report (Console, L"ID_AA64ISAR2_EL1", Value);
  if (EFI_ERROR (Status) || (El != 8)) {
    return Status;
  }

  // Do not attempt to read EL2 state from EL1. No key or control register writes.
  READ_SYSREG (HCR_EL2, Value);
  return Report (Console, L"HCR_EL2", Value);
}
