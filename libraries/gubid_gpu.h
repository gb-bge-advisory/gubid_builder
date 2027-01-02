/* 3D drawing for the graphics library (included by gubid_gfx.h), on SDL_GPU:
   Direct3D 12, Vulkan or Metal. A scene renders its meshes offscreen and then
   draws the picture into a window like an image, so 3D and 2D mix freely and
   no screen is needed for tests. */
#ifndef GUBID_GPU_H
#define GUBID_GPU_H

#include "gubid_gpu_shaders.h"

#define GFX3D_TEXTURES 64
#define GFX3D_VERTICES (4 * 1024 * 1024)
#define GFX3D_FLOATS 8 /* Position, normal, texture position. */

typedef struct gubid_mesh3d {
    float *data;
    int count, room, failed;
} gubid_mesh3d;

typedef struct gfx3d_draw {
    float mvp[16], model[16], color[4];
    int first, count, texture, lit;
} gfx3d_draw;

typedef struct gubid_scene3d {
    SDL_GPUDevice *device;
    SDL_GPUGraphicsPipeline *pipeline;
    SDL_GPUSampler *sampler;
    SDL_GPUTexture *color, *depth, *textures[GFX3D_TEXTURES]; /* textures[0] is white. */
    SDL_GPUTransferBuffer *download, *upload;
    SDL_GPUBuffer *vertices;
    SDL_Texture *picture;
    int width, height, window_number, texture_count;
    Uint32 vertex_room;
    gubid_mesh3d frame; /* The vertices of every draw of this frame. */
    gfx3d_draw *draws;
    int draw_count, draw_room;
    float eye[3], target[3], fov, light[4];
    SDL_FColor clear;
} gubid_scene3d;

static inline void gfx3d_release(gubid_scene3d *s) {
    SDL_GPUDevice *d = s->device;
    if (d) {
        SDL_WaitForGPUIdle(d);
        if (s->pipeline) SDL_ReleaseGPUGraphicsPipeline(d, s->pipeline);
        if (s->sampler) SDL_ReleaseGPUSampler(d, s->sampler);
        if (s->color) SDL_ReleaseGPUTexture(d, s->color);
        if (s->depth) SDL_ReleaseGPUTexture(d, s->depth);
        for (int i = 0; i < s->texture_count; i++) SDL_ReleaseGPUTexture(d, s->textures[i]);
        if (s->download) SDL_ReleaseGPUTransferBuffer(d, s->download);
        if (s->upload) SDL_ReleaseGPUTransferBuffer(d, s->upload);
        if (s->vertices) SDL_ReleaseGPUBuffer(d, s->vertices);
        SDL_DestroyGPUDevice(d);
    }
    /* Closing the window already destroyed its textures. */
    if (s->picture && gfx_open_count && s->window_number == gfx_window_number) SDL_DestroyTexture(s->picture);
    SDL_free(s->frame.data);
    SDL_free(s->draws);
    SDL_free(s);
}

static inline SDL_GPUShader *gfx3d_shader(SDL_GPUDevice *device, int fragment) {
    SDL_GPUShaderCreateInfo info;
    SDL_zero(info);
    SDL_GPUShaderFormat formats = SDL_GetGPUShaderFormats(device);
#define GFX3D_CODE(kind, format_, entry) do { \
        info.format = format_; info.entrypoint = entry; \
        info.code = fragment ? gpu_fragment_##kind : gpu_vertex_##kind; \
        info.code_size = fragment ? sizeof(gpu_fragment_##kind) : sizeof(gpu_vertex_##kind); } while (0)
    if (formats & SDL_GPU_SHADERFORMAT_SPIRV) GFX3D_CODE(spirv, SDL_GPU_SHADERFORMAT_SPIRV, "main");
    else if (formats & SDL_GPU_SHADERFORMAT_DXIL) GFX3D_CODE(dxil, SDL_GPU_SHADERFORMAT_DXIL, "main");
    else if (formats & SDL_GPU_SHADERFORMAT_MSL) GFX3D_CODE(msl, SDL_GPU_SHADERFORMAT_MSL, "main0");
    else return NULL;
#undef GFX3D_CODE
    info.stage = fragment ? SDL_GPU_SHADERSTAGE_FRAGMENT : SDL_GPU_SHADERSTAGE_VERTEX;
    info.num_samplers = fragment ? 1 : 0;
    info.num_uniform_buffers = 1;
    return SDL_CreateGPUShader(device, &info);
}

static inline SDL_GPUGraphicsPipeline *gfx3d_pipeline(SDL_GPUDevice *device) {
    SDL_GPUShader *vertex = gfx3d_shader(device, 0), *fragment = gfx3d_shader(device, 1);
    SDL_GPUGraphicsPipeline *pipeline = NULL;
    if (vertex && fragment) {
        SDL_GPUVertexBufferDescription buffer = {0, GFX3D_FLOATS * sizeof(float),
                                                 SDL_GPU_VERTEXINPUTRATE_VERTEX, 0};
        SDL_GPUVertexAttribute attributes[3] = {{0, 0, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3, 0},
                                                {1, 0, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT3, 12},
                                                {2, 0, SDL_GPU_VERTEXELEMENTFORMAT_FLOAT2, 24}};
        SDL_GPUColorTargetDescription target;
        SDL_zero(target);
        target.format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM;
        SDL_GPUGraphicsPipelineCreateInfo info;
        SDL_zero(info);
        info.vertex_shader = vertex;
        info.fragment_shader = fragment;
        info.vertex_input_state.vertex_buffer_descriptions = &buffer;
        info.vertex_input_state.num_vertex_buffers = 1;
        info.vertex_input_state.vertex_attributes = attributes;
        info.vertex_input_state.num_vertex_attributes = 3;
        info.primitive_type = SDL_GPU_PRIMITIVETYPE_TRIANGLELIST;
        info.rasterizer_state.cull_mode = SDL_GPU_CULLMODE_NONE;
        info.depth_stencil_state.compare_op = SDL_GPU_COMPAREOP_LESS;
        info.depth_stencil_state.enable_depth_test = true;
        info.depth_stencil_state.enable_depth_write = true;
        info.target_info.color_target_descriptions = &target;
        info.target_info.num_color_targets = 1;
        info.target_info.depth_stencil_format = SDL_GPU_TEXTUREFORMAT_D16_UNORM;
        info.target_info.has_depth_stencil_target = true;
        pipeline = SDL_CreateGPUGraphicsPipeline(device, &info);
    }
    if (vertex) SDL_ReleaseGPUShader(device, vertex);
    if (fragment) SDL_ReleaseGPUShader(device, fragment);
    return pipeline;
}

static inline SDL_GPUTexture *gfx3d_target(SDL_GPUDevice *device, SDL_GPUTextureFormat format,
                                           SDL_GPUTextureUsageFlags usage, int width, int height) {
    SDL_GPUTextureCreateInfo info;
    SDL_zero(info);
    info.type = SDL_GPU_TEXTURETYPE_2D;
    info.format = format;
    info.usage = usage;
    info.width = (Uint32)width;
    info.height = (Uint32)height;
    info.layer_count_or_depth = 1;
    info.num_levels = 1;
    return SDL_CreateGPUTexture(device, &info);
}

/* Copies RGBA pixels into a new texture that a draw can sample. */
static inline SDL_GPUTexture *gfx3d_upload_picture(gubid_scene3d *s, const void *pixels, int width,
                                                   int height) {
    SDL_GPUTexture *texture = gfx3d_target(s->device, SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM,
                                           SDL_GPU_TEXTUREUSAGE_SAMPLER, width, height);
    SDL_GPUTransferBufferCreateInfo size = {SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD,
                                            (Uint32)width * (Uint32)height * 4, 0};
    SDL_GPUTransferBuffer *transfer = SDL_CreateGPUTransferBuffer(s->device, &size);
    void *into = transfer ? SDL_MapGPUTransferBuffer(s->device, transfer, false) : NULL;
    SDL_GPUCommandBuffer *commands = into ? SDL_AcquireGPUCommandBuffer(s->device) : NULL;
    if (texture && commands) {
        SDL_memcpy(into, pixels, size.size);
        SDL_UnmapGPUTransferBuffer(s->device, transfer);
        SDL_GPUCopyPass *pass = SDL_BeginGPUCopyPass(commands);
        SDL_GPUTextureTransferInfo from = {transfer, 0, (Uint32)width, (Uint32)height};
        SDL_GPUTextureRegion to = {texture, 0, 0, 0, 0, 0, (Uint32)width, (Uint32)height, 1};
        SDL_UploadToGPUTexture(pass, &from, &to, false);
        SDL_EndGPUCopyPass(pass);
    }
    int failed = !texture || !commands || !SDL_SubmitGPUCommandBuffer(commands);
    if (transfer) SDL_ReleaseGPUTransferBuffer(s->device, transfer);
    if (failed && texture) {
        SDL_ReleaseGPUTexture(s->device, texture);
        texture = NULL;
    }
    return texture;
}

static inline gubid_scene3d *gfx3d_open(gubid_window *w, int64_t width, int64_t height) {
    if (width < 1 || width > 8192 || height < 1 || height > 8192) return NULL;
    gubid_scene3d *s = SDL_calloc(1, sizeof(*s));
    if (!s) return NULL;
    s->width = (int)width;
    s->height = (int)height;
    s->window_number = gfx_window_number;
    s->eye[2] = 5;
    s->fov = 45;
    float light[4] = {-0.37f, -0.74f, -0.56f, 0.3f};
    SDL_memcpy(s->light, light, sizeof(light));
    s->device = SDL_CreateGPUDevice(
        SDL_GPU_SHADERFORMAT_SPIRV | SDL_GPU_SHADERFORMAT_DXIL | SDL_GPU_SHADERFORMAT_MSL, false, NULL);
    if (s->device) {
        SDL_GPUSamplerCreateInfo sampler;
        SDL_zero(sampler);
        sampler.min_filter = sampler.mag_filter = SDL_GPU_FILTER_LINEAR;
        s->sampler = SDL_CreateGPUSampler(s->device, &sampler);
        s->pipeline = gfx3d_pipeline(s->device);
        s->color = gfx3d_target(s->device, SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM,
                                SDL_GPU_TEXTUREUSAGE_COLOR_TARGET, s->width, s->height);
        s->depth = gfx3d_target(s->device, SDL_GPU_TEXTUREFORMAT_D16_UNORM,
                                SDL_GPU_TEXTUREUSAGE_DEPTH_STENCIL_TARGET, s->width, s->height);
        SDL_GPUTransferBufferCreateInfo size = {SDL_GPU_TRANSFERBUFFERUSAGE_DOWNLOAD,
                                                (Uint32)s->width * (Uint32)s->height * 4, 0};
        s->download = SDL_CreateGPUTransferBuffer(s->device, &size);
        Uint32 white = 0xFFFFFFFF;
        s->textures[0] = gfx3d_upload_picture(s, &white, 1, 1);
        s->texture_count = s->textures[0] ? 1 : 0;
        s->picture = SDL_CreateTexture(w->renderer, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING,
                                       s->width, s->height);
    }
    if (!s->sampler || !s->pipeline || !s->color || !s->depth || !s->download || !s->texture_count ||
        !s->picture) {
        gfx3d_release(s);
        return NULL;
    }
    SDL_SetTextureBlendMode(s->picture, SDL_BLENDMODE_BLEND);
    return s;
}

static inline int gfx3d_close(gubid_scene3d *s) {
    gfx3d_release(s);
    return 0;
}

static inline gubid_mesh3d *gfx3d_mesh(void) { return SDL_calloc(1, sizeof(gubid_mesh3d)); }

static inline int gfx3d_free_mesh(gubid_mesh3d *mesh) {
    SDL_free(mesh->data);
    SDL_free(mesh);
    return 0;
}

static inline int gfx3d_append(gubid_mesh3d *mesh, const float *data, int count) {
    if (mesh->count + count > mesh->room) {
        int room = mesh->room ? mesh->room : 96;
        while (room < mesh->count + count && room < GFX3D_VERTICES) room *= 2;
        float *grown = room >= mesh->count + count
                           ? SDL_realloc(mesh->data, (size_t)room * GFX3D_FLOATS * sizeof(float)) : NULL;
        if (!grown) return mesh->failed = 1;
        mesh->data = grown;
        mesh->room = room;
    }
    SDL_memcpy(mesh->data + (size_t)mesh->count * GFX3D_FLOATS, data,
               (size_t)count * GFX3D_FLOATS * sizeof(float));
    mesh->count += count;
    return 0;
}

/* Every three vertices make a triangle. */
static inline int gfx3d_vertex(gubid_mesh3d *mesh, double x, double y, double z, double nx, double ny,
                               double nz, double u, double v) {
    float data[GFX3D_FLOATS] = {(float)x, (float)y, (float)z, (float)nx,
                                (float)ny, (float)nz, (float)u,  (float)v};
    return gfx3d_append(mesh, data, 1);
}

static inline SDL_FColor gfx3d_color(int64_t color) {
    SDL_FColor c = {(float)(color >> 16 & 255) / 255, (float)(color >> 8 & 255) / 255,
                    (float)(color & 255) / 255, 1};
    return c;
}

/* Starts a new picture with a background color, or transparent for -1. */
static inline int gfx3d_clear(gubid_scene3d *s, int64_t color) {
    s->clear = gfx3d_color(color < 0 ? 0 : color);
    s->clear.a = color < 0 ? 0 : 1;
    s->draw_count = 0;
    s->frame.count = 0;
    s->frame.failed = 0;
    return 0;
}

static inline int gfx3d_camera(gubid_scene3d *s, double x, double y, double z, double tx, double ty,
                               double tz, double fov) {
    s->eye[0] = (float)x;
    s->eye[1] = (float)y;
    s->eye[2] = (float)z;
    s->target[0] = (float)tx;
    s->target[1] = (float)ty;
    s->target[2] = (float)tz;
    s->fov = (float)(fov < 1 ? 1 : fov > 170 ? 170 : fov);
    return 0;
}

static inline int gfx3d_light(gubid_scene3d *s, double x, double y, double z, double ambient) {
    float length = SDL_sqrtf((float)(x * x + y * y + z * z));
    if (length > 0) {
        s->light[0] = (float)x / length;
        s->light[1] = (float)y / length;
        s->light[2] = (float)z / length;
    }
    s->light[3] = (float)(ambient < 0 ? 0 : ambient > 1 ? 1 : ambient);
    return 0;
}

/* Loads a PNG as a texture of the scene; returns its number, or 0 when it cannot. */
static inline int64_t gfx3d_texture(gubid_scene3d *s, const char *path) {
    if (s->texture_count >= GFX3D_TEXTURES) return 0;
    SDL_Surface *loaded = SDL_LoadPNG(path);
    SDL_Surface *surface = loaded ? SDL_ConvertSurface(loaded, SDL_PIXELFORMAT_RGBA32) : NULL;
    SDL_DestroySurface(loaded);
    if (!surface || surface->w > 8192 || surface->h > 8192) {
        SDL_DestroySurface(surface);
        return 0;
    }
    size_t row = (size_t)surface->w * 4;
    unsigned char *pixels = SDL_malloc(row * (size_t)surface->h);
    SDL_GPUTexture *texture = NULL;
    if (pixels) {
        for (int y = 0; y < surface->h; y++)
            SDL_memcpy(pixels + (size_t)y * row, (unsigned char *)surface->pixels + (size_t)y * surface->pitch, row);
        texture = gfx3d_upload_picture(s, pixels, surface->w, surface->h);
    }
    SDL_free(pixels);
    SDL_DestroySurface(surface);
    if (!texture) return 0;
    s->textures[s->texture_count] = texture;
    return s->texture_count++;
}

/* Column-major matrices, as the shaders read them. */
static inline void gfx3d_multiply(float *out, const float *a, const float *b) {
    float result[16];
    for (int column = 0; column < 4; column++)
        for (int row = 0; row < 4; row++)
            result[column * 4 + row] = a[row] * b[column * 4] + a[4 + row] * b[column * 4 + 1] +
                                       a[8 + row] * b[column * 4 + 2] + a[12 + row] * b[column * 4 + 3];
    SDL_memcpy(out, result, sizeof(result));
}

static inline void gfx3d_normalize(float *v) {
    float length = SDL_sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
    if (length > 0) {
        v[0] /= length;
        v[1] /= length;
        v[2] /= length;
    }
}

static inline void gfx3d_cross(float *out, const float *a, const float *b) {
    out[0] = a[1] * b[2] - a[2] * b[1];
    out[1] = a[2] * b[0] - a[0] * b[2];
    out[2] = a[0] * b[1] - a[1] * b[0];
}

/* Projection times view, looking from eye to target with y up. */
static inline void gfx3d_view(const gubid_scene3d *s, float *out) {
    float forward[3], side[3], up[3] = {0, 1, 0}, top[3];
    for (int i = 0; i < 3; i++) forward[i] = s->target[i] - s->eye[i];
    gfx3d_normalize(forward);
    if (SDL_fabsf(forward[1]) > 0.999f) {
        up[1] = 0;
        up[2] = forward[1] > 0 ? 1.0f : -1.0f;
    }
    gfx3d_cross(side, forward, up);
    gfx3d_normalize(side);
    gfx3d_cross(top, side, forward);
    float view[16] = {side[0], top[0], -forward[0], 0, side[1], top[1], -forward[1], 0,
                      side[2], top[2], -forward[2], 0, 0,      0,      0,           1};
    for (int i = 0; i < 3; i++) {
        view[12] -= side[i] * s->eye[i];
        view[13] -= top[i] * s->eye[i];
        view[14] += forward[i] * s->eye[i];
    }
    float f = 1 / SDL_tanf(s->fov * SDL_PI_F / 360), znear = 0.1f, zfar = 1000;
    float projection[16] = {f * (float)s->height / (float)s->width, 0, 0, 0, 0, f, 0, 0,
                            0, 0, zfar / (znear - zfar), -1, 0, 0, znear * zfar / (znear - zfar), 0};
    gfx3d_multiply(out, projection, view);
}

/* Scales, turns around x, then y, then z (degrees), then moves the mesh. */
static inline void gfx3d_place(float *out, double x, double y, double z, double rx, double ry, double rz,
                               double scale) {
    float a = (float)rx * SDL_PI_F / 180, b = (float)ry * SDL_PI_F / 180, c = (float)rz * SDL_PI_F / 180;
    float sa = SDL_sinf(a), ca = SDL_cosf(a), sb = SDL_sinf(b), cb = SDL_cosf(b);
    float sc = SDL_sinf(c), cc = SDL_cosf(c), k = (float)scale;
    float model[16] = {k * cc * cb,
                       k * sc * cb,
                       k * -sb,
                       0,
                       k * (cc * sb * sa - sc * ca),
                       k * (sc * sb * sa + cc * ca),
                       k * cb * sa,
                       0,
                       k * (cc * sb * ca + sc * sa),
                       k * (sc * sb * ca - cc * sa),
                       k * cb * ca,
                       0,
                       (float)x,
                       (float)y,
                       (float)z,
                       1};
    SDL_memcpy(out, model, sizeof(model));
}

static inline int gfx3d_draw_mesh(gubid_scene3d *s, gubid_mesh3d *mesh, double x, double y, double z,
                                  double rx, double ry, double rz, double scale, int64_t color,
                                  int64_t texture, int64_t lit) {
    if (mesh->failed || texture < 0 || texture >= s->texture_count) return 1;
    if (!mesh->count) return 0;
    if (s->draw_count == s->draw_room) {
        int room = s->draw_room ? s->draw_room * 2 : 16;
        gfx3d_draw *grown = room <= 65536 ? SDL_realloc(s->draws, (size_t)room * sizeof(*grown)) : NULL;
        if (!grown) return 1;
        s->draws = grown;
        s->draw_room = room;
    }
    gfx3d_draw *draw = &s->draws[s->draw_count];
    draw->first = s->frame.count;
    draw->count = mesh->count - mesh->count % 3;
    if (gfx3d_append(&s->frame, mesh->data, draw->count)) return 1;
    gfx3d_place(draw->model, x, y, z, rx, ry, rz, scale);
    gfx3d_view(s, draw->mvp);
    gfx3d_multiply(draw->mvp, draw->mvp, draw->model);
    SDL_FColor rgba = gfx3d_color(color);
    draw->color[0] = rgba.r;
    draw->color[1] = rgba.g;
    draw->color[2] = rgba.b;
    draw->color[3] = 1;
    draw->texture = (int)texture;
    draw->lit = lit != 0;
    s->draw_count++;
    return 0;
}

static inline int gfx3d_fill_vertices(gubid_scene3d *s, SDL_GPUCommandBuffer *commands) {
    Uint32 size = (Uint32)s->frame.count * GFX3D_FLOATS * (Uint32)sizeof(float);
    if (!size) return 0;
    if (size > s->vertex_room) {
        if (s->upload) SDL_ReleaseGPUTransferBuffer(s->device, s->upload);
        if (s->vertices) SDL_ReleaseGPUBuffer(s->device, s->vertices);
        SDL_GPUTransferBufferCreateInfo transfer = {SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, size * 2, 0};
        SDL_GPUBufferCreateInfo buffer = {SDL_GPU_BUFFERUSAGE_VERTEX, size * 2, 0};
        s->upload = SDL_CreateGPUTransferBuffer(s->device, &transfer);
        s->vertices = SDL_CreateGPUBuffer(s->device, &buffer);
        s->vertex_room = s->upload && s->vertices ? size * 2 : 0;
        if (!s->vertex_room) return 1;
    }
    void *into = SDL_MapGPUTransferBuffer(s->device, s->upload, true);
    if (!into) return 1;
    SDL_memcpy(into, s->frame.data, size);
    SDL_UnmapGPUTransferBuffer(s->device, s->upload);
    SDL_GPUCopyPass *pass = SDL_BeginGPUCopyPass(commands);
    SDL_GPUTransferBufferLocation from = {s->upload, 0};
    SDL_GPUBufferRegion to = {s->vertices, 0, size};
    SDL_UploadToGPUBuffer(pass, &from, &to, true);
    SDL_EndGPUCopyPass(pass);
    return 0;
}

/* Renders the draws since the last clear and puts the picture in the window at (x, y). */
static inline int gfx3d_render(gubid_window *w, gubid_scene3d *s, int64_t x, int64_t y) {
    if (s->window_number != gfx_window_number) return 1;
    SDL_GPUCommandBuffer *commands = SDL_AcquireGPUCommandBuffer(s->device);
    if (!commands) return 1;
    if (gfx3d_fill_vertices(s, commands)) {
        SDL_CancelGPUCommandBuffer(commands);
        return 1;
    }
    SDL_GPUColorTargetInfo color;
    SDL_zero(color);
    color.texture = s->color;
    color.clear_color = s->clear;
    color.load_op = SDL_GPU_LOADOP_CLEAR;
    color.store_op = SDL_GPU_STOREOP_STORE;
    SDL_GPUDepthStencilTargetInfo depth;
    SDL_zero(depth);
    depth.texture = s->depth;
    depth.clear_depth = 1;
    depth.load_op = SDL_GPU_LOADOP_CLEAR;
    depth.store_op = SDL_GPU_STOREOP_DONT_CARE;
    depth.stencil_load_op = SDL_GPU_LOADOP_DONT_CARE;
    depth.stencil_store_op = SDL_GPU_STOREOP_DONT_CARE;
    SDL_GPURenderPass *pass = SDL_BeginGPURenderPass(commands, &color, 1, &depth);
    if (s->draw_count) {
        SDL_BindGPUGraphicsPipeline(pass, s->pipeline);
        SDL_GPUBufferBinding binding = {s->vertices, 0};
        SDL_BindGPUVertexBuffers(pass, 0, &binding, 1);
    }
    for (int i = 0; i < s->draw_count; i++) {
        gfx3d_draw *draw = &s->draws[i];
        struct { float mvp[16], model[16]; } transform;
        struct { float color[4], light[4], options[4]; } material = {{0}, {0}, {0}};
        SDL_memcpy(transform.mvp, draw->mvp, sizeof(transform.mvp));
        SDL_memcpy(transform.model, draw->model, sizeof(transform.model));
        SDL_memcpy(material.color, draw->color, sizeof(material.color));
        SDL_memcpy(material.light, s->light, sizeof(material.light));
        material.options[0] = (float)draw->lit;
        SDL_GPUTextureSamplerBinding picture = {s->textures[draw->texture], s->sampler};
        SDL_PushGPUVertexUniformData(commands, 0, &transform, sizeof(transform));
        SDL_PushGPUFragmentUniformData(commands, 0, &material, sizeof(material));
        SDL_BindGPUFragmentSamplers(pass, 0, &picture, 1);
        SDL_DrawGPUPrimitives(pass, (Uint32)draw->count, 1, (Uint32)draw->first, 0);
    }
    SDL_EndGPURenderPass(pass);
    SDL_GPUCopyPass *copy = SDL_BeginGPUCopyPass(commands);
    SDL_GPUTextureRegion from = {s->color, 0, 0, 0, 0, 0, (Uint32)s->width, (Uint32)s->height, 1};
    SDL_GPUTextureTransferInfo to = {s->download, 0, (Uint32)s->width, (Uint32)s->height};
    SDL_DownloadFromGPUTexture(copy, &from, &to);
    SDL_EndGPUCopyPass(copy);
    SDL_GPUFence *fence = SDL_SubmitGPUCommandBufferAndAcquireFence(commands);
    if (!fence) return 1;
    int failed = !SDL_WaitForGPUFences(s->device, true, &fence, 1);
    SDL_ReleaseGPUFence(s->device, fence);
    const void *pixels = failed ? NULL : SDL_MapGPUTransferBuffer(s->device, s->download, false);
    if (!pixels) return 1;
    failed = !SDL_UpdateTexture(s->picture, NULL, pixels, s->width * 4);
    SDL_UnmapGPUTransferBuffer(s->device, s->download);
    SDL_FRect rect = gfx_rect(x, y, s->width, s->height);
    return failed || !SDL_RenderTexture(w->renderer, s->picture, NULL, &rect);
}

#endif
