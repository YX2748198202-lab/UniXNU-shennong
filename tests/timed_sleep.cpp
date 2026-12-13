// Exercise the board's actual enable, suspend routing and deadline logic.
// No host fixture can establish GIC delivery or PSCI firmware behavior.
#include <cassert>
#include <cstdint>

using boolean_t = int;
static constexpr uint64_t ARMCPU_SLEEP_NEVER = UINT64_MAX;
static uint64_t gCounterHz = 19200000;
static uint64_t gDist = 1;
static bool gSleepEnabled, gSleepHvc, conduit = true, quiescing = true;
static uint32_t gSleepWakeAfterS, armcpu_gic_ready = 1;
static struct { unsigned phase; } armcpu_sleep_stats;
static unsigned waits;

enum Event { Invalid, PoweredOff };
[[noreturn]] static void panic(const char *) { throw Invalid; }
static bool psciConduit(bool *) { return conduit; }
static bool ml_is_quiescing() { return quiescing; }
[[noreturn]] static void sleepCoreOff() { throw PoweredOff; }
static void sleepBootWait() { ++waits; }

static bool configure(unsigned sleep, unsigned wakeAfter, bool skipGic = false) {
#include "configure.inc"
    return gSleepEnabled;
}
static uint64_t deadline(uint64_t start) {
#include "deadline.inc"
    return wakeAt;
}
#include "provider.inc"

template <typename F> static void expect(Event expected, F run) {
    try { run(); } catch (Event observed) { assert(observed == expected); return; }
    assert(false);
}

int main() {
    assert(!configure(0, 1));
    assert(!configure(1, 0));
    assert(!configure(1, 2, true));
    gDist = 0;
    assert(!configure(1, 2));
    gDist = 1;
    conduit = false;
    assert(!configure(1, 2));
    conduit = true;
    gCounterHz = 0;
    assert(!configure(1, 2));
    expect(Invalid, [] { shennong_platform_sleep(true); });
    gCounterHz = 19200000;
    assert(configure(1, 2));
    assert(deadline(123) == 38400123);
    expect(Invalid, [] { deadline(UINT64_MAX - 38400000); });
    expect(Invalid, [] { deadline(UINT64_MAX - 2); });
    gCounterHz = UINT64_MAX;
    expect(Invalid, [] { deadline(0); });
    gCounterHz = 19200000;
    quiescing = false;
    expect(Invalid, [] { shennong_platform_sleep(false); });
    quiescing = true;
    armcpu_gic_ready = 0;
    expect(Invalid, [] { shennong_platform_sleep(true); });
    armcpu_gic_ready = 1;
    expect(PoweredOff, [] { shennong_platform_sleep(false); });
    assert(!waits && !armcpu_sleep_stats.phase);
    shennong_platform_sleep(true);
    assert(waits == 1 && armcpu_sleep_stats.phase == 1);
}
