/*
 * The C layer of the GUBID graphics library (libraries/graphics.gub): a thin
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

/* Text is drawn by stb_truetype (public domain), on SDL so that no math library is linked. */
#define STBTT_STATIC
#define STBTT_ifloor(x) ((int)SDL_floor(x))
#define STBTT_iceil(x) ((int)SDL_ceil(x))
#define STBTT_sqrt(x) SDL_sqrt(x)
#define STBTT_pow(x, y) SDL_pow(x, y)
#define STBTT_fmod(x, y) SDL_fmod(x, y)
#define STBTT_cos(x) SDL_cos(x)
#define STBTT_acos(x) SDL_acos(x)
#define STBTT_fabs(x) SDL_fabs(x)
#define STBTT_malloc(x, u) ((void)(u), SDL_malloc(x))
#define STBTT_free(x, u) ((void)(u), SDL_free(x))
#define STB_TRUETYPE_IMPLEMENTATION
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "stb_truetype.h"
#pragma GCC diagnostic pop
#include "gubid_font.h"

enum {
    GFX_NONE, GFX_CLOSE, GFX_KEY_DOWN, GFX_KEY_UP, GFX_TEXT, GFX_MOUSE_MOVE,
    GFX_MOUSE_DOWN, GFX_MOUSE_UP, GFX_WHEEL, GFX_RESIZE, GFX_DROP
};

typedef struct gubid_window {
    SDL_Window *window;
    SDL_Renderer *renderer;
    int64_t x, y, button;
    char key[4096]; /* Large enough for the path of a dropped file. */
    int limited;
    SDL_Rect bounds; /* Outer limit of every clip while limited. */
} gubid_window;

typedef struct gubid_image {
    SDL_Texture *texture;
    int width, height, window_number;
} gubid_image;

/* A rendered character of one size: white, colored when drawn. */
typedef struct gfx_glyph {
    Uint32 code;
    int size, x, y, width, height;
    SDL_Texture *texture;
} gfx_glyph;

/* One window per program for now, so that every event belongs to it. */
static gfx_glyph gfx_glyphs[1024];
static stbtt_fontinfo gfx_font;
static gubid_window gfx_window;
static int gfx_open_count;
static int gfx_window_number;

static inline gubid_window *gfx_open(const char *title, int64_t width, int64_t height) {
    if (gfx_open_count || width < 1 || width > 16384 || height < 1 || height > 16384) return NULL;
    if (!SDL_Init(SDL_INIT_VIDEO)) return NULL;
    memset(&gfx_window, 0, sizeof(gfx_window));
    memset(gfx_glyphs, 0, sizeof(gfx_glyphs)); /* The old textures went with their renderer. */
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
        /* Held modifiers: 1 Shift, 2 Ctrl or Command, 4 AltGr (Windows reports it with Ctrl). */
        if (event->key.mod & SDL_KMOD_SHIFT) w->button |= 1;
        if (event->key.mod & (SDL_KMOD_CTRL | SDL_KMOD_GUI)) w->button |= 2;
        if (event->key.mod & (SDL_KMOD_RALT | SDL_KMOD_MODE)) w->button |= 4;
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
    case SDL_EVENT_DROP_FILE:
        if (!event->drop.data || strlen(event->drop.data) >= sizeof(w->key)) return GFX_NONE;
        w->x = (int64_t)event->drop.x;
        w->y = (int64_t)event->drop.y;
        gfx_copy_key(w, event->drop.data);
        return GFX_DROP;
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
    static char text[8][1024];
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
        if (button & 1) event.key.mod |= SDL_KMOD_LSHIFT;
        if (button & 2) event.key.mod |= SDL_KMOD_LCTRL;
        if (button & 4) event.key.mod |= SDL_KMOD_RALT;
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
    case GFX_DROP:
        if (strlen(key) >= sizeof(text[0])) return 1;
        event.type = SDL_EVENT_DROP_FILE;
        event.drop.windowID = id;
        event.drop.x = (float)x;
        event.drop.y = (float)y;
        event.drop.data = strcpy(text[next++ % 8], key);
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

static inline const stbtt_fontinfo *gfx_get_font(void) {
    if (!gfx_font.data) stbtt_InitFont(&gfx_font, gubid_font_data, 0);
    return &gfx_font;
}

/* The pixels of one em, limited to what can be drawn. */
static inline int gfx_size(int64_t size) { return size < 4 ? 4 : size > 256 ? 256 : (int)size; }

static inline float gfx_scale(int64_t size) {
    return stbtt_ScaleForMappingEmToPixels(gfx_get_font(), (float)gfx_size(size));
}

static inline int64_t gfx_line_height(int64_t size) {
    int ascent, descent, gap;
    stbtt_GetFontVMetrics(gfx_get_font(), &ascent, &descent, &gap);
    return (int64_t)SDL_ceilf((float)(ascent - descent + gap) * gfx_scale(size));
}

static inline gfx_glyph *gfx_load_glyph(gubid_window *w, Uint32 code, int size) {
    gfx_glyph *glyph = &gfx_glyphs[(code * 31u + (Uint32)size) % SDL_arraysize(gfx_glyphs)];
    if (glyph->size == size && glyph->code == code) return glyph;
    if (glyph->texture) SDL_DestroyTexture(glyph->texture);
    memset(glyph, 0, sizeof(*glyph));
    float scale = gfx_scale(size);
    int width = 0, height = 0, x = 0, y = 0;
    unsigned char *coverage =
        stbtt_GetCodepointBitmap(gfx_get_font(), 0, scale, (int)code, &width, &height, &x, &y);
    if (coverage && width > 0 && height > 0) {
        SDL_Surface *surface = SDL_CreateSurface(width, height, SDL_PIXELFORMAT_ARGB8888);
        if (surface) {
            for (int row = 0; row < height; row++) {
                Uint32 *pixels = (Uint32 *)((Uint8 *)surface->pixels + row * surface->pitch);
                for (int column = 0; column < width; column++)
                    pixels[column] = (Uint32)coverage[row * width + column] << 24 | 0xFFFFFF;
            }
            glyph->texture = SDL_CreateTextureFromSurface(w->renderer, surface);
            SDL_DestroySurface(surface);
        }
        if (!glyph->texture) {
            stbtt_FreeBitmap(coverage, NULL);
            return NULL;
        }
    }
    if (coverage) stbtt_FreeBitmap(coverage, NULL);
    glyph->code = code;
    glyph->size = size;
    glyph->x = x;
    glyph->y = y;
    glyph->width = width;
    glyph->height = height;
    return glyph;
}

/* The pen advance of a character, a tab being four spaces wide. */
static inline float gfx_advance(Uint32 code, Uint32 next, float scale) {
    const stbtt_fontinfo *font = gfx_get_font();
    int advance, bearing;
    stbtt_GetCodepointHMetrics(font, code == '\t' ? ' ' : (int)code, &advance, &bearing);
    float pen = (float)advance * (code == '\t' ? 4 : 1) * scale;
    if (next && code != '\t' && next != '\t')
        pen += (float)stbtt_GetCodepointKernAdvance(font, (int)code, (int)next) * scale;
    return pen;
}

/* The next character before `end` (NULL: the end of the text), or 0. */
static inline Uint32 gfx_step(const char **text, const char *end) {
    return end && *text >= end ? 0 : SDL_StepUTF8(text, NULL);
}

/* Walks one line of text up to `end`; draws it when `w` is not NULL. Returns its width. */
static inline int gfx_walk_text(gubid_window *w, int64_t x, int64_t y, const char *text,
                                const char *end, int64_t color, int64_t size, int64_t *width) {
    const stbtt_fontinfo *font = gfx_get_font();
    float scale = gfx_scale(size), pen = 0;
    int ascent, descent, gap;
    stbtt_GetFontVMetrics(font, &ascent, &descent, &gap);
    int baseline = (int)SDL_roundf((float)ascent * scale);
    Uint32 code = gfx_step(&text, end), next;
    for (; code; code = next) {
        next = gfx_step(&text, end);
        if (w && code != '\t' && code != '\n' && code != '\r') {
            gfx_glyph *glyph = gfx_load_glyph(w, code, gfx_size(size));
            if (!glyph) return 1;
            if (glyph->texture) {
                SDL_FRect target = {(float)(x + (int64_t)SDL_roundf(pen) + glyph->x),
                                    (float)(y + baseline + glyph->y),
                                    (float)glyph->width, (float)glyph->height};
                SDL_SetTextureColorMod(glyph->texture, (Uint8)(color >> 16), (Uint8)(color >> 8),
                                       (Uint8)color);
                if (!SDL_RenderTexture(w->renderer, glyph->texture, NULL, &target)) return 1;
            }
        }
        pen += gfx_advance(code, next, scale);
    }
    *width = (int64_t)SDL_ceilf(pen);
    return 0;
}

/* One line of text with its top left corner at (x, y); `size` is the pixels of one em. */
static inline int gfx_text(gubid_window *w, int64_t x, int64_t y, const char *text,
                           int64_t color, int64_t size) {
    int64_t width;
    return gfx_walk_text(w, x, y, text, NULL, color, size, &width);
}

static inline int64_t gfx_text_width(const char *text, int64_t size) {
    int64_t width = 0;
    gfx_walk_text(NULL, 0, 0, text, NULL, 0, size, &width);
    return width;
}

/* Keeps a byte position of a caller within the text. */
static inline const char *gfx_at(const char *text, int64_t position) {
    size_t length = strlen(text);
    return text + (position < 0 ? 0 : (uint64_t)position > length ? length : (size_t)position);
}

/* The functions below work on the bytes `from` to `to` of a text, without copying them. */
static inline int gfx_draw_span(gubid_window *w, int64_t x, int64_t y, const char *text,
                                int64_t from, int64_t to, int64_t color, int64_t size) {
    int64_t width;
    return gfx_walk_text(w, x, y, gfx_at(text, from), gfx_at(text, to), color, size, &width);
}

static inline int64_t gfx_span_width(const char *text, int64_t from, int64_t to, int64_t size) {
    int64_t width = 0;
    gfx_walk_text(NULL, 0, 0, gfx_at(text, from), gfx_at(text, to), 0, size, &width);
    return width;
}

/* The character boundary nearest to `x` pixels after `from`; stops before a line break. */
static inline int64_t gfx_span_index(const char *text, int64_t from, int64_t to, int64_t size,
                                     int64_t x) {
    const char *at = gfx_at(text, from), *end = gfx_at(text, to), *here = at;
    float scale = gfx_scale(size), pen = 0;
    Uint32 code = gfx_step(&at, end), next;
    for (; code && code != '\n'; code = next) {
        const char *after = at;
        next = gfx_step(&at, end);
        float advance = gfx_advance(code, next, scale);
        if ((float)x < pen + advance / 2) break;
        pen += advance;
        here = after;
    }
    return here - text;
}

/*
 * Where the line after the one starting at `from` starts when text wraps at `width`
 * pixels: after a line break, else after the last space that fits, else inside the
 * word. Spaces may hang past the edge. The length of the text when the rest fits.
 */
static inline int64_t gfx_wrap_line(const char *text, int64_t from, int64_t width, int64_t size) {
    const char *at = gfx_at(text, from), *start = at, *word = at;
    float scale = gfx_scale(size), pen = 0;
    Uint32 code = gfx_step(&at, NULL), next;
    const char *here = start;
    for (; code; code = next) {
        const char *after = at;
        next = gfx_step(&at, NULL);
        if (code == '\n') return after - text;
        pen += gfx_advance(code, next, scale);
        if (code == ' ' || code == '\t') {
            word = after;
        } else if (pen > (float)width && here > start) {
            return (word > start ? word : here) - text;
        }
        here = after;
    }
    return here - text;
}

/* Only draws inside the rectangle until the next call; a negative width removes the limit. */
static inline int gfx_clip(gubid_window *w, int64_t x, int64_t y, int64_t width, int64_t height) {
    SDL_Rect area = {(int)x, (int)y, (int)width, height > 0 ? (int)height : 0};
    if (w->limited) {
        if (width < 0) area = w->bounds;
        else if (!SDL_GetRectIntersection(&area, &w->bounds, &area)) area.w = area.h = 0;
    }
    return !SDL_SetRenderClipRect(w->renderer, width < 0 && !w->limited ? NULL : &area);
}

static inline int gfx_limit(gubid_window *w, int64_t x, int64_t y, int64_t width, int64_t height) {
    w->limited = width >= 0;
    w->bounds = (SDL_Rect){(int)x, (int)y, (int)width, height > 0 ? (int)height : 0};
    return gfx_clip(w, 0, 0, -1, 0);
}

/* A filled rectangle with round, smooth corners. */
static inline int gfx_fill_round_rect(gubid_window *w, int64_t x, int64_t y, int64_t width,
                                      int64_t height, int64_t radius, int64_t color) {
    if (width <= 0 || height <= 0) return 0;
    if (radius > width / 2) radius = width / 2;
    if (radius > height / 2) radius = height / 2;
    if (radius < 0) radius = 0;
    if (gfx_fill_rect(w, x + radius, y, width - 2 * radius, height, color) ||
        gfx_fill_rect(w, x, y + radius, radius, height - 2 * radius, color) ||
        gfx_fill_rect(w, x + width - radius, y + radius, radius, height - 2 * radius, color))
        return 1;
    SDL_SetRenderDrawBlendMode(w->renderer, SDL_BLENDMODE_BLEND);
    int failed = 0;
    for (int64_t row = 0; row < radius && !failed; row++) {
        for (int64_t column = 0; column < radius; column++) {
            float dx = (float)(radius - column) - 0.5f, dy = (float)(radius - row) - 0.5f;
            float inside = (float)radius - SDL_sqrtf(dx * dx + dy * dy) + 0.5f;
            if (inside <= 0) continue;
            Uint8 alpha = inside >= 1 ? 255 : (Uint8)(inside * 255);
            float left = (float)(x + column), right = (float)(x + width - 1 - column);
            float top = (float)(y + row), bottom = (float)(y + height - 1 - row);
            failed = !SDL_SetRenderDrawColor(w->renderer, (Uint8)(color >> 16), (Uint8)(color >> 8),
                                             (Uint8)color, alpha) ||
                     !SDL_RenderPoint(w->renderer, left, top) || !SDL_RenderPoint(w->renderer, right, top) ||
                     !SDL_RenderPoint(w->renderer, left, bottom) ||
                     !SDL_RenderPoint(w->renderer, right, bottom);
            if (failed) break;
        }
    }
    SDL_SetRenderDrawBlendMode(w->renderer, SDL_BLENDMODE_NONE);
    return failed;
}

/* A see-through rectangle; alpha 0 changes nothing, 255 covers. */
static inline int gfx_shade(gubid_window *w, int64_t x, int64_t y, int64_t width, int64_t height,
                            int64_t color, int64_t alpha) {
    SDL_FRect rect = gfx_rect(x, y, width, height);
    if (rect.w == 0 || rect.h == 0) return 0;
    alpha = alpha < 0 ? 0 : alpha > 255 ? 255 : alpha;
    int failed = !SDL_SetRenderDrawBlendMode(w->renderer, SDL_BLENDMODE_BLEND) ||
                 !SDL_SetRenderDrawColor(w->renderer, (Uint8)(color >> 16), (Uint8)(color >> 8),
                                         (Uint8)color, (Uint8)alpha) ||
                 !SDL_RenderFillRect(w->renderer, &rect);
    SDL_SetRenderDrawBlendMode(w->renderer, SDL_BLENDMODE_NONE);
    return failed;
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

/*
 * Paths: curves are turned into straight pieces when added; filling and stroking
 * are anti-aliased (nonzero winding, four scan lines per pixel line).
 */
enum { GFX_PATH_POINTS = 100000, GFX_SAMPLES = 4 };

typedef struct gfx_point {
    float x, y;
    int start; /* 1 begins a figure. */
} gfx_point;

typedef struct gubid_path {
    gfx_point *points;
    int count, room, open, failed;
} gubid_path;

static inline gubid_path *gfx_path(void) { return SDL_calloc(1, sizeof(gubid_path)); }

static inline int gfx_free_path(gubid_path *p) {
    SDL_free(p->points);
    SDL_free(p);
    return 0;
}

static inline float gfx_coordinate(int64_t value) {
    return value < -1000000 ? -1000000.0f : value > 1000000 ? 1000000.0f : (float)value;
}

static inline int gfx_add_point(gubid_path *p, float x, float y, int start) {
    if (p->count == p->room) {
        int room = p->room ? p->room * 2 : 64;
        gfx_point *grown = p->count < GFX_PATH_POINTS
                               ? SDL_realloc(p->points, (size_t)room * sizeof(*grown)) : NULL;
        if (!grown) return p->failed = 1;
        p->points = grown;
        p->room = room;
    }
    gfx_point point = {x, y, start};
    p->points[p->count++] = point;
    p->open = 1;
    return 0;
}

static inline int gfx_move_to(gubid_path *p, int64_t x, int64_t y) {
    return gfx_add_point(p, gfx_coordinate(x), gfx_coordinate(y), 1);
}

static inline int gfx_extend(gubid_path *p, float x, float y) {
    return gfx_add_point(p, x, y, !p->open);
}

static inline int gfx_line_to(gubid_path *p, int64_t x, int64_t y) {
    return gfx_extend(p, gfx_coordinate(x), gfx_coordinate(y));
}

/* A cubic curve from the last point; without one it starts at the first control point. */
static inline int gfx_curve(gubid_path *p, float x1, float y1, float x2, float y2, float x3,
                            float y3) {
    if (!p->open && gfx_add_point(p, x1, y1, 1)) return 1;
    float x0 = p->points[p->count - 1].x, y0 = p->points[p->count - 1].y;
    float length = SDL_fabsf(x1 - x0) + SDL_fabsf(y1 - y0) + SDL_fabsf(x2 - x1) +
                   SDL_fabsf(y2 - y1) + SDL_fabsf(x3 - x2) + SDL_fabsf(y3 - y2);
    int steps = length > 1024 ? 128 : (int)(length / 8) + 4;
    for (int i = 1; i <= steps; i++) {
        float t = (float)i / (float)steps, s = 1 - t;
        float a = s * s * s, b = 3 * s * s * t, c = 3 * s * t * t, d = t * t * t;
        if (gfx_extend(p, a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
            return 1;
    }
    return 0;
}

static inline int gfx_cubic_to(gubid_path *p, int64_t x1, int64_t y1, int64_t x2, int64_t y2,
                               int64_t x, int64_t y) {
    return gfx_curve(p, gfx_coordinate(x1), gfx_coordinate(y1), gfx_coordinate(x2),
                     gfx_coordinate(y2), gfx_coordinate(x), gfx_coordinate(y));
}

static inline int gfx_quad_to(gubid_path *p, int64_t cx, int64_t cy, int64_t x, int64_t y) {
    float qx = gfx_coordinate(cx), qy = gfx_coordinate(cy);
    float ex = gfx_coordinate(x), ey = gfx_coordinate(y);
    float sx = p->open ? p->points[p->count - 1].x : qx;
    float sy = p->open ? p->points[p->count - 1].y : qy;
    return gfx_curve(p, sx + (qx - sx) * 2 / 3, sy + (qy - sy) * 2 / 3,
                     ex + (qx - ex) * 2 / 3, ey + (qy - ey) * 2 / 3, ex, ey);
}

/* Ends the current figure with a line back to its start. */
static inline int gfx_close_path(gubid_path *p) {
    if (!p->open) return 0;
    int first = p->count - 1;
    while (first > 0 && !p->points[first].start) first--;
    int failed = gfx_add_point(p, p->points[first].x, p->points[first].y, 0);
    p->open = 0;
    return failed;
}

/* Part of an ellipse; angles in radians, clockwise from three o'clock. */
static inline int gfx_sweep(gubid_path *p, float cx, float cy, float rx, float ry, float from,
                            float sweep) {
    float length = SDL_fabsf(sweep) * SDL_max(rx, ry);
    int steps = length > 1024 ? 256 : (int)(length / 4) + 4;
    for (int i = 0; i <= steps; i++) {
        float angle = from + sweep * (float)i / (float)steps;
        if (gfx_extend(p, cx + rx * SDL_cosf(angle), cy + ry * SDL_sinf(angle))) return 1;
    }
    return 0;
}

static inline int gfx_arc(gubid_path *p, int64_t x, int64_t y, int64_t radius, int64_t start,
                          int64_t sweep) {
    float r = gfx_coordinate(radius < 0 ? 0 : radius);
    sweep = sweep > 360 ? 360 : sweep < -360 ? -360 : sweep;
    return gfx_sweep(p, gfx_coordinate(x), gfx_coordinate(y), r, r,
                     (float)(start % 360) * SDL_PI_F / 180, (float)sweep * SDL_PI_F / 180);
}

static inline int gfx_ellipse(gubid_path *p, int64_t x, int64_t y, int64_t rx, int64_t ry) {
    p->open = 0;
    int failed = gfx_sweep(p, gfx_coordinate(x), gfx_coordinate(y),
                           gfx_coordinate(rx < 0 ? 0 : rx), gfx_coordinate(ry < 0 ? 0 : ry), 0,
                           2 * SDL_PI_F);
    p->open = 0;
    return failed;
}

static inline int gfx_add_round_rect(gubid_path *p, int64_t x, int64_t y, int64_t width,
                                     int64_t height, int64_t radius) {
    if (width <= 0 || height <= 0) return 0;
    float left = gfx_coordinate(x), top = gfx_coordinate(y);
    float right = left + gfx_coordinate(width), bottom = top + gfx_coordinate(height);
    float r = gfx_coordinate(radius < 0 ? 0 : radius);
    r = SDL_min(r, SDL_min(right - left, bottom - top) / 2);
    float quarter = SDL_PI_F / 2;
    p->open = 0;
    int failed = gfx_sweep(p, right - r, top + r, r, r, -quarter, quarter) ||
                 gfx_sweep(p, right - r, bottom - r, r, r, 0, quarter) ||
                 gfx_sweep(p, left + r, bottom - r, r, r, quarter, quarter) ||
                 gfx_sweep(p, left + r, top + r, r, r, 2 * quarter, quarter) ||
                 gfx_close_path(p);
    return failed;
}

typedef struct gfx_crossing {
    float x;
    int turn;
} gfx_crossing;

static inline int SDLCALL gfx_by_x(const void *a, const void *b) {
    float left = ((const gfx_crossing *)a)->x, right = ((const gfx_crossing *)b)->x;
    return (left > right) - (left < right);
}

/* Adds the coverage of one sample line between two columns. */
static inline void gfx_cover(float *line, int width, float from, float to) {
    from = SDL_max(from, 0);
    to = SDL_min(to, (float)width);
    for (int column = (int)from; column < width && (float)column < to; column++) {
        float part = SDL_min(to, (float)column + 1) - SDL_max(from, (float)column);
        line[column] += part / GFX_SAMPLES;
    }
}

/* Fills the figures of a path, each closed, with one color or a gradient along (dx, dy). */
static inline int gfx_paint(gubid_window *w, const gfx_point *points, int count, float x1,
                            float y1, float dx, float dy, int64_t color1, int64_t color2,
                            int64_t alpha) {
    if (count < 3) return 0;
    float low_x = points[0].x, high_x = low_x, low_y = points[0].y, high_y = low_y;
    for (int i = 1; i < count; i++) {
        low_x = SDL_min(low_x, points[i].x);
        high_x = SDL_max(high_x, points[i].x);
        low_y = SDL_min(low_y, points[i].y);
        high_y = SDL_max(high_y, points[i].y);
    }
    int left = (int)SDL_max(SDL_floorf(low_x), 0), top = (int)SDL_max(SDL_floorf(low_y), 0);
    int right = (int)SDL_min(SDL_ceilf(high_x), (float)gfx_width(w));
    int bottom = (int)SDL_min(SDL_ceilf(high_y), (float)gfx_height(w));
    int width = right - left, height = bottom - top;
    if (width <= 0 || height <= 0) return 0;
    alpha = alpha < 0 ? 0 : alpha > 255 ? 255 : alpha;
    SDL_Surface *surface = SDL_CreateSurface(width, height, SDL_PIXELFORMAT_ARGB8888);
    float *line = SDL_malloc((size_t)width * sizeof(*line));
    gfx_crossing *crossings = SDL_malloc((size_t)count * sizeof(*crossings));
    int failed = !surface || !line || !crossings;
    float span = dx * dx + dy * dy;
    for (int row = 0; row < height && !failed; row++) {
        memset(line, 0, (size_t)width * sizeof(*line));
        for (int sample = 0; sample < GFX_SAMPLES; sample++) {
            float at = (float)(top + row) + ((float)sample + 0.5f) / GFX_SAMPLES;
            int found = 0, first = 0;
            for (int i = 1; i <= count; i++) {
                int ends = i == count || points[i].start;
                gfx_point a = points[i - 1], b = points[ends ? first : i];
                if (ends) first = i;
                if ((a.y <= at) != (b.y <= at)) {
                    crossings[found].x = a.x + (at - a.y) * (b.x - a.x) / (b.y - a.y) - (float)left;
                    crossings[found++].turn = b.y > a.y ? 1 : -1;
                }
            }
            SDL_qsort(crossings, (size_t)found, sizeof(*crossings), gfx_by_x);
            int winding = 0;
            for (int i = 0; i + 1 < found; i++) {
                winding += crossings[i].turn;
                if (winding) gfx_cover(line, width, crossings[i].x, crossings[i + 1].x);
            }
        }
        Uint32 *pixels = (Uint32 *)((Uint8 *)surface->pixels + row * surface->pitch);
        for (int column = 0; column < width; column++) {
            float t = span > 0 ? (((float)(left + column) + 0.5f - x1) * dx +
                                  ((float)(top + row) + 0.5f - y1) * dy) / span : 0;
            t = t < 0 ? 0 : t > 1 ? 1 : t;
            Uint32 argb = (Uint32)(SDL_min(line[column], 1.0f) * (float)alpha + 0.5f) << 24;
            for (int shift = 0; shift <= 16; shift += 8) {
                float from = (float)((color1 >> shift) & 255), to = (float)((color2 >> shift) & 255);
                argb |= (Uint32)(from + (to - from) * t + 0.5f) << shift;
            }
            pixels[column] = argb;
        }
    }
    if (!failed) {
        SDL_Texture *texture = SDL_CreateTextureFromSurface(w->renderer, surface);
        SDL_FRect target = {(float)left, (float)top, (float)width, (float)height};
        failed = !texture || !SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND) ||
                 !SDL_RenderTexture(w->renderer, texture, NULL, &target);
        SDL_DestroyTexture(texture);
    }
    SDL_free(crossings);
    SDL_free(line);
    SDL_DestroySurface(surface);
    return failed;
}

static inline int gfx_fill_path(gubid_window *w, gubid_path *p, int64_t color, int64_t alpha) {
    return p->failed || gfx_paint(w, p->points, p->count, 0, 0, 0, 0, color, color, alpha);
}

/* Colors blend from `color1` at the first point to `color2` at the second. */
static inline int gfx_fill_gradient(gubid_window *w, gubid_path *p, int64_t x1, int64_t y1,
                                    int64_t color1, int64_t x2, int64_t y2, int64_t color2) {
    float left = gfx_coordinate(x1), top = gfx_coordinate(y1);
    return p->failed || gfx_paint(w, p->points, p->count, left, top, gfx_coordinate(x2) - left,
                                  gfx_coordinate(y2) - top, color1, color2, 255);
}

/* A line of some width along the path, with round joins and ends. */
static inline int gfx_stroke_path(gubid_window *w, gubid_path *p, int64_t width, int64_t color,
                                  int64_t alpha) {
    if (p->failed) return 1;
    if (width <= 0) return 0;
    float half = gfx_coordinate(width > 1024 ? 1024 : width) / 2;
    int sides = half > 16 ? 48 : (int)half * 2 + 8;
    gubid_path outline = {0};
    for (int i = 0; i < p->count && !outline.failed; i++) {
        gfx_point b = p->points[i];
        for (int side = 0; side < sides; side++) {
            /* Turning the same way as the segments, so that overlaps stay filled. */
            float angle = -2 * SDL_PI_F * (float)side / (float)sides;
            gfx_add_point(&outline, b.x + half * SDL_cosf(angle), b.y + half * SDL_sinf(angle),
                          side == 0);
        }
        if (b.start) continue;
        gfx_point a = p->points[i - 1];
        float dx = b.x - a.x, dy = b.y - a.y, length = SDL_sqrtf(dx * dx + dy * dy);
        if (length <= 0) continue;
        float nx = -dy * half / length, ny = dx * half / length;
        gfx_add_point(&outline, a.x + nx, a.y + ny, 1);
        gfx_add_point(&outline, b.x + nx, b.y + ny, 0);
        gfx_add_point(&outline, b.x - nx, b.y - ny, 0);
        gfx_add_point(&outline, a.x - nx, a.y - ny, 0);
    }
    int failed = outline.failed ||
                 gfx_paint(w, outline.points, outline.count, 0, 0, 0, 0, color, color, alpha);
    SDL_free(outline.points);
    return failed;
}

/* Shifts every point of the path. */
static inline int gfx_move_path(gubid_path *p, int64_t dx, int64_t dy) {
    float x = gfx_coordinate(dx), y = gfx_coordinate(dy);
    for (int i = 0; i < p->count; i++) {
        p->points[i].x += x;
        p->points[i].y += y;
    }
    return p->failed;
}

/* Scales around (cx, cy), in percent per axis; negative percents mirror. */
static inline int gfx_scale_path(gubid_path *p, int64_t percent_x, int64_t percent_y, int64_t cx,
                                 int64_t cy) {
    float sx = gfx_coordinate(percent_x) / 100, sy = gfx_coordinate(percent_y) / 100;
    float x = gfx_coordinate(cx), y = gfx_coordinate(cy);
    for (int i = 0; i < p->count; i++) {
        p->points[i].x = x + (p->points[i].x - x) * sx;
        p->points[i].y = y + (p->points[i].y - y) * sy;
    }
    return p->failed;
}

/* Turns clockwise around (cx, cy). */
static inline int gfx_rotate_path(gubid_path *p, int64_t degrees, int64_t cx, int64_t cy) {
    float angle = (float)(degrees % 360) * SDL_PI_F / 180;
    float c = SDL_cosf(angle), s = SDL_sinf(angle);
    float x = gfx_coordinate(cx), y = gfx_coordinate(cy);
    for (int i = 0; i < p->count; i++) {
        float dx = p->points[i].x - x, dy = p->points[i].y - y;
        p->points[i].x = x + dx * c - dy * s;
        p->points[i].y = y + dx * s + dy * c;
    }
    return p->failed;
}

/* Adds the outlines of one line of text, its top left corner at (x, y), as figures of the path. */
static inline int gfx_text_path(gubid_path *p, int64_t x, int64_t y, const char *text,
                                int64_t size) {
    const stbtt_fontinfo *font = gfx_get_font();
    if (!font) return 1;
    float scale = gfx_scale(size);
    int ascent, descent, gap;
    stbtt_GetFontVMetrics(font, &ascent, &descent, &gap);
    float pen = gfx_coordinate(x), base = gfx_coordinate(y) + (float)ascent * scale;
    const char *end = text + SDL_strlen(text);
    while (text < end && !p->failed) {
        Uint32 code = gfx_step(&text, end);
        const char *after = text;
        Uint32 next = after < end ? gfx_step(&after, end) : 0;
        stbtt_vertex *vertices = NULL;
        int count = stbtt_GetCodepointShape(font, (int)code, &vertices);
        p->open = 0;
        for (int i = 0; i < count; i++) {
            const stbtt_vertex *v = &vertices[i];
            float vx = pen + (float)v->x * scale, vy = base - (float)v->y * scale;
            float ax = pen + (float)v->cx * scale, ay = base - (float)v->cy * scale;
            if (v->type == STBTT_vmove) {
                gfx_add_point(p, vx, vy, 1);
            } else if (v->type == STBTT_vline) {
                gfx_extend(p, vx, vy);
            } else if (v->type == STBTT_vcurve) {
                float sx = p->open ? p->points[p->count - 1].x : ax;
                float sy = p->open ? p->points[p->count - 1].y : ay;
                gfx_curve(p, sx + (ax - sx) * 2 / 3, sy + (ay - sy) * 2 / 3,
                          vx + (ax - vx) * 2 / 3, vy + (ay - vy) * 2 / 3, vx, vy);
            } else {
                gfx_curve(p, ax, ay, pen + (float)v->cx1 * scale, base - (float)v->cy1 * scale, vx,
                          vy);
            }
        }
        stbtt_FreeShape(font, vertices);
        pen += gfx_advance(code, next, scale);
    }
    p->open = 0;
    return p->failed;
}

/* Draws an image turned clockwise around the middle of its rectangle. */
static inline int gfx_draw_image_rotated(gubid_window *w, gubid_image *image, int64_t x, int64_t y,
                                         int64_t width, int64_t height, int64_t degrees) {
    SDL_FRect rect = gfx_rect(x, y, width, height);
    if (image->window_number != gfx_window_number) return 1;
    if (rect.w == 0 || rect.h == 0) return 0;
    return !SDL_RenderTextureRotated(w->renderer, image->texture, NULL, &rect,
                                     (double)(degrees % 360), NULL, SDL_FLIP_NONE);
}

static inline int64_t gfx_ticks(void) { return (int64_t)SDL_GetTicks(); }

static inline int gfx_set_clipboard(const char *text) { return SDL_SetClipboardText(text) ? 0 : 1; }

/* The text stays valid until the next call. */
static inline const char *gfx_get_clipboard(void) {
    static char *held;
    SDL_free(held);
    held = SDL_GetClipboardText();
    return held ? held : "";
}

#include "gubid_gpu.h"

#endif
