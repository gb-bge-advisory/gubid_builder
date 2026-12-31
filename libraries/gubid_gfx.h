/*
 * The C layer of the GUBID graphics library (libraries/graphics.json): a thin
 * wrapper over SDL3 (zlib licence, https://libsdl.org), 3.4 or newer. It only
 * opens a window, reads input and draws; widgets are written in GUBID.
 *
 * Functions that return int return 0 on success. Colors are 0xRRGGBB. The
 * header has static state, so include it in one C file only.
 */
#ifndef GUBID_GFX_H
#define GUBID_GFX_H

#include <SDL3/SDL.h>
#include <stdint.h>
#include <string.h>

#if !SDL_VERSION_ATLEAST(3, 4, 0)
#error "The graphics library needs SDL 3.4 or newer"
#endif

enum {
    GFX_NONE, GFX_CLOSE, GFX_KEY_DOWN, GFX_KEY_UP, GFX_TEXT, GFX_MOUSE_MOVE,
    GFX_MOUSE_DOWN, GFX_MOUSE_UP, GFX_WHEEL, GFX_RESIZE
};

typedef struct gubid_window {
    SDL_Window *window;
    SDL_Renderer *renderer;
    int64_t x, y, button;
    char key[64];
} gubid_window;

typedef struct gubid_image {
    SDL_Texture *texture;
    int width, height, window_number;
} gubid_image;

/* One window per program for now, so that every event belongs to it. */
static gubid_window gfx_window;
static int gfx_open_count;
static int gfx_window_number;

static inline gubid_window *gfx_open(const char *title, int64_t width, int64_t height) {
    if (gfx_open_count || width < 1 || width > 16384 || height < 1 || height > 16384) return NULL;
    if (!SDL_Init(SDL_INIT_VIDEO)) return NULL;
    memset(&gfx_window, 0, sizeof(gfx_window));
    if (!SDL_CreateWindowAndRenderer(title, (int)width, (int)height, SDL_WINDOW_RESIZABLE,
                                     &gfx_window.window, &gfx_window.renderer)) {
        SDL_Quit();
        return NULL;
    }
    SDL_SetRenderVSync(gfx_window.renderer, 1);
    SDL_StartTextInput(gfx_window.window);
    gfx_open_count = 1;
    gfx_window_number++;
    return &gfx_window;
}

static inline int gfx_close(gubid_window *w) {
    SDL_DestroyRenderer(w->renderer);
    SDL_DestroyWindow(w->window);
    SDL_Quit();
    gfx_open_count = 0;
    return 0;
}

static inline void gfx_copy_key(gubid_window *w, const char *text) {
    size_t length = strlen(text);
    if (length >= sizeof(w->key)) {
        length = sizeof(w->key) - 1;
        /* Do not cut a UTF-8 character. */
        while (length && ((unsigned char)text[length] & 0xC0) == 0x80) length--;
    }
    memcpy(w->key, text, length);
    w->key[length] = 0;
}

/* Fills the event fields and returns its kind, or GFX_NONE for events not reported. */
static inline int gfx_translate(gubid_window *w, const SDL_Event *event) {
    w->x = w->y = w->button = 0;
    w->key[0] = 0;
    switch (event->type) {
    case SDL_EVENT_QUIT:
    case SDL_EVENT_WINDOW_CLOSE_REQUESTED:
        return GFX_CLOSE;
    case SDL_EVENT_KEY_DOWN:
    case SDL_EVENT_KEY_UP:
        gfx_copy_key(w, SDL_GetKeyName(event->key.key));
        return event->type == SDL_EVENT_KEY_DOWN ? GFX_KEY_DOWN : GFX_KEY_UP;
    case SDL_EVENT_TEXT_INPUT:
        gfx_copy_key(w, event->text.text);
        return GFX_TEXT;
    case SDL_EVENT_MOUSE_MOTION:
        w->x = (int64_t)event->motion.x;
        w->y = (int64_t)event->motion.y;
        return GFX_MOUSE_MOVE;
    case SDL_EVENT_MOUSE_BUTTON_DOWN:
    case SDL_EVENT_MOUSE_BUTTON_UP:
        w->x = (int64_t)event->button.x;
        w->y = (int64_t)event->button.y;
        w->button = event->button.button;
        return event->type == SDL_EVENT_MOUSE_BUTTON_DOWN ? GFX_MOUSE_DOWN : GFX_MOUSE_UP;
    case SDL_EVENT_MOUSE_WHEEL:
        w->x = (int64_t)event->wheel.mouse_x;
        w->y = (int64_t)event->wheel.mouse_y;
        w->button = event->wheel.integer_y;
        return w->button ? GFX_WHEEL : GFX_NONE;
    case SDL_EVENT_WINDOW_RESIZED:
        w->x = event->window.data1;
        w->y = event->window.data2;
        return GFX_RESIZE;
    default:
        return GFX_NONE;
    }
}

/* Waits up to timeout milliseconds (-1: no limit, 0: only what is queued). */
static inline int64_t gfx_next_event(gubid_window *w, int64_t timeout) {
    Uint64 start = SDL_GetTicks();
    for (;;) {
        SDL_Event event;
        Sint32 left = -1;
        if (timeout >= 0) {
            Uint64 spent = SDL_GetTicks() - start;
            Uint64 limit = timeout > INT32_MAX ? INT32_MAX : (Uint64)timeout;
            left = spent >= limit ? 0 : (Sint32)(limit - spent);
        }
        if (!SDL_WaitEventTimeout(&event, left)) {
            if (left < 0) return GFX_CLOSE; /* Waiting failed; do not loop forever. */
            w->x = w->y = w->button = 0;
            w->key[0] = 0;
            return GFX_NONE;
        }
        int kind = gfx_translate(w, &event);
        if (kind != GFX_NONE) return kind;
    }
}

static inline int64_t gfx_event_x(gubid_window *w) { return w->x; }
static inline int64_t gfx_event_y(gubid_window *w) { return w->y; }
static inline int64_t gfx_event_button(gubid_window *w) { return w->button; }
static inline const char *gfx_event_key(gubid_window *w) { return w->key; }

/* Queues an event, as if the user had made it: for tests and automation. */
static inline int gfx_post_event(gubid_window *w, int64_t kind, int64_t x, int64_t y,
                                 int64_t button, const char *key) {
    static char text[8][64];
    static int next;
    SDL_Event event;
    SDL_WindowID id = SDL_GetWindowID(w->window);
    memset(&event, 0, sizeof(event));
    switch (kind) {
    case GFX_CLOSE:
        event.type = SDL_EVENT_WINDOW_CLOSE_REQUESTED;
        event.window.windowID = id;
        break;
    case GFX_KEY_DOWN:
    case GFX_KEY_UP:
        event.type = kind == GFX_KEY_DOWN ? SDL_EVENT_KEY_DOWN : SDL_EVENT_KEY_UP;
        event.key.windowID = id;
        event.key.down = kind == GFX_KEY_DOWN;
        event.key.key = SDL_GetKeyFromName(key);
        if (event.key.key == SDLK_UNKNOWN) return 1;
        break;
    case GFX_TEXT:
        if (strlen(key) >= sizeof(text[0])) return 1;
        event.type = SDL_EVENT_TEXT_INPUT;
        event.text.windowID = id;
        /* SDL keeps the pointer until the event is read. */
        event.text.text = strcpy(text[next++ % 8], key);
        break;
    case GFX_MOUSE_MOVE:
        event.type = SDL_EVENT_MOUSE_MOTION;
        event.motion.windowID = id;
        event.motion.x = (float)x;
        event.motion.y = (float)y;
        break;
    case GFX_MOUSE_DOWN:
    case GFX_MOUSE_UP:
        if (button < 1 || button > 255) return 1;
        event.type = kind == GFX_MOUSE_DOWN ? SDL_EVENT_MOUSE_BUTTON_DOWN : SDL_EVENT_MOUSE_BUTTON_UP;
        event.button.windowID = id;
        event.button.down = kind == GFX_MOUSE_DOWN;
        event.button.button = (Uint8)button;
        event.button.x = (float)x;
        event.button.y = (float)y;
        break;
    case GFX_WHEEL:
        event.type = SDL_EVENT_MOUSE_WHEEL;
        event.wheel.windowID = id;
        event.wheel.mouse_x = (float)x;
        event.wheel.mouse_y = (float)y;
        event.wheel.y = (float)button;
        event.wheel.integer_y = (Sint32)button;
        break;
    case GFX_RESIZE:
        event.type = SDL_EVENT_WINDOW_RESIZED;
        event.window.windowID = id;
        event.window.data1 = (Sint32)x;
        event.window.data2 = (Sint32)y;
        break;
    default:
        return 1;
    }
    return SDL_PushEvent(&event) ? 0 : 1;
}

static inline int gfx_color(gubid_window *w, int64_t color) {
    return SDL_SetRenderDrawColor(w->renderer, (Uint8)(color >> 16), (Uint8)(color >> 8),
                                  (Uint8)color, 255) ? 0 : 1;
}

static inline SDL_FRect gfx_rect(int64_t x, int64_t y, int64_t width, int64_t height) {
    SDL_FRect rect = {(float)x, (float)y, width > 0 ? (float)width : 0, height > 0 ? (float)height : 0};
    return rect;
}

static inline int gfx_clear(gubid_window *w, int64_t color) {
    return gfx_color(w, color) || !SDL_RenderClear(w->renderer);
}

static inline int gfx_fill_rect(gubid_window *w, int64_t x, int64_t y, int64_t width,
                                int64_t height, int64_t color) {
    SDL_FRect rect = gfx_rect(x, y, width, height);
    if (rect.w == 0 || rect.h == 0) return 0;
    return gfx_color(w, color) || !SDL_RenderFillRect(w->renderer, &rect);
}

static inline int gfx_draw_rect(gubid_window *w, int64_t x, int64_t y, int64_t width,
                                int64_t height, int64_t color) {
    SDL_FRect rect = gfx_rect(x, y, width, height);
    if (rect.w == 0 || rect.h == 0) return 0;
    return gfx_color(w, color) || !SDL_RenderRect(w->renderer, &rect);
}

static inline int gfx_line(gubid_window *w, int64_t x1, int64_t y1, int64_t x2, int64_t y2,
                           int64_t color) {
    return gfx_color(w, color) ||
           !SDL_RenderLine(w->renderer, (float)x1, (float)y1, (float)x2, (float)y2);
}

static inline int gfx_fill_circle(gubid_window *w, int64_t x, int64_t y, int64_t radius,
                                  int64_t color) {
    if (radius < 0 || radius > 16384) return radius < 0 ? 0 : 1;
    if (gfx_color(w, color)) return 1;
    /* One row at a time; the half width only shrinks away from the center. */
    int64_t half = radius;
    for (int64_t dy = 0; dy <= radius; dy++) {
        while (half * half + dy * dy > radius * radius + radius) half--;
        SDL_FRect row = gfx_rect(x - half, y - dy, 2 * half + 1, 1);
        if (!SDL_RenderFillRect(w->renderer, &row)) return 1;
        row.y = (float)(y + dy);
        if (dy && !SDL_RenderFillRect(w->renderer, &row)) return 1;
    }
    return 0;
}

/* SDL's built-in 8x8 font, magnified by a whole factor. */
static inline int gfx_text(gubid_window *w, int64_t x, int64_t y, const char *text,
                           int64_t color, int64_t scale) {
    if (scale < 1 || scale > 64 || gfx_color(w, color)) return 1;
    float factor = (float)scale;
    SDL_SetRenderScale(w->renderer, factor, factor);
    bool drawn = SDL_RenderDebugText(w->renderer, (float)x / factor, (float)y / factor, text);
    SDL_SetRenderScale(w->renderer, 1, 1);
    return !drawn;
}

static inline int gfx_present(gubid_window *w) { return !SDL_RenderPresent(w->renderer); }

static inline int64_t gfx_width(gubid_window *w) {
    int width = 0, height = 0;
    SDL_GetRenderOutputSize(w->renderer, &width, &height);
    return width;
}

static inline int64_t gfx_height(gubid_window *w) {
    int width = 0, height = 0;
    SDL_GetRenderOutputSize(w->renderer, &width, &height);
    return height;
}

/* The color drawn at a point since the last clear, before present; -1 outside. */
static inline int64_t gfx_pixel(gubid_window *w, int64_t x, int64_t y) {
    if (x < 0 || y < 0 || x >= gfx_width(w) || y >= gfx_height(w)) return -1;
    SDL_Rect area = {(int)x, (int)y, 1, 1};
    SDL_Surface *surface = SDL_RenderReadPixels(w->renderer, &area);
    if (!surface) return -1;
    Uint8 r, g, b, a;
    int64_t color = SDL_ReadSurfacePixel(surface, 0, 0, &r, &g, &b, &a)
                        ? (int64_t)r << 16 | (int64_t)g << 8 | b : -1;
    SDL_DestroySurface(surface);
    return color;
}

static inline int gfx_save_png(gubid_window *w, const char *path) {
    SDL_Surface *surface = SDL_RenderReadPixels(w->renderer, NULL);
    if (!surface) return 1;
    bool saved = SDL_SavePNG(surface, path);
    SDL_DestroySurface(surface);
    return !saved;
}

static inline gubid_image *gfx_load_png(gubid_window *w, const char *path) {
    SDL_Surface *surface = SDL_LoadPNG(path);
    if (!surface) return NULL;
    gubid_image *image = SDL_malloc(sizeof(*image));
    if (image) {
        image->width = surface->w;
        image->height = surface->h;
        image->window_number = gfx_window_number;
        image->texture = SDL_CreateTextureFromSurface(w->renderer, surface);
        if (!image->texture) {
            SDL_free(image);
            image = NULL;
        }
    }
    SDL_DestroySurface(surface);
    return image;
}

static inline int64_t gfx_image_width(gubid_image *image) { return image->width; }
static inline int64_t gfx_image_height(gubid_image *image) { return image->height; }

static inline int gfx_draw_image(gubid_window *w, gubid_image *image, int64_t x, int64_t y,
                                 int64_t width, int64_t height) {
    SDL_FRect rect = gfx_rect(x, y, width, height);
    if (image->window_number != gfx_window_number) return 1;
    if (rect.w == 0 || rect.h == 0) return 0;
    return !SDL_RenderTexture(w->renderer, image->texture, NULL, &rect);
}

/* Closing a window already destroyed the textures of its renderer. */
static inline int gfx_free_image(gubid_image *image) {
    if (gfx_open_count && image->window_number == gfx_window_number) SDL_DestroyTexture(image->texture);
    SDL_free(image);
    return 0;
}

static inline int64_t gfx_ticks(void) { return (int64_t)SDL_GetTicks(); }

#endif
