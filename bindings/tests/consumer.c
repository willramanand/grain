/* Exercise the installed C header and linker independently of ctypes. */
#include "grain.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
        return 1; \
    } \
} while (0)

_Static_assert(sizeof(float) == 4, "binary32 required");
_Static_assert(sizeof(GrainRange) == 8, "range layout");
_Static_assert(offsetof(GrainAxis, count) == 8, "axis layout");
_Static_assert(offsetof(GrainAxis, step) == 8 + sizeof(size_t), "axis step");
_Static_assert(offsetof(GrainSlice, length) == sizeof(void *), "slice layout");
_Static_assert(offsetof(GrainInfo, lanes) == 16, "plan metadata layout");
_Static_assert(offsetof(GrainInfo, input_limit) == 16 + 4 * sizeof(size_t), "plan bounds");

int main(int argc, char **argv) {
    CHECK(argc == 2);
    CHECK(grain_abi_version() == 1);
    FILE *recipe = NULL;
#ifdef _MSC_VER
    CHECK(fopen_s(&recipe, argv[1], "rb") == 0);
#else
    recipe = fopen(argv[1], "rb");
#endif
    CHECK(recipe != NULL);
    uint8_t bytes[88];
    CHECK(fread(bytes, 1, sizeof(bytes), recipe) == sizeof(bytes));
    CHECK(fgetc(recipe) == EOF);
    CHECK(fclose(recipe) == 0);

    int32_t status = -1;
    CHECK(grain_prepare(bytes, sizeof(bytes) - 1, 0, &status) == NULL);
    CHECK(status == 9);
    GrainField *field = grain_prepare(bytes, sizeof(bytes), 1, &status);
    CHECK(field != NULL && status == 0);
    memset(bytes, 0, sizeof(bytes)); /* The caller can release recipe storage. */
    GrainInfo info = {0};
    CHECK(grain_describe(field, &info) == 0);
    CHECK(info.dimensions == 4 && info.revision == 2 && info.profile == 0);
    CHECK(info.lanes == 1 && info.backend == 1 && info.evaluations == 1);

    const GrainAxis grid[] = {
        {-2, 3, .5f, 1}, {-1, 2, 2, 0}, {1, 2, .25f, .5f}, {0, 2, 2, -.25f}
    };
    float data[26];
    for (size_t i = 0; i < 26; ++i) data[i] = 91;
    float *out = data + 1;
    GrainRange span = {11, 17};
    CHECK(grain_grid(field, grid, 3, -1729, out, 24, &span) == 11);
    CHECK(grain_grid(field, grid, 4, -1729, out, 23, &span) == 6);
    for (size_t i = 0; i < 26; ++i) CHECK(data[i] == 91);
    CHECK(span.min == 11 && span.max == 17);
    CHECK(grain_grid(field, grid, 4, -1729, out, 24, &span) == 0);
    CHECK(data[0] == 91 && data[25] == 91);
    CHECK(span.min == -3 && span.max == 19);
    for (size_t i = 0; i < 24; ++i) {
        /* x + 2y + 4z + 8w with x varying fastest. */
        float expected = -3 + .5f * (float)(i % 3) + 4 * (float)(i / 3 % 2)
                         + (float)(i / 6 % 2) + 16 * (float)(i / 12);
        CHECK(out[i] == expected);
    }
    const float x[] = {-2, 1, 3}, y[] = {1.5f, 0, -.5f};
    const float z[] = {1, -1, 2}, w[] = {1, 1, 0};
    const GrainSlice axes[] = {{x, 3}, {y, 3}, {z, 3}, {w, 3}};
    CHECK(grain_positions(field, axes, 4, 7, out, 3, NULL) == 0);
    CHECK(out[0] == 13 && out[1] == 5 && out[2] == 10);
    CHECK(grain_tileable(field, 1, 1, 6.2831853f, 6.2831853f, 0, out, 1, &span) == 0);
    CHECK(out[0] > 4.99999f && out[0] < 5.00001f);
    CHECK(span.min == out[0] && span.max == out[0]);
    grain_destroy(field);
    grain_destroy(NULL);
    return 0;
}
