#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

typedef struct { const unsigned char *data; size_t length; } gubid_text;
typedef struct { const unsigned char *data; size_t length; } gubid_bytes;
enum { INVALID_UTF8 = 9, ALLOCATION = 13, BOUNDS = 16, FORMAT = 17, RANGE = 18 };

typedef struct allocation {
    void *data;
    struct allocation *next;
} allocation;
/* Each thread of a program with tasks has its own. */
#ifndef GUBID_THREAD
#ifdef _MSC_VER
#define GUBID_THREAD __declspec(thread)
#else
#define GUBID_THREAD __thread
#endif
#endif
#if defined(__MINGW32__) && !defined(__clang__)
/* MinGW GCC keeps __thread data through libwinpthread-1.dll, so Windows keeps it here. */
#include <windows.h>
static void WINAPI gubid_thread_free(void *block) { free(block); }
static void *gubid_thread_block(volatile LONG *slot, size_t size, const void *initial) {
    DWORD last = GetLastError();
    LONG index = InterlockedCompareExchange(slot, 0, 0);
    if (!index) {
        DWORD made = FlsAlloc(gubid_thread_free);
        if (made == FLS_OUT_OF_INDEXES) abort();
        index = InterlockedCompareExchange(slot, (LONG)made + 1, 0);
        if (index) FlsFree(made);
        else index = (LONG)made + 1;
    }
    void *block = FlsGetValue((DWORD)index - 1);
    if (!block) {
        block = calloc(1, size);
        if (!block || !FlsSetValue((DWORD)index - 1, block)) abort();
        if (initial) memcpy(block, initial, size);
    }
    SetLastError(last);
    return block;
}
static volatile LONG allocations_slot;
#define allocations (*(allocation **)gubid_thread_block(&allocations_slot, sizeof(allocation *), NULL))
#else
static GUBID_THREAD allocation *allocations;
#endif

void gubid_bytes_cleanup(void) {
    while (allocations) {
        allocation *next = allocations->next;
        free(allocations->data);
        free(allocations);
        allocations = next;
    }
}

static unsigned char *allocate(size_t size) {
    unsigned char *data = malloc(size ? size : 1);
    if (!data) return NULL;
    allocation *item = malloc(sizeof(*item));
    if (!item) { free(data); return NULL; }
    item->data = data;
    item->next = allocations;
    allocations = item;
    return data;
}

static int digit(unsigned char value) {
    if (value >= '0' && value <= '9') return value - '0';
    if (value >= 'a' && value <= 'f') return value - 'a' + 10;
    if (value >= 'A' && value <= 'F') return value - 'A' + 10;
    return -1;
}

static int valid_utf8(const unsigned char *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        unsigned char c = s[i++];
        if (c < 0x80) continue;
        if (c >= 0xc2 && c <= 0xdf) {
            if (i >= n || s[i] < 0x80 || s[i] > 0xbf) return 0;
            i++;
        } else if (c >= 0xe0 && c <= 0xef) {
            if (n - i < 2 || s[i] < 0x80 || s[i] > 0xbf ||
                s[i + 1] < 0x80 || s[i + 1] > 0xbf ||
                (c == 0xe0 && s[i] < 0xa0) || (c == 0xed && s[i] >= 0xa0)) return 0;
            i += 2;
        } else if (c >= 0xf0 && c <= 0xf4) {
            if (n - i < 3 || s[i] < 0x80 || s[i] > 0xbf ||
                s[i + 1] < 0x80 || s[i + 1] > 0xbf ||
                s[i + 2] < 0x80 || s[i + 2] > 0xbf ||
                (c == 0xf0 && s[i] < 0x90) || (c == 0xf4 && s[i] >= 0x90)) return 0;
            i += 3;
        } else return 0;
    }
    return 1;
}

int64_t gubid_lib_3_fn_1(gubid_text value, gubid_bytes *result) {
    if (value.length % 2) return FORMAT;
    for (size_t i = 0; i < value.length; i++) if (digit(value.data[i]) < 0) return FORMAT;
    size_t length = value.length / 2;
    unsigned char *data = allocate(length);
    if (!data) return ALLOCATION;
    for (size_t i = 0; i < length; i++)
        data[i] = (unsigned char)((digit(value.data[2 * i]) << 4) | digit(value.data[2 * i + 1]));
    result->data = data;
    result->length = length;
    return 0;
}

int64_t gubid_lib_3_fn_2(gubid_bytes value, gubid_text *result) {
    static const char digits[] = "0123456789abcdef";
    if (value.length > SIZE_MAX / 2) return ALLOCATION;
    unsigned char *data = allocate(value.length * 2);
    if (!data) return ALLOCATION;
    for (size_t i = 0; i < value.length; i++) {
        data[2 * i] = (unsigned char)digits[value.data[i] >> 4];
        data[2 * i + 1] = (unsigned char)digits[value.data[i] & 15];
    }
    result->data = data;
    result->length = value.length * 2;
    return 0;
}

int64_t gubid_lib_3_fn_3(gubid_bytes value, int64_t *result) {
#if SIZE_MAX > INT64_MAX
    if (value.length > INT64_MAX) return RANGE;
#endif
    *result = (int64_t)value.length;
    return 0;
}

static int in_range(gubid_bytes value, int64_t start, uint64_t length) {
    return start >= 0 && (uint64_t)start <= value.length &&
           length <= value.length - (size_t)start;
}

int64_t gubid_lib_3_fn_4(gubid_bytes value, int64_t index, int64_t *result) {
    if (!in_range(value, index, 1)) return BOUNDS;
    *result = value.data[(size_t)index];
    return 0;
}

int64_t gubid_lib_3_fn_5(gubid_bytes value, int64_t start, int64_t length, gubid_bytes *result) {
    if (length < 0 || !in_range(value, start, (uint64_t)length)) return BOUNDS;
    result->data = value.data + (size_t)start;
    result->length = (size_t)length;
    return 0;
}

int64_t gubid_lib_3_fn_6(gubid_bytes a, gubid_bytes b, gubid_bytes *result) {
    if (a.length > SIZE_MAX - b.length) return ALLOCATION;
    unsigned char *data = allocate(a.length + b.length);
    if (!data) return ALLOCATION;
    if (a.length) memcpy(data, a.data, a.length);
    if (b.length) memcpy(data + a.length, b.data, b.length);
    result->data = data;
    result->length = a.length + b.length;
    return 0;
}

int64_t gubid_lib_3_fn_7(gubid_bytes value, int64_t index, int64_t byte, gubid_bytes *result) {
    if (!in_range(value, index, 1)) return BOUNDS;
    if (byte < 0 || byte > 255) return RANGE;
    unsigned char *data = allocate(value.length);
    if (!data) return ALLOCATION;
    memcpy(data, value.data, value.length);
    data[(size_t)index] = (unsigned char)byte;
    result->data = data;
    result->length = value.length;
    return 0;
}

int64_t gubid_lib_3_fn_8(gubid_bytes a, gubid_bytes b, int64_t *result) {
    *result = a.length == b.length && (!a.length || memcmp(a.data, b.data, a.length) == 0);
    return 0;
}

int64_t gubid_lib_3_fn_9(gubid_bytes a, gubid_bytes b, int64_t *result) {
    size_t length = a.length < b.length ? a.length : b.length;
    int comparison = length ? memcmp(a.data, b.data, length) : 0;
    *result = comparison < 0 ? -1 : comparison > 0 ? 1 :
              a.length < b.length ? -1 : a.length > b.length ? 1 : 0;
    return 0;
}

int64_t gubid_lib_3_fn_10(gubid_text value, gubid_bytes *result) {
    result->data = value.data;
    result->length = value.length;
    return 0;
}

int64_t gubid_lib_3_fn_11(gubid_bytes value, gubid_text *result) {
    if (!valid_utf8(value.data, value.length)) return INVALID_UTF8;
    result->data = value.data;
    result->length = value.length;
    return 0;
}

static int64_t read_integer(gubid_bytes value, int64_t offset, unsigned int width,
                            int big_endian, int is_signed, int64_t *result) {
    if (!in_range(value, offset, width)) return BOUNDS;
    uint64_t number = 0;
    for (unsigned int i = 0; i < width; i++) {
        unsigned int shift = 8 * (big_endian ? width - 1 - i : i);
        number |= (uint64_t)value.data[(size_t)offset + i] << shift;
    }
    if (is_signed && width == 8 && number > INT64_MAX)
        *result = -1 - (int64_t)(UINT64_MAX - number);
    else if (is_signed && width == 4 && number > INT32_MAX)
        *result = -1 - (int64_t)(UINT32_MAX - number);
    else *result = (int64_t)number;
    return 0;
}

static int64_t encode_integer(int64_t value, unsigned int width, int big_endian,
                              int is_signed, gubid_bytes *result) {
    if (width == 1 && (value < 0 || value > 255)) return RANGE;
    if (width == 2 && (value < 0 || value > UINT16_MAX)) return RANGE;
    if (width == 4 && !is_signed && (value < 0 || value > UINT32_MAX)) return RANGE;
    if (width == 4 && is_signed && (value < INT32_MIN || value > INT32_MAX)) return RANGE;
    unsigned char *data = allocate(width);
    if (!data) return ALLOCATION;
    uint64_t number = (uint64_t)value;
    for (unsigned int i = 0; i < width; i++) {
        unsigned int shift = 8 * (big_endian ? width - 1 - i : i);
        data[i] = (unsigned char)(number >> shift);
    }
    result->data = data;
    result->length = width;
    return 0;
}

#define READ(ID, WIDTH, BIG, SIGNED) \
int64_t gubid_lib_3_fn_##ID(gubid_bytes b, int64_t offset, int64_t *out) { \
    return read_integer(b, offset, WIDTH, BIG, SIGNED, out); \
}
#define ENCODE(ID, WIDTH, BIG, SIGNED) \
int64_t gubid_lib_3_fn_##ID(int64_t value, gubid_bytes *out) { \
    return encode_integer(value, WIDTH, BIG, SIGNED, out); \
}
READ(12, 2, 0, 0)
READ(13, 2, 1, 0)
READ(14, 4, 0, 0)
READ(15, 4, 1, 0)
READ(16, 8, 0, 1)
READ(17, 8, 1, 1)
ENCODE(18, 2, 0, 0)
ENCODE(19, 2, 1, 0)
ENCODE(20, 4, 0, 0)
ENCODE(21, 4, 1, 0)
ENCODE(22, 8, 0, 1)
ENCODE(23, 8, 1, 1)
ENCODE(24, 1, 0, 0)
READ(25, 4, 0, 1)
READ(26, 4, 1, 1)
ENCODE(27, 4, 0, 1)
ENCODE(28, 4, 1, 1)

int64_t gubid_lib_3_fn_29(int64_t byte, int64_t count, gubid_bytes *result) {
    if (byte < 0 || byte > 255 || count < 0 || (uint64_t)count > SIZE_MAX) return RANGE;
    unsigned char *data = allocate((size_t)count);
    if (!data) return ALLOCATION;
    memset(data, (int)byte, (size_t)count);
    result->data = data;
    result->length = (size_t)count;
    return 0;
}

static int64_t encode_varint(uint64_t number, gubid_bytes *result) {
    unsigned char encoded[10];
    size_t length = 0;
    do {
        unsigned char byte = (unsigned char)(number & 0x7f);
        number >>= 7;
        encoded[length++] = (unsigned char)(byte | (number ? 0x80 : 0));
    } while (number);
    unsigned char *data = allocate(length);
    if (!data) return ALLOCATION;
    memcpy(data, encoded, length);
    result->data = data;
    result->length = length;
    return 0;
}

static int64_t decode_varint(gubid_bytes input, int64_t offset, uint64_t *result,
                             int64_t *length) {
    if (!in_range(input, offset, 0)) return BOUNDS;
    uint64_t number = 0;
    size_t index = (size_t)offset;
    for (unsigned int i = 0; i < 10; i++) {
        if (index == input.length) return BOUNDS;
        unsigned char byte = input.data[index++];
        if (i == 9 && (byte & 0xfe)) return FORMAT;
        number |= (uint64_t)(byte & 0x7f) << (7 * i);
        if (!(byte & 0x80)) {
            if (i && byte == 0) return FORMAT;
            *result = number;
            *length = (int64_t)i + 1;
            return 0;
        }
    }
    return FORMAT;
}

int64_t gubid_lib_3_fn_30(int64_t value, gubid_bytes *result) {
    if (value < 0) return RANGE;
    return encode_varint((uint64_t)value, result);
}

int64_t gubid_lib_3_fn_31(gubid_bytes value, int64_t offset, int64_t *result) {
    uint64_t number;
    int64_t length;
    int64_t error = decode_varint(value, offset, &number, &length);
    if (error) return error;
    if (number > INT64_MAX) return RANGE;
    *result = (int64_t)number;
    return 0;
}

int64_t gubid_lib_3_fn_32(int64_t value, gubid_bytes *result) {
    uint64_t number = value < 0 ? ((uint64_t)(-(value + 1)) << 1) | 1
                                : (uint64_t)value << 1;
    return encode_varint(number, result);
}

int64_t gubid_lib_3_fn_33(gubid_bytes value, int64_t offset, int64_t *result) {
    uint64_t number;
    int64_t length;
    int64_t error = decode_varint(value, offset, &number, &length);
    if (error) return error;
    *result = (number & 1) ? -1 - (int64_t)(number >> 1) : (int64_t)(number >> 1);
    return 0;
}

int64_t gubid_lib_3_fn_34(gubid_bytes value, int64_t offset, int64_t *result) {
    uint64_t number;
    return decode_varint(value, offset, &number, result);
}
