
#ifdef __clang__
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-function"
#endif
#include <stdlib.h>
#include <string.h>
#ifndef GUBID_THREAD
#ifdef _MSC_VER
#define GUBID_THREAD __declspec(thread)
#else
#define GUBID_THREAD __thread
#endif
#endif
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
static SRWLOCK gubid_task_mutex = SRWLOCK_INIT;
static CONDITION_VARIABLE gubid_task_changed = CONDITION_VARIABLE_INIT;
static inline void gubid_task_lock(void) { AcquireSRWLockExclusive(&gubid_task_mutex); }
static inline void gubid_task_unlock(void) { ReleaseSRWLockExclusive(&gubid_task_mutex); }
static inline void gubid_task_sleep(void) {
    SleepConditionVariableSRW(&gubid_task_changed, &gubid_task_mutex, INFINITE, 0);
}
static inline void gubid_task_wake(void) { WakeAllConditionVariable(&gubid_task_changed); }
#else
#include <pthread.h>
static pthread_mutex_t gubid_task_mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t gubid_task_changed = PTHREAD_COND_INITIALIZER;
static inline void gubid_task_lock(void) { pthread_mutex_lock(&gubid_task_mutex); }
static inline void gubid_task_unlock(void) { pthread_mutex_unlock(&gubid_task_mutex); }
static inline void gubid_task_sleep(void) { pthread_cond_wait(&gubid_task_changed, &gubid_task_mutex); }
static inline void gubid_task_wake(void) { pthread_cond_broadcast(&gubid_task_changed); }
#endif
typedef struct gubid_message {
    struct gubid_message *next;
    size_t length;
    unsigned char data[1];
} gubid_message;
typedef struct {
    gubid_message *first, *last;
    int64_t count;
    int closed;
} gubid_channel;
static gubid_channel **gubid_channels;
static size_t gubid_channel_count, gubid_channel_room;
static int gubid_tasks_ending;
/* Texts this thread was given; they stay valid like its other texts. */
#if defined(__MINGW32__) && !defined(__clang__)
/* MinGW GCC keeps __thread data through libwinpthread-1.dll, so Windows keeps it here. */
static DWORD gubid_received_slot;
static INIT_ONCE gubid_received_once = INIT_ONCE_STATIC_INIT;
static void WINAPI gubid_received_free(void *block) { free(block); }
static BOOL CALLBACK gubid_received_init(PINIT_ONCE once, PVOID unused, PVOID *context) {
    (void)once, (void)unused, (void)context;
    gubid_received_slot = FlsAlloc(gubid_received_free);
    return gubid_received_slot != FLS_OUT_OF_INDEXES;
}
static inline gubid_message **gubid_received_of_thread(void) {
    if (!InitOnceExecuteOnce(&gubid_received_once, gubid_received_init, NULL, NULL)) abort();
    gubid_message **block = (gubid_message **)FlsGetValue(gubid_received_slot);
    if (!block) {
        block = (gubid_message **)calloc(1, sizeof *block);
        if (!block || !FlsSetValue(gubid_received_slot, block)) abort();
    }
    return block;
}
#define gubid_received (*gubid_received_of_thread())
#else
static GUBID_THREAD gubid_message *gubid_received;
#endif

static inline gubid_message *gubid_message_copy(gubid_text text) {
    gubid_message *message = (gubid_message *)malloc(sizeof *message + text.length);
    if (!message) return NULL;
    message->next = NULL;
    message->length = text.length;
    if (text.length) memcpy(message->data, text.data, text.length);
    return message;
}
static inline gubid_text gubid_message_keep(gubid_message *message) {
    gubid_text text;
    message->next = gubid_received;
    gubid_received = message;
    text.data = message->data;
    text.length = message->length;
    return text;
}
/* Return the channel with a handle, or NULL. Call with the lock held. */
static inline gubid_channel *gubid_channel_of(int64_t handle) {
    return handle < 1 || (uint64_t)handle > gubid_channel_count ? NULL : gubid_channels[handle - 1];
}
static inline int64_t gubid_channel_new(int64_t *result) {
    gubid_channel *channel = (gubid_channel *)calloc(1, sizeof *channel);
    if (!channel) return 13;
    gubid_task_lock();
    if (gubid_channel_count == gubid_channel_room) {
        size_t room = gubid_channel_room ? gubid_channel_room * 2 : 8;
        gubid_channel **larger = (gubid_channel **)realloc(gubid_channels, room * sizeof *larger);
        if (!larger) {
            gubid_task_unlock();
            free(channel);
            return 13;
        }
        gubid_channels = larger;
        gubid_channel_room = room;
    }
    channel->closed = gubid_tasks_ending;
    gubid_channels[gubid_channel_count++] = channel;
    *result = (int64_t)gubid_channel_count;
    gubid_task_unlock();
    return 0;
}
static inline int64_t gubid_channel_send(int64_t handle, gubid_text text, int64_t *result) {
    gubid_message *message = gubid_message_copy(text);
    gubid_channel *channel;
    if (!message) return 13;
    gubid_task_lock();
    channel = gubid_channel_of(handle);
    if (!channel || channel->closed) {
        gubid_task_unlock();
        free(message);
        return 16;
    }
    if (channel->last) channel->last->next = message;
    else channel->first = message;
    channel->last = message;
    channel->count++;
    gubid_task_wake();
    gubid_task_unlock();
    *result = 0;
    return 0;
}
static inline int64_t gubid_channel_receive(int64_t handle, gubid_text *result) {
    gubid_channel *channel;
    gubid_message *message;
    gubid_task_lock();
    channel = gubid_channel_of(handle);
    while (channel && !channel->first && !channel->closed) gubid_task_sleep();
    if (!channel || !channel->first) {
        gubid_task_unlock();
        return 16;
    }
    message = channel->first;
    channel->first = message->next;
    if (!channel->first) channel->last = NULL;
    channel->count--;
    gubid_task_unlock();
    *result = gubid_message_keep(message);
    return 0;
}
static inline int64_t gubid_channel_close(int64_t handle, int64_t *result) {
    gubid_channel *channel;
    gubid_task_lock();
    channel = gubid_channel_of(handle);
    if (!channel) {
        gubid_task_unlock();
        return 16;
    }
    channel->closed = 1;
    gubid_task_wake();
    gubid_task_unlock();
    *result = 0;
    return 0;
}
static inline int64_t gubid_channel_pending(int64_t handle, int64_t *result) {
    gubid_channel *channel;
    gubid_task_lock();
    channel = gubid_channel_of(handle);
    if (channel) *result = channel->count;
    gubid_task_unlock();
    return channel ? 0 : 16;
}
#ifdef __clang__
#pragma clang diagnostic pop
#endif
