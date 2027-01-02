/* The one shader pair of the 3D functions of the graphics library: meshes with
   an optional texture, lit by one directional light or not at all.
   Build with scripts/build_shaders.py. Resource spaces follow SDL_GPU. */

#ifdef VERTEX
cbuffer Transform : register(b0, space1) {
    float4x4 mvp;
    float4x4 model;
};

struct Input {
    float3 position : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
};
#endif

struct Varying {
    float3 normal : TEXCOORD0;
    float2 uv : TEXCOORD1;
    float4 position : SV_Position;
};

#ifdef VERTEX
Varying main(Input input) {
    Varying output;
    output.position = mul(mvp, float4(input.position, 1));
    output.normal = mul((float3x3)model, input.normal);
    output.uv = input.uv;
    return output;
}
#else
[[vk::combinedImageSampler]][[vk::binding(0, 2)]]
Texture2D<float4> picture : register(t0, space2);
[[vk::combinedImageSampler]][[vk::binding(0, 2)]]
SamplerState smooth : register(s0, space2);

cbuffer Material : register(b0, space3) {
    float4 color;
    float4 light; /* Direction the light travels, and the ambient share. */
    float4 options; /* x: 1 lit, 0 flat. */
};

float4 main(Varying input) : SV_Target0 {
    float4 result = color * picture.Sample(smooth, input.uv);
    if (options.x > 0) {
        float length2 = dot(input.normal, input.normal);
        float facing = length2 > 0 ? max(dot(input.normal / sqrt(length2), -light.xyz), 0) : 0;
        result.rgb *= light.w + (1 - light.w) * facing;
    }
    return result;
}
#endif
