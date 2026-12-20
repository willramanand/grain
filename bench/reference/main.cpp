#include <FastNoise/FastNoise.h>
#include <FastNoise/FastNoise_C.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#if !FASTNOISE_CALC_MIN_MAX
#error "The primary contract requires min/max reduction"
#endif

namespace fn = FastNoise;
using ISA = FastSIMD::FeatureSet;
using Clock = std::chrono::steady_clock;
using namespace std::chrono;
using std::string;

struct Grid {
    int nx, ny, nz;
    float x = -321.25f, y = 67.5f, z = -23.75f, step = 1.f;

    int count() const { return nx * ny * nz; }
};

Grid dimensions(const string& id, bool quality) {
    if (quality) {
        Grid g = id.back() == '2' ? Grid{256, 256, 1} : Grid{64, 64, 64};
        return {g.nx, g.ny, g.nz, -2017.25f, 1067.5f, -1023.75f, 8.f};
    }
    if (id == "T2") return {16, 16, 1};
    if (id == "H2") return {17, 17, 1};
    if (id == "R3") return {32, 32, 128};
    if (id == "C3") return {16, 16, 512};
    return id.back() == '2' ? Grid{512, 512, 1} : Grid{64, 64, 64};
}

template<typename T>
fn::SmartNode<T> node(ISA isa) {
    auto n = fn::New<T>(isa);
    if (!n || (isa != ISA::Max && n->GetActiveFeatureSet() != isa))
        throw std::runtime_error("requested feature set unavailable");
    return n;
}

template<typename T>
fn::SmartNode<> leaf(ISA isa, float size) {
    auto n = node<T>(isa);
    n->SetScale(size);
    n->SetOutputMin(-1);
    n->SetOutputMax(1);
    n->SetSeedOffset(0);
    return n;
}

template<typename T>
fn::SmartNode<> octaves(ISA isa, float size, int count) {
    auto n = node<T>(isa);
    n->SetSource(leaf<fn::Perlin>(isa, size));
    n->SetOctaveCount(count);
    n->SetGain(0.5f);
    n->SetWeightedStrength(0);
    n->SetLacunarity(2);
    return n;
}

fn::SmartNode<> prepare(const string& id, ISA isa) {
    if (id == "P2" || id == "P3") return leaf<fn::Perlin>(isa, 64);
    if (id == "S2" || id == "S3") return leaf<fn::Simplex>(isa, 64);
    if (id == "F2" || id == "T2" || id == "H2") return octaves<fn::FractalFBm>(isa, 256, 6);
    if (id == "F3" || id == "C3") return octaves<fn::FractalFBm>(isa, 128, 4);
    if (id == "R3") return octaves<fn::FractalRidged>(isa, 128, 5);
    if (id == "B2") {
        auto product = node<fn::Multiply>(isa);
        product->SetLHS(octaves<fn::FractalRidged>(isa, 64, 5));
        product->SetRHS(leaf<fn::Perlin>(isa, 128));
        auto sum = node<fn::Add>(isa);
        sum->SetLHS(octaves<fn::FractalFBm>(isa, 256, 6));
        sum->SetRHS(product);
        return sum;
    }
    throw std::runtime_error("unknown case " + id);
}

fn::OutputMinMax direct(const fn::Generator* n, float* out, Grid g, int seed) {
    if (g.nz == 1)
        return n->GenUniformGrid2D(out, g.x, g.y, g.nx, g.ny, g.step, g.step, seed);
    return n->GenUniformGrid3D(out, g.x, g.y, g.z, g.nx, g.ny, g.nz, g.step, g.step, g.step, seed);
}

// The pinned C bulk functions receive the same const Generator* as their C++ peers.
// The SmartNode owns it for both invocations. No C creation or deletion is needed.
fn::OutputMinMax c_api(const fn::Generator* n, float* out, Grid g, int seed) {
    float r[2];
    if (g.nz == 1)
        fnGenUniformGrid2D(n, out, g.x, g.y, g.nx, g.ny, g.step, g.step, seed, r);
    else
        fnGenUniformGrid3D(n, out, g.x, g.y, g.z, g.nx, g.ny, g.nz, g.step, g.step, g.step, seed, r);
    return {r[0], r[1]};
}

void validate(const fn::Generator* n, Grid g, int seed, const float* out, fn::OutputMinMax r) {
    auto limits = std::minmax_element(out, out + g.count());
    if (r.min != *limits.first || r.max != *limits.second ||
        !std::all_of(out, out + g.count(), [](float v) { return std::isfinite(v); }))
        throw std::runtime_error("invalid field or range");
    // Verify explicit coordinates across row and plane boundaries.
    for (int i : {0, 1, g.nx - 1, g.nx, g.nx * g.ny - 1, g.count() - 1}) {
        float x = g.x + i % g.nx * g.step;
        float y = g.y + i / g.nx % g.ny * g.step;
        float z = g.z + i / (g.nx * g.ny) * g.step;
        float point = g.nz == 1 ? n->GenSingle2D(x, y, seed) : n->GenSingle3D(x, y, z, seed);
        if (std::abs(point - out[i]) > 1e-5f)
            throw std::runtime_error("grid and literal point disagree at " + std::to_string(i));
    }
    std::ofstream file;
    file.exceptions(std::ios::failbit | std::ios::badbit);
    file.open(std::to_string(seed) + ".bin", std::ios::binary);
    file.write(reinterpret_cast<const char*>(out), g.count() * sizeof(float));
    file.close();
}

long long elapsed(Clock::time_point t) {
    return duration_cast<nanoseconds>(Clock::now() - t).count();
}

constexpr int seeds[] = {0, 1337, -1729};

template<auto fill>
void batch(const fn::Generator* n, float* out, Grid g, int cycles) {
    fn::OutputMinMax r;
    auto start = Clock::now();
    for (int cycle = 0; cycle < cycles; ++cycle) {
        for (int seed : seeds) {
            r = fill(n, out, g, seed);
            // Expose the destination and both reductions to an opaque memory observer.
            asm volatile("" : : "r"(out), "x"(r.min), "x"(r.max) : "memory");
        }
    }
    auto ns = elapsed(start);
    std::cout << ns << ' ' << r.min << ' ' << r.max << std::endl;
}

int main(int argc, char** argv) try {
    if (argc < 2) throw std::runtime_error("expected case name");
    bool quality = false;
    ISA isa = ISA::Max;
    unsigned offset = 0;
    for (int i = 2; i < argc; ++i) {
        string arg(argv[i]);
        if (arg == "quality") quality = true;
        else if (arg == "sse2") isa = ISA::SSE2;
        else if (arg == "avx2") isa = ISA::AVX2;
        else if (arg == "scalar") isa = ISA::SCALAR;
        else if (arg.rfind("offset=", 0) == 0) offset = std::stoul(arg.substr(7));
        else throw std::runtime_error("invalid argument");
    }
    if (offset >= 64 || offset % 4) throw std::runtime_error("invalid buffer alignment");
    auto start = Clock::now();
    auto graph = prepare(argv[1], isa);
    auto prep = elapsed(start);
    auto n = graph.get();
    Grid g = dimensions(argv[1], quality);
    std::vector<float> storage(g.count() + 32);
    auto residue = reinterpret_cast<std::uintptr_t>(storage.data()) % 64;
    float* out = storage.data() + ((64 - residue) % 64 + offset) / sizeof(float);
    if (quality) {
        for (int seed : {17, 101, 404, 997, 4099, -37, -733, -8191})
            validate(n, g, seed, out, direct(n, out, g, seed));
        return 0;
    }
    long long first = 0;
    for (int seed : seeds) {
        start = Clock::now();
        auto r = direct(n, out, g, seed);
        if (seed == 0) first = elapsed(start);
        validate(n, g, seed, out, r);
        std::vector<float> expected(out, out + g.count());
        auto from_c = c_api(n, out, g, seed);
        if (r.min != from_c.min || r.max != from_c.max ||
            !std::equal(expected.begin(), expected.end(), out))
            throw std::runtime_error("C and direct bulk results disagree");
    }
    std::cout << std::setprecision(9) << "READY " << FastSIMD::GetFeatureSetString(n->GetActiveFeatureSet())
              << ' ' << prep << ' ' << first << ' ' << reinterpret_cast<std::uintptr_t>(out) % 64 << std::endl;
    int cycles;
    while (std::cin >> cycles && cycles != 0) {
        if (cycles > 0) batch<direct>(n, out, g, cycles);
        else if (cycles > -2147483647) batch<c_api>(n, out, g, -cycles);
        else throw std::runtime_error("invalid count");
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << std::endl;
    return 2;
}
