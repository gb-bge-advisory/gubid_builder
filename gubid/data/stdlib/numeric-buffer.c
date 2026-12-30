#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

enum { ALLOCATION = 13, BOUNDS = 16, RANGE = 18 };

typedef struct buffer {
    int64_t id;
    size_t length;
    int64_t *data;
    struct buffer *next;
} buffer;

/* Chained hash table giving constant-time lookup of never-reused ids. */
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
typedef struct {
    buffer **slots;
    size_t slot_count, buffer_count;
    int64_t next_id;
} thread_state;
static volatile LONG state_slot;
static thread_state *state_of_thread(void) {
    static const thread_state initial = {NULL, 0, 0, 1};
    return (thread_state *)gubid_thread_block(&state_slot, sizeof initial, &initial);
}
#define slots (state_of_thread()->slots)
#define slot_count (state_of_thread()->slot_count)
#define buffer_count (state_of_thread()->buffer_count)
#define next_id (state_of_thread()->next_id)
#else
static GUBID_THREAD buffer **slots;
static GUBID_THREAD size_t slot_count;
static GUBID_THREAD size_t buffer_count;
static GUBID_THREAD int64_t next_id = 1;
#endif

static buffer **slot(int64_t id) {
    return &slots[(uint64_t)id & (slot_count - 1)];
}

/* Call before insertion. A failed growth only lengthens the chains. */
static int reserve(void) {
    if (buffer_count < slot_count) return 1;
    size_t size = slot_count ? slot_count * 2 : 64;
    buffer **grown = size <= SIZE_MAX / sizeof(*grown) ? calloc(size, sizeof(*grown)) : NULL;
    if (!grown) return slot_count != 0;
    for (size_t index = 0; index < slot_count; index++) {
        while (slots[index]) {
            buffer *item = slots[index];
            slots[index] = item->next;
            item->next = grown[(uint64_t)item->id & (size - 1)];
            grown[(uint64_t)item->id & (size - 1)] = item;
        }
    }
    free(slots);
    slots = grown;
    slot_count = size;
    return 1;
}

static buffer *find(int64_t id) {
    if (!slot_count) return NULL;
    buffer *item = *slot(id);
    while (item && item->id != id) item = item->next;
    return item;
}

static int valid_length(int64_t length) {
    return length >= 0 && (uint64_t)length <= SIZE_MAX / sizeof(int64_t);
}

static int valid_range(buffer *item, int64_t start, int64_t count) {
    return item && start >= 0 && count >= 0 && (uint64_t)start <= item->length &&
           (uint64_t)count <= item->length - (size_t)start;
}

void gubid_numeric_buffer_cleanup(void) {
    for (size_t index = 0; index < slot_count; index++) {
        while (slots[index]) {
            buffer *item = slots[index];
            slots[index] = item->next;
            free(item->data);
            free(item);
        }
    }
    free(slots);
    slots = NULL;
    slot_count = 0;
    buffer_count = 0;
}

int64_t gubid_lib_5_fn_1(int64_t length, int64_t *result) {
    if (!valid_length(length)) return RANGE;
    if (!next_id) return RANGE;
    if (!reserve()) return ALLOCATION;
    buffer *item = malloc(sizeof(*item));
    if (!item) return ALLOCATION;
    item->length = (size_t)length;
    item->data = calloc(item->length ? item->length : 1, sizeof(int64_t));
    if (!item->data) { free(item); return ALLOCATION; }
    item->id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    item->next = *slot(item->id);
    *slot(item->id) = item;
    buffer_count++;
    *result = item->id;
    return 0;
}

int64_t gubid_lib_5_fn_2(int64_t id, int64_t *result) {
    buffer *item = find(id);
    if (!item) return BOUNDS;
    *result = (int64_t)item->length;
    return 0;
}

int64_t gubid_lib_5_fn_3(int64_t id, int64_t index, int64_t *result) {
    buffer *item = find(id);
    if (!valid_range(item, index, 1)) return BOUNDS;
    *result = item->data[(size_t)index];
    return 0;
}

int64_t gubid_lib_5_fn_4(int64_t id, int64_t index, int64_t value, int64_t *result) {
    buffer *item = find(id);
    if (!valid_range(item, index, 1)) return BOUNDS;
    item->data[(size_t)index] = value;
    *result = 0;
    return 0;
}

int64_t gubid_lib_5_fn_5(int64_t id, int64_t start, int64_t count,
                         int64_t value, int64_t *result) {
    buffer *item = find(id);
    if (!valid_range(item, start, count)) return BOUNDS;
    for (size_t index = 0; index < (size_t)count; index++)
        item->data[(size_t)start + index] = value;
    *result = 0;
    return 0;
}

int64_t gubid_lib_5_fn_6(int64_t source, int64_t source_start, int64_t destination,
                         int64_t destination_start, int64_t count, int64_t *result) {
    buffer *src = find(source);
    buffer *dst = find(destination);
    if (!valid_range(src, source_start, count) || !valid_range(dst, destination_start, count))
        return BOUNDS;
    if (count)
        memmove(dst->data + (size_t)destination_start, src->data + (size_t)source_start,
                (size_t)count * sizeof(int64_t));
    *result = 0;
    return 0;
}

int64_t gubid_lib_5_fn_7(int64_t id, int64_t *result) {
    if (!slot_count) return BOUNDS;
    buffer **link = slot(id);
    while (*link && (*link)->id != id) link = &(*link)->next;
    if (!*link) return BOUNDS;
    buffer *item = *link;
    *link = item->next;
    buffer_count--;
    free(item->data);
    free(item);
    *result = 0;
    return 0;
}

int64_t gubid_lib_5_fn_8(int64_t id, int64_t length, int64_t *result) {
    buffer *item = find(id);
    if (!item) return BOUNDS;
    if (!valid_length(length)) return RANGE;
    size_t new_length = (size_t)length;
    int64_t *data = realloc(item->data, (new_length ? new_length : 1) * sizeof(int64_t));
    if (!data) return ALLOCATION;
    if (new_length > item->length)
        memset(data + item->length, 0, (new_length - item->length) * sizeof(int64_t));
    item->data = data;
    item->length = new_length;
    *result = 0;
    return 0;
}
