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

static buffer *buffers;
static int64_t next_id = 1;

static buffer *find(int64_t id) {
    for (buffer *item = buffers; item; item = item->next)
        if (item->id == id) return item;
    return NULL;
}

static int valid_length(int64_t length) {
    return length >= 0 && (uint64_t)length <= SIZE_MAX / sizeof(int64_t);
}

static int valid_range(buffer *item, int64_t start, int64_t count) {
    return item && start >= 0 && count >= 0 && (uint64_t)start <= item->length &&
           (uint64_t)count <= item->length - (size_t)start;
}

void gubid_numeric_buffer_cleanup(void) {
    while (buffers) {
        buffer *item = buffers;
        buffers = item->next;
        free(item->data);
        free(item);
    }
}

int64_t gubid_lib_5_fn_1(int64_t length, int64_t *result) {
    if (!valid_length(length)) return RANGE;
    if (!next_id) return RANGE;
    buffer *item = malloc(sizeof(*item));
    if (!item) return ALLOCATION;
    item->length = (size_t)length;
    item->data = calloc(item->length ? item->length : 1, sizeof(int64_t));
    if (!item->data) { free(item); return ALLOCATION; }
    item->id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    item->next = buffers;
    buffers = item;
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
    buffer **link = &buffers;
    while (*link && (*link)->id != id) link = &(*link)->next;
    if (!*link) return BOUNDS;
    buffer *item = *link;
    *link = item->next;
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
