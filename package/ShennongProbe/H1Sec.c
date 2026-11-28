/* The only external write is a bounded marker in the ABL splash reservation. */
#include <stddef.h>
#include <stdint.h>

enum {
    FdtLimit = 2 * 1024 * 1024,
    DisplayPixels = 1440,
    BandRows = 16,
    MarkerPixels = DisplayPixels * BandRows * 6,
    DisplayReservation = 0x02b00000u
};

static const uint32_t DisplayBase = 0xfc400000u;

static uint32_t
Be32(const unsigned char *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

static int
Equal(const unsigned char *p, unsigned length, const char *name)
{
    while (length && *p && *p == (unsigned char)*name) {
        ++p;
        ++name;
        --length;
    }
    return length && !*p && !*name;
}

static int
Disjoint(uintptr_t a, size_t aSize, uintptr_t b, size_t bSize)
{
    return a + aSize <= b || b + bSize <= a;
}

static int
FindSplash(const unsigned char *fdt, const unsigned char *image)
{
    const uint32_t total = Be32(fdt + 4);
    if (Be32(fdt) != 0xd00dfeed || total < 40 || total > FdtLimit ||
        Be32(fdt + 20) < 17 || !Disjoint((uintptr_t)fdt, total, DisplayBase, DisplayReservation) ||
        !Disjoint((uintptr_t)image, *(const uint64_t *)(image + 16), DisplayBase, DisplayReservation)) {
        return 0;
    }
    const uint32_t tree = Be32(fdt + 8);
    const uint32_t strings = Be32(fdt + 12);
    const uint32_t stringsSize = Be32(fdt + 32);
    const uint32_t treeSize = Be32(fdt + 36);
    if (tree < 40 || tree % 4 || tree > total || treeSize > total - tree ||
        strings < 40 || strings > total || stringsSize > total - strings ||
        !Disjoint(tree, treeSize, strings, stringsSize)) {
        return 0;
    }

    int depth = 0;
    int reserved = 0;
    int splash = 0;
    int found = 0;
    uint32_t offset = tree;
    const uint32_t end = tree + treeSize;
    while (end - offset >= 4) {
        const uint32_t token = Be32(fdt + offset);
        offset += 4;
        switch (token) {
        case 1: {
            const uint32_t start = offset;
            while (offset < end && fdt[offset]) {
                ++offset;
            }
            if (offset == end || ((offset + 4) & ~3u) > end) {
                return 0;
            }
            ++depth;
            const uint32_t nameBytes = offset - start + 1;
            if (depth == 2) {
                reserved = Equal(fdt + start, nameBytes, "reserved-memory");
            } else if (depth == 3) {
                splash = reserved && Equal(fdt + start, nameBytes, "splash_region");
            }
            offset = (offset + 4) & ~3u;
            break;
        }
        case 2:
            if (depth == 0) {
                return 0;
            }
            --depth;
            break;
        case 3: {
            if (end - offset < 8 || depth == 0) {
                return 0;
            }
            const uint32_t length = Be32(fdt + offset);
            const uint32_t name = Be32(fdt + offset + 4);
            offset += 8;
            if (name >= stringsSize || length > end - offset ||
                ((length + 3) & ~3u) > end - offset) {
                return 0;
            }
            if (depth == 3 && splash && Equal(fdt + strings + name, stringsSize - name, "reg")) {
                if (found || length != 16 || Be32(fdt + offset) || Be32(fdt + offset + 8) ||
                    Be32(fdt + offset + 4) != DisplayBase ||
                    Be32(fdt + offset + 12) < MarkerPixels * 4 ||
                    Be32(fdt + offset + 12) > DisplayReservation) {
                    return 0;
                }
                found = 1;
            }
            offset += (length + 3) & ~3u;
            break;
        }
        case 4:
            break;
        case 9:
            return depth == 0 && found;
        default:
            return 0;
        }
    }
    return 0;
}

void
H1Draw(const unsigned char *fdt, const unsigned char *image)
{
    if (!FindSplash(fdt, image)) {
        return;
    }

    // Distinct 1:2:1:2 light/dark bands across the first nominal rows.
    // Matching R, G and B bytes make their ordering immaterial.
    volatile uint32_t *pixel = (volatile uint32_t *)(uintptr_t)DisplayBase;
    const uint32_t colors[] = {0xffffffffu, 0xff202020u, 0xffffffffu, 0xff202020u};
    const unsigned rows[] = {1, 2, 1, 2};
    for (unsigned band = 0; band < 4; ++band) {
        const unsigned pixels = DisplayPixels * BandRows * rows[band];
        for (unsigned index = 0; index < pixels; ++index) {
            *pixel++ = colors[band];
        }
    }
    __asm__ volatile("dsb sy" ::: "memory");
}
