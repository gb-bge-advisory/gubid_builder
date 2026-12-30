
#ifdef __clang__
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-function"
#endif
#ifdef _WIN32
#include <process.h>
#endif
typedef int64_t (*gubid_task_code)(gubid_collection, gubid_text, gubid_text *);
typedef struct {
    gubid_task_code code;
    gubid_collection box; /* the task's own copy of the captured values */
    gubid_list_store store;
    gubid_text input, result;
    int64_t status;
#ifdef _WIN32
    HANDLE thread;
    unsigned id;
#else
    pthread_t thread;
#endif
} gubid_task;
static gubid_task **gubid_tasks;
static size_t gubid_task_count, gubid_task_room;

static inline void gubid_task_run(gubid_task *task) {
    task->status = task->code(task->box, task->input, &task->result);
    while (gubid_list_free) {
        gubid_list_store *next = gubid_list_free->next;
        free(gubid_list_free->data);
        free(gubid_list_free);
        gubid_list_free = next;
    }
}
#ifdef _WIN32
static unsigned __stdcall gubid_task_main(void *task) {
    gubid_task_run((gubid_task *)task);
    return 0;
}
static inline int gubid_task_create(gubid_task *task) {
    /* 0x00010000 reserves the stack size instead of committing it. */
    task->thread = (HANDLE)_beginthreadex(NULL, 8u << 20, gubid_task_main, task, 0x00010000, &task->id);
    return task->thread ? 0 : 12;
}
static inline int gubid_task_is_self(const gubid_task *task) { return task->id == GetCurrentThreadId(); }
static inline int gubid_task_join(gubid_task *task) {
    int failed = WaitForSingleObject(task->thread, INFINITE) != WAIT_OBJECT_0;
    CloseHandle(task->thread);
    return failed ? 12 : 0;
}
#else
static void *gubid_task_main(void *task) {
    gubid_task_run((gubid_task *)task);
    return NULL;
}
static inline int gubid_task_create(gubid_task *task) {
    pthread_attr_t attributes;
    int failed;
    if (pthread_attr_init(&attributes)) return 12;
    /* The default of some systems is too small for deep recursion. */
    pthread_attr_setstacksize(&attributes, (size_t)8 << 20);
    failed = pthread_create(&task->thread, &attributes, gubid_task_main, task);
    pthread_attr_destroy(&attributes);
    return failed ? 12 : 0;
}
static inline int gubid_task_is_self(const gubid_task *task) {
    return pthread_equal(task->thread, pthread_self());
}
static inline int gubid_task_join(gubid_task *task) { return pthread_join(task->thread, NULL) ? 12 : 0; }
#endif

/* Run `code` on a new thread; takes over the captured values in `box`. */
static inline int64_t gubid_task_start(gubid_task_code code, gubid_collection box, gubid_text input,
                                       int64_t *result) {
    gubid_task *task = (gubid_task *)calloc(1, sizeof *task);
    gubid_message *kept = gubid_message_copy(input);
    int64_t ignored;
    int error = 0;
    if (!task || !kept) {
        free(task);
        free(kept);
        return 13;
    }
    task->code = code;
    task->input = gubid_message_keep(kept);
    if (box.store) {
        size_t bytes = box.store->size * box.store->length;
        task->store.data = (unsigned char *)malloc(bytes ? bytes : 1);
        if (!task->store.data) {
            free(task);
            return 13;
        }
        memcpy(task->store.data, box.store->data, bytes);
        task->store.size = box.store->size;
        task->store.length = task->store.capacity = box.store->length;
        task->store.generation = box.generation;
        task->box.store = &task->store;
        task->box.generation = box.generation;
        gubid_list_release(box, &ignored);
    }
    gubid_task_lock();
    if (gubid_task_count == gubid_task_room) {
        size_t room = gubid_task_room ? gubid_task_room * 2 : 8;
        gubid_task **larger = (gubid_task **)realloc(gubid_tasks, room * sizeof *larger);
        if (larger) {
            gubid_tasks = larger;
            gubid_task_room = room;
        } else error = 13;
    }
    if (!error) error = gubid_task_create(task);
    if (!error) {
        gubid_tasks[gubid_task_count++] = task;
        *result = (int64_t)gubid_task_count;
    }
    gubid_task_unlock();
    if (error) {
        free(task->store.data);
        free(task);
    }
    return error;
}
/* Wait for a task, return what its function raised or its result, and forget it. */
static inline int64_t gubid_task_wait(int64_t handle, gubid_text *result) {
    gubid_task *task = NULL;
    int64_t status;
    gubid_task_lock();
    if (handle >= 1 && (uint64_t)handle <= gubid_task_count) task = gubid_tasks[handle - 1];
    if (task && gubid_task_is_self(task)) task = NULL;
    if (task) gubid_tasks[handle - 1] = NULL;
    gubid_task_unlock();
    if (!task) return 16;
    if (gubid_task_join(task)) return 12;
    status = task->status;
    if (!status) *result = task->result;
    free(task->store.data);
    free(task);
    return status;
}
/* At the end of the program: close every channel, then wait for the tasks not yet waited for. */
static inline void gubid_tasks_finish(void) {
    size_t index;
    gubid_task_lock();
    gubid_tasks_ending = 1;
    for (index = 0; index < gubid_channel_count; index++) gubid_channels[index]->closed = 1;
    gubid_task_wake();
    for (index = 0; index < gubid_task_count; index++) {
        gubid_task *task = gubid_tasks[index];
        if (!task || gubid_task_is_self(task)) continue;
        gubid_tasks[index] = NULL;
        gubid_task_unlock();
        if (!gubid_task_join(task)) {
            free(task->store.data);
            free(task);
        }
        gubid_task_lock();
    }
    gubid_task_unlock();
}
#ifdef __clang__
#pragma clang diagnostic pop
#endif
