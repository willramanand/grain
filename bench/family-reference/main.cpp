#include <FastNoise/FastNoise.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

static_assert(FASTNOISE_CALC_MIN_MAX, "Family diagnostics require extrema");

namespace fn = FastNoise;
using ISA = FastSIMD::FeatureSet;
using Field = fn::SmartNode<>;
using Recipe = std::pair<std::string, Field>;
using Metric = fn::DistanceFunction;
using CellMode = fn::CellularDistance::ReturnType;
using Scheme = fn::VectorizationScheme;
using Clock = std::chrono::steady_clock;

constexpr int seeds[] = {0, 1337, -1729};
constexpr int point_count = 1051;
constexpr int grid_size = 1056;
constexpr float amplitude_sum = 1.f + .5f + .25f + .125f;

// The same feature set is required at every node, including controls.
struct Graphs {
    ISA isa;

    template<class T>
    fn::SmartNode<T> node() const {
        auto n = fn::New<T>(isa);
        if (!n || n->GetActiveFeatureSet() != isa)
            throw std::runtime_error("feature set unavailable for a requested node");
        return n;
    }

    template<class T>
    fn::SmartNode<T> scaled(float size) const {
        auto n = node<T>();
        n->SetScale(size);
        return n;
    }

    Field mapped(const Field& source, float low, float high) const {
        auto n = node<fn::Remap>();
        n->SetSource(source);
        n->SetFromMin(-1);
        n->SetFromMax(1);
        n->SetToMin(low);
        n->SetToMax(high);
        n->SetClampOutput(false);
        return n;
    }

    Field cellular(Metric metric, CellMode mode, bool second = false) const {
        auto n = scaled<fn::CellularDistance>(13.75f);
        n->SetDistanceFunction(metric);
        n->SetDistanceIndex0(second ? 1 : 0);
        n->SetDistanceIndex1(second ? 0 : 1);
        n->SetReturnType(mode);
        return n;
    }

    template<class T>
    fn::SmartNode<T> layers() const {
        auto n = node<T>();
        n->SetGain(.5f);
        n->SetLacunarity(2);
        n->SetOctaveCount(4);
        n->SetWeightedStrength(0);
        return n;
    }

    template<class T>
    Field fractal(const Field& source) const {
        auto n = layers<T>();
        n->SetSource(source);
        auto normalized = node<fn::Multiply>();
        normalized->SetLHS(n);
        normalized->SetRHS(1.f / amplitude_sum);
        return normalized;
    }

    template<class T>
    fn::SmartNode<T> warp(Scheme scheme) const {
        auto n = scaled<T>(53.25f);
        n->SetSource(scaled<fn::Simplex>(37.5f));
        if constexpr (!std::is_same_v<T, fn::DomainWarpGradient>)
            n->SetVectorizationScheme(scheme);
        return n;
    }

    template<class T>
    void warp_family(std::vector<Recipe>& out, const std::string& name,
                     Scheme scheme = Scheme::OrthogonalGradientMatrix) const {
        auto single = warp<T>(scheme);
        single->SetWarpAmplitude(4.5f);
        out.emplace_back(name + "_warp", single);

        auto repeated = warp<T>(scheme);
        repeated->SetWarpAmplitude(4.5f / amplitude_sum);
        auto progressive = layers<fn::DomainWarpFractalProgressive>();
        progressive->SetSource(repeated);
        auto independent = layers<fn::DomainWarpFractalIndependent>();
        independent->SetSource(repeated);
        out.emplace_back(name + "_progressive", progressive);
        out.emplace_back(name + "_independent", independent);
    }

    std::vector<Recipe> recipes() const {
        std::vector<Recipe> out;
        auto perlin = scaled<fn::Perlin>(37.5f);
        auto simplex = scaled<fn::Simplex>(37.5f);
        auto value = scaled<fn::Value>(53.25f);
        out.emplace_back("perlin", perlin);
        out.emplace_back("simplex", simplex);
        out.emplace_back("super_simplex", scaled<fn::SuperSimplex>(37.5f));
        out.emplace_back("value", value);
        auto white = node<fn::DomainScale>();
        white->SetScaling(1.f / 37.5f);
        white->SetSource(node<fn::White>());
        out.emplace_back("white", white);
        out.emplace_back("sine", scaled<fn::SineWave>(5.75f));
        out.emplace_back("checkerboard", scaled<fn::Checkerboard>(4.25f));
        auto constant = node<fn::Constant>();
        constant->SetValue(.375f);
        out.emplace_back("constant", constant);

        auto gradient = node<fn::Gradient>();
        gradient->SetMultiplier<fn::Dim::X>(.25f);
        gradient->SetMultiplier<fn::Dim::Y>(-.375f);
        gradient->SetMultiplier<fn::Dim::Z>(.125f);
        gradient->SetMultiplier<fn::Dim::W>(-.0625f);
        out.emplace_back("gradient", gradient);
        auto distance = node<fn::DistanceToPoint>();
        distance->SetDistanceFunction(Metric::Euclidean);
        distance->SetPoint(.25f, 3.75f, -1.25f, .375f);
        out.emplace_back("distance", distance);

        auto cells = scaled<fn::CellularValue>(13.75f);
        cells->SetDistanceFunction(Metric::Euclidean);
        out.emplace_back("cell_value", cells);
        auto lookup = scaled<fn::CellularLookup>(13.75f);
        lookup->SetDistanceFunction(Metric::Euclidean);
        auto lookup_value = scaled<fn::Value>(53.25f);
        // FastNoise2 sends seed+1 to its lookup source.
        lookup_value->SetSeedOffset(-1);
        lookup->SetLookup(lookup_value);
        out.emplace_back("cell_lookup", lookup);
        out.emplace_back("cell_distance", cellular(Metric::Euclidean, CellMode::Index0));
        out.emplace_back("cell_second", cellular(Metric::EuclideanSquared, CellMode::Index0, true));
        out.emplace_back("cell_difference", cellular(Metric::Manhattan, CellMode::Index0Sub1));
        out.emplace_back("cell_sum", cellular(Metric::MaxAxis, CellMode::Index0Add1));
        out.emplace_back("cell_product", cellular(Metric::Hybrid, CellMode::Index0Mul1));
        out.emplace_back("cell_ratio", cellular(Metric::Euclidean, CellMode::Index0Div1));

        // FastNoise2 samples the exponent at the displacement from the
        // target. Shift back into the query domain inside the exponent.
        auto exponent = node<fn::DomainOffset>();
        exponent->SetSource(mapped(scaled<fn::Perlin>(88.f), 1.25f, 3.75f));
        exponent->SetOffset<fn::Dim::X>(1.75f);
        exponent->SetOffset<fn::Dim::Y>(-9.25f);
        auto minkowski = node<fn::DistanceToPoint>();
        minkowski->SetPoint(1.75f, -9.25f);
        minkowski->SetDistanceFunction(Metric::Minkowski);
        minkowski->SetMinkowskiP(exponent);
        out.emplace_back("minkowski", minkowski);

        out.emplace_back("perlin_fbm", fractal<fn::FractalFBm>(perlin));
        out.emplace_back("perlin_ridged", fractal<fn::FractalRidged>(perlin));
        out.emplace_back("fbm", fractal<fn::FractalFBm>(simplex));
        out.emplace_back("ridged", fractal<fn::FractalRidged>(simplex));
        warp_family<fn::DomainWarpGradient>(out, "gradient_grid");
        warp_family<fn::DomainWarpSimplex>(out, "simplex_matrix");
        warp_family<fn::DomainWarpSimplex>(out, "simplex_outer", Scheme::GradientOuterProduct);
        warp_family<fn::DomainWarpSuperSimplex>(out, "super_matrix");
        warp_family<fn::DomainWarpSuperSimplex>(out, "super_outer", Scheme::GradientOuterProduct);
        auto dynamic = warp<fn::DomainWarpSimplex>(Scheme::OrthogonalGradientMatrix);
        dynamic->SetWarpAmplitude(mapped(scaled<fn::Value>(96.f), 0.f, 4.5f));
        dynamic->SetAmplitudeScaling<fn::Dim::X>(1.f);
        dynamic->SetAmplitudeScaling<fn::Dim::Y>(.8f);
        dynamic->SetAmplitudeScaling<fn::Dim::Z>(-.5f);
        dynamic->SetAmplitudeScaling<fn::Dim::W>(.3f);
        out.emplace_back("dynamic_warp", dynamic);
        return out;
    }
};

using Axis = std::array<float, point_count>;

Axis axis(int stride, int period, float offset) {
    Axis data;
    for (int i = 0; i < point_count; ++i)
        data[i] = float(i * stride % period) * .25f + offset;
    return data;
}

struct Points {
    Axis x = axis(101, 1031, -128.25f);
    Axis y = axis(173, 1033, -71.125f);
    Axis z = axis(227, 1039, -91.375f);
    Axis w = axis(293, 1049, -177.75f);
};

enum class Layout { Grid, Positions, Tileable };

struct Job {
    const fn::Generator& field;
    const Points& p;
    int dim;
    Layout layout;

    fn::OutputMinMax fill(float* out, int seed) const {
        if (layout == Layout::Tileable)
            return field.GenTileable2D(out, 33, 32, 1.5f, 2.25f, seed);
        if (layout == Layout::Positions) {
            if (dim == 2)
                return field.GenPositionArray2D(out, point_count, p.x.data(), p.y.data(), 0, 0, seed);
            if (dim == 3)
                return field.GenPositionArray3D(out, point_count, p.x.data(), p.y.data(), p.z.data(),
                                                0, 0, 0, seed);
            return field.GenPositionArray4D(out, point_count, p.x.data(), p.y.data(), p.z.data(),
                                            p.w.data(), 0, 0, 0, 0, seed);
        }
        if (dim == 2)
            return field.GenUniformGrid2D(out, -16.625f, 13.5f, 33, 32, 1, 1, seed);
        if (dim == 3)
            return field.GenUniformGrid3D(out, -16.625f, 13.5f, -28.75f, 33, 8, 4, 1, 1, 1, seed);
        return field.GenUniformGrid4D(out, -16.625f, 13.5f, -28.75f, 11.875f,
                                      33, 4, 4, 2, 1, 1, 1, 1, seed);
    }

    std::uint32_t check(std::vector<float>& out) const {
        std::uint32_t digest = 2166136261u;
        std::vector<float> repeat(out.size());
        for (int seed : seeds) {
            std::fill(out.begin(), out.end(), std::numeric_limits<float>::quiet_NaN());
            auto span = fill(out.data(), seed);
            auto limits = std::minmax_element(out.begin(), out.end());
            if (*limits.first != span.min || *limits.second != span.max)
                throw std::runtime_error("bulk extrema disagree with the output");
            for (float value : out) {
                if (!std::isfinite(value))
                    throw std::runtime_error("nonfinite or unwritten output");
                std::uint32_t word;
                std::memcpy(&word, &value, sizeof(word));
                digest = (digest ^ word) * 16777619u;
            }
            auto other = fill(repeat.data(), seed);
            if (other.min != span.min || other.max != span.max ||
                std::memcmp(out.data(), repeat.data(), out.size() * sizeof(float)) != 0)
                throw std::runtime_error("nonrepeatable output");
        }
        return digest;
    }

    long long elapsed(float* out, int calls) const {
        const auto start = Clock::now();
        for (int i = 0; i < calls; ++i) {
            auto span = fill(out, seeds[i % 3]);
            asm volatile("" : : "r"(out), "x"(span.min), "x"(span.max) : "memory");
        }
        return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
    }

    void measure(const std::string& family, const std::string& backend, int rounds) const {
        const char* label = layout == Layout::Grid ? "grid" :
                            layout == Layout::Positions ? "positions" : "tileable";
        std::vector<float> out(layout == Layout::Positions ? point_count : grid_size);
        auto digest = check(out);
        int calls = 3;
        while (calls < 3072 && elapsed(out.data(), calls) < 1000000)
            calls *= 2;
        for (int round = 0; round < rounds; ++round) {
            auto duration = elapsed(out.data(), calls);
            std::cout << family << ',' << dim << ',' << label << ',' << backend << ','
                      << round << ',' << out.size() << ',' << calls << ',' << duration
                      << ',' << digest << '\n';
        }
    }
};

int main(int argc, char** argv) try {
    if (argc != 3) throw std::runtime_error("expected rounds and avx2 or avx512");
    int rounds = std::stoi(argv[1]);
    std::string backend = argv[2];
    if (rounds < 1 || rounds > 100 || (backend != "avx2" && backend != "avx512"))
        throw std::runtime_error("invalid rounds or backend");
    const ISA isa = backend == "avx2" ? ISA::AVX2 : ISA::AVX512;
    if (FastSIMD::DetectCpuMaxFeatureSet() < isa)
        throw std::runtime_error("requested feature set exceeds CPU capabilities");
    Points points;
    std::cout << "family,dim,layout,backend,round,samples,calls,ns,digest\n";
    for (const auto& [family, graph] : Graphs{isa}.recipes()) {
        for (Layout layout : {Layout::Grid, Layout::Positions, Layout::Tileable}) {
            for (int dim = layout == Layout::Tileable ? 4 : 2; dim <= 4; ++dim) {
                try {
                    Job{*graph.get(), points, dim, layout}.measure(family, backend, rounds);
                } catch (const std::exception& e) {
                    throw std::runtime_error(family + " dim=" + std::to_string(dim) +
                                             " layout=" + std::to_string(int(layout)) + " " + e.what());
                }
            }
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
