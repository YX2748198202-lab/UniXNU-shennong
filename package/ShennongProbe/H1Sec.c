/* The only external write is a bounded marker in the ABL splash reservation. */
#include <stddef.h>
#include <stdint.h>

enum {
    FdtLimit = 2 * 1024 * 1024,
    DisplayPixels = 1440,
    BandRows = 16,
#ifdef FIRMWARE_BDS
    FirmwareBandCount = 8,
#else
    FirmwareBandCount = 6,
#endif
    MarkerPixels = DisplayPixels * BandRows * FirmwareBandCount,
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

#ifdef H1_HANDOFF_HOST_TEST
static int
FindSplashAt(const unsigned char *fdt, const unsigned char *image, uintptr_t fdtBase)
#else
static int
FindSplash(const unsigned char *fdt, const unsigned char *image)
#endif
{
#ifndef H1_HANDOFF_HOST_TEST
    const uintptr_t fdtBase = (uintptr_t)fdt;
#endif
    const uint32_t total = Be32(fdt + 4);
    if (Be32(fdt) != 0xd00dfeed || total < 40 || total > FdtLimit ||
        Be32(fdt + 20) < 17 || !Disjoint(fdtBase, total, DisplayBase, DisplayReservation) ||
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
#ifdef H1_PAYLOAD_BYTES
    // DXE only maps the board's FDT window for ABL-supplied data.
    if (fdtBase < FDT_WINDOW_BASE || fdtBase > FDT_WINDOW_END ||
        total > FDT_WINDOW_END - fdtBase) {
        return 0;
    }
    uint64_t initrdStart = 0;
    uint64_t initrdEnd = 0;
    unsigned initrdProperties = 0;
    int chosen = 0;
    int sawChosen = 0;
    int sawRoot = 0;
#endif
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
#ifdef H1_PAYLOAD_BYTES
            if (depth == 1) {
                if (sawRoot || nameBytes != 1) {
                    return 0;
                }
                sawRoot = 1;
            }
            if (depth == 2) {
                chosen = Equal(fdt + start, nameBytes, "chosen");
                // libfdt may also resolve a unit-address variant of the name.
                if (nameBytes > 7 && fdt[start] == 'c' && fdt[start + 1] == 'h' &&
                    fdt[start + 2] == 'o' && fdt[start + 3] == 's' &&
                    fdt[start + 4] == 'e' && fdt[start + 5] == 'n' &&
                    fdt[start + 6] == '@') {
                    return 0;
                }
                if (chosen && sawChosen) {
                    return 0;
                }
                sawChosen |= chosen;
            }
#endif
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
#ifdef H1_PAYLOAD_BYTES
            if (depth == 2 && chosen) {
                const unsigned char *key = fdt + strings + name;
                const unsigned nameSize = stringsSize - name;
                unsigned bit = Equal(key, nameSize, "linux,initrd-start") ? 1u :
                               Equal(key, nameSize, "linux,initrd-end") ? 2u : 0u;
                if (bit != 0) {
                    if ((initrdProperties & bit) || (length != 4 && length != 8)) {
                        return 0;
                    }
                    uint64_t value = Be32(fdt + offset);
                    if (length == 8) {
                        value = (value << 32) | Be32(fdt + offset + 4);
                    }
                    if (bit == 1) {
                        initrdStart = value;
                    } else {
                        initrdEnd = value;
                    }
                    initrdProperties |= bit;
                }
            }
#endif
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
#ifdef H1_PAYLOAD_BYTES
            if (initrdProperties != 3 || initrdStart < FDT_WINDOW_BASE ||
                initrdEnd > FDT_WINDOW_END || initrdEnd <= initrdStart ||
                initrdEnd - initrdStart != H1_PAYLOAD_BYTES ||
                !(initrdEnd <= fdtBase || fdtBase + total <= initrdStart)) {
                return 0;
            }
#endif
            return depth == 0 && found;
        default:
            return 0;
        }
    }
    return 0;
}

#ifndef H1_HANDOFF_HOST_TEST
#if defined(H1_MEASURE) || defined(H2_BDS_STATUS) || defined(FIRMWARE_MEMORY)
enum {
    MeasureWidth = 5,
    MeasureHeight = 7,
    MeasureScaleX = 4,
    MeasureScaleY = 3,
    MeasureSpacing = 23,
    MeasureMargin = 100,
    MeasureFirstRow = 3
};

static const uint8_t HexGlyphs[16][MeasureHeight] = {
    {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14}, {14,17,1,2,4,8,31},
    {30,1,1,14,1,1,30}, {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30},
    {6,8,16,30,17,17,14}, {31,1,2,4,8,8,8}, {14,17,17,14,17,17,14},
    {14,17,17,15,1,2,12}, {14,17,17,31,17,17,17}, {30,17,17,30,17,17,30},
    {14,17,16,16,16,17,14}, {30,17,17,17,17,17,30}, {31,16,16,30,16,16,31},
    {31,16,16,30,16,16,16}
};

static void
PutGlyph(volatile uint32_t *pixel, unsigned x, unsigned y, const uint8_t *glyph)
{
    for (unsigned row = 0; row < MeasureHeight * MeasureScaleY; ++row) {
        for (unsigned col = 0; col < MeasureWidth * MeasureScaleX; ++col) {
            if (glyph[row / MeasureScaleY] & (16u >> (col / MeasureScaleX))) {
                pixel[(y + row) * DisplayPixels + x + col] = 0xffffffffu;
            }
        }
    }
}

static void
PutValueAt(volatile uint32_t *pixel, unsigned x, unsigned line,
           const uint8_t *label, uint64_t value, unsigned digits)
{
    const unsigned y = MeasureFirstRow + line * MeasureSpacing;
    PutGlyph(pixel, x, y, label);
    for (unsigned i = 0; i < digits; ++i) {
        const unsigned digit = (value >> ((digits - 1 - i) * 4)) & 15u;
        PutGlyph(pixel, x + (i + 2) * (MeasureWidth + 1) * MeasureScaleX, y, HexGlyphs[digit]);
    }
}

#ifndef FIRMWARE_MEMORY
static void
PutValue(volatile uint32_t *pixel, unsigned line, const uint8_t *label,
         uint64_t value, unsigned digits)
{
    PutValueAt(pixel, MeasureMargin, line, label, value, digits);
}
#endif

_Static_assert(MeasureFirstRow + 3 * MeasureSpacing + MeasureHeight * MeasureScaleY <= BandRows * 6,
               "measurement rows must fit in the verified marker footprint");
_Static_assert(MeasureMargin + 17 * (MeasureWidth + 1) * MeasureScaleX + MeasureWidth * MeasureScaleX <= DisplayPixels,
               "measurement digits must fit in a nominal row");
#endif

#ifdef H1_MEASURE
static const uint8_t LetterI[MeasureHeight] = {14,4,4,4,4,4,14};
static const uint8_t LetterN[MeasureHeight] = {17,25,21,19,17,17,17};
#endif

void
H1Draw(const unsigned char *fdt, const unsigned char *image
#ifdef H1_MEASURE
       , uint64_t currentEL
#endif
       )
{
    if (!FindSplash(fdt, image)) {
        return;
    }

    volatile uint32_t *pixel = (volatile uint32_t *)(uintptr_t)DisplayBase;
#ifdef H1_MEASURE
    for (unsigned i = 0; i < MarkerPixels; ++i) {
        pixel[i] = 0xff202020u;
    }
    PutValue(pixel, 0, HexGlyphs[14], currentEL >> 2, 1);
    PutValue(pixel, 1, LetterI, (uintptr_t)image, 16);
    PutValue(pixel, 2, HexGlyphs[13], (uintptr_t)fdt, 16);
    PutValue(pixel, 3, LetterN, Be32(fdt + 4), 8);
#else
    // Distinct 1:2:1:2 light/dark bands across the first nominal rows.
    // Matching R, G and B bytes make their ordering immaterial.
    const uint32_t colors[] = {0xffffffffu, 0xff202020u, 0xffffffffu, 0xff202020u};
    const unsigned rows[] = {1, 2, 1, 2};
    for (unsigned band = 0; band < 4; ++band) {
        const unsigned pixels = DisplayPixels * BandRows * rows[band];
        for (unsigned index = 0; index < pixels; ++index) {
            *pixel++ = colors[band];
        }
    }
#endif
    __asm__ volatile("dsb sy" ::: "memory");
}

#ifdef H1_FIRMWARE_MARKER
static void
FlushMarker(unsigned pixels)
{
    uintptr_t ctr;
    __asm__ volatile("mrs %0, ctr_el0" : "=r"(ctr));
    const uintptr_t line = 4ull << ((ctr >> 16) & 15);
    for (uintptr_t address = DisplayBase & ~(line - 1);
         address < DisplayBase + pixels * sizeof(uint32_t); address += line) {
        __asm__ volatile("dc cvac, %0" :: "r"(address) : "memory");
    }
    __asm__ volatile("dsb sy" ::: "memory");
}

#ifdef H2_BDS_STATUS
// The BDS caller has already validated the inherited splash reservation.
static void
H2FirmwareStatus(unsigned stage, uint64_t status)
{
    volatile uint32_t *pixel = (volatile uint32_t *)(uintptr_t)DisplayBase;
    const unsigned rows = MeasureFirstRow + 2 * MeasureSpacing;
    for (unsigned i = 0; i < rows * DisplayPixels; ++i) {
        pixel[i] = 0xff202020u;
    }
    PutValue(pixel, 0, HexGlyphs[0xB], stage, 2);
    PutValue(pixel, 1, HexGlyphs[0xE], status, 16);
    FlushMarker(rows * DisplayPixels);
}
#endif

int
H1FirmwareMarker(const unsigned char *fdt, const unsigned char *image, unsigned phase)
{
    if (phase < 1 || phase > FirmwareBandCount / 2 || !FindSplash(fdt, image)) {
        return 0;
    }

    volatile uint32_t *pixel = (volatile uint32_t *)(uintptr_t)DisplayBase;
    for (unsigned band = 0; band < FirmwareBandCount; ++band) {
        const uint32_t color = band % 2 == 0 && band / 2 < phase ? 0xffffffffu : 0xff202020u;
        for (unsigned i = 0; i < DisplayPixels * BandRows; ++i) {
            *pixel++ = color;
        }
    }

    FlushMarker(MarkerPixels);
    return 1;
}
#endif
#endif /* !H1_HANDOFF_HOST_TEST */
