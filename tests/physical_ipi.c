// CPU0 sends to CPU1. No GIC or device access in this test.
#include <assert.h>
#include <setjmp.h>
#include <stdatomic.h>
#include <stddef.h>

#define FALSE 0
#define DSB_ISHST 10
#define InitState 0x2000
#define StartedState 0x1000
#define os_atomic_load(a, b) atomic_load_explicit(a, memory_order_##b)
#define __builtin_arm_dsb(x) do { assert(x == DSB_ISHST && !irq_enabled); fenced = 1; } while (0)
#define panic(...) longjmp(fault, 1)

typedef int boolean_t;
typedef struct {
    unsigned cpu_phys_id;
    void *cpu_id;
    _Atomic(unsigned) cpu_flags;
} cpu_data_t;

static jmp_buf fault;
static cpu_data_t cpus[2];
static int irq_enabled, fenced, calls;

static int ml_set_interrupts_enabled(int state) {
    int old = irq_enabled;
    irq_enabled = state;
    return old;
}
static cpu_data_t *getCpuDatap(void) { assert(!irq_enabled); return cpus; }
static int ml_get_cpu_number(unsigned p) { return (p & 65535) == 256 ? 1 : -1; }
static cpu_data_t *cpu_datap(int n) { assert(n == 1); return cpus + 1; }
static void PE_cpu_signal(void *src, void *dst) {
    assert(fenced && !irq_enabled && src == cpus && dst == cpus + 1);
    ++calls;
}

#include "adapter.inc"

static void reject(unsigned p) {
    int prior = calls;
    fenced = 0;
    if (!setjmp(fault)) {
        shennong_signal_cpu(p);
        assert(0 && "unexpected return from invalid IPI");
    }
    assert(calls == prior && !fenced);
}

int main(void) {
    cpus[0].cpu_id = cpus;
    cpus[1].cpu_id = cpus + 1;
    cpus[1].cpu_phys_id = 256;
    cpus[1].cpu_flags = InitState | StartedState;
    for (int i = 0; i < 2; i++) {
        irq_enabled = i;
        fenced = 0;
        shennong_signal_cpu(256);
        assert(calls == i + 1 && irq_enabled == i);
    }
    reject(1);
    reject(0x10100);
    cpus[1].cpu_flags = InitState;
    reject(256);
    cpus[1].cpu_flags = StartedState;
    reject(256);
    cpus[1].cpu_flags = InitState | StartedState;
    cpus[1].cpu_id = NULL;
    reject(256);
    cpus[1].cpu_id = cpus + 1;
    cpus[0].cpu_id = NULL;
    reject(256);
}
