#include <FastNoise/FastNoise.h>

#include <chrono>
#include <iostream>
#include <vector>
#include <thread>
#include <stdexcept>
#include <iomanip>

namespace fn = FastNoise;
using Clock = std::chrono::steady_clock;
using Floats = std::vector<float>;

template<typename F, typename T>
void measure(const char* kind, T parameter, int size, int calls, F call) {
    auto t = Clock::now();
    for (int seed = 0; seed < calls; ++seed) {
        auto r = call(seed);
        asm volatile("" : : "x"(r.min), "x"(r.max) : "memory");
    }
    auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - t).count();
    std::cout << kind << ',' << parameter << ',' << size << ',' << calls << ',' << elapsed << '\n';
}

int main() {
    std::cout << std::setprecision(10) << "kind,parameter,samples_per_call,calls,elapsed_ns\n";
    auto n = fn::New<fn::Perlin>();
    n->SetScale(64);
    n->SetSeedOffset(0);
    for (int width : {1, 3, 4, 7, 8, 9, 15, 16, 17, 31, 32, 33}) {
        Floats out(width * 55);
        measure("width3", width, width * 55, 1000, [&](int seed) {
            return n->GenUniformGrid3D(out.data(), .75f, 0, 0, width, 11, 5, 1, 1, 1, seed);
        });
    }
    for (int count : {1, 257, 4096, 65537}) {
        Floats out(count), x(count), y(count), z(count);
        for (int i = 0; i < count; ++i) {
            x[i] = i * 17 % 331 - 32.25f;
            y[i] = i * 11 % 107 - 63.5f;
            z[i] = i * 29 % 109 - 23.75f;
        }
        measure("positions3", count, count, 64, [&](int seed) {
            return n->GenPositionArray3D(out.data(), count, x.data(), y.data(), z.data(), 0, 0, 0, seed);
        });
    }
    for (float x : {0.f, -64.f, -64.125f, 1048576.f}) {
        measure("sample3", x, 1, 100000, [&](int seed) {
            float v = n->GenSingle3D(x, -32.5f, 16.25f, seed);
            return fn::OutputMinMax{v, v};
        });
    }
    for (int count : {1, 2, 4, 6, 8, 12}) {
        auto base = fn::New<fn::Perlin>();
        base->SetScale(256);
        base->SetSeedOffset(0);
        auto field = fn::New<fn::FractalFBm>();
        field->SetSource(base);
        field->SetGain(.5f);
        field->SetWeightedStrength(0);
        field->SetOctaveCount(count);
        field->SetLacunarity(2);
        Floats out(256);
        auto call = [&](int seed) {
            return field->GenUniformGrid2D(out.data(), -15.25f, 17.5f, 16, 16, 1, 1, seed);
        };
        measure("first2", count, 256, 1, call);
        measure("octaves2", count, 256, 1000, call);
    }
    constexpr int size = 512 * 512;
    for (int buffers : {1, 64}) {
        Floats out(size * buffers);
        measure("buffers2", buffers, size, 128, [&](int seed) {
            return n->GenUniformGrid2D(out.data() + size * (seed % buffers), -15.25f, 17.5f,
                                       512, 512, 1, 1, seed);
        });
    }
    auto base = fn::New<fn::Perlin>();
    base->SetScale(256);
    base->SetSeedOffset(0);
    auto field = fn::New<fn::FractalFBm>();
    field->SetSource(base);
    field->SetGain(.5f);
    field->SetWeightedStrength(0);
    field->SetOctaveCount(6);
    field->SetLacunarity(2);
    Floats oracle(size);
    field->GenUniformGrid2D(oracle.data(), -321.25f, 67.5f, 512, 512, 1, 1, 1337);
    for (int workers : {1, 2, 4, 32}) {
        std::vector<std::thread> threads;
        threads.reserve(workers);
        Floats output(size);
        std::vector<fn::OutputMinMax> ranges(workers);
        measure("workers2", workers, size, 1, [&](int) {
            int height = 512 / workers;
            for (int i = 0; i < workers; ++i) {
                threads.emplace_back([&, i] {
                    ranges[i] = field->GenUniformGrid2D(output.data() + i * height * 512,
                        -321.25f, 67.5f + i * height, 512, height, 1, 1, 1337);
                });
            }
            for (auto& t : threads) t.join();
            fn::OutputMinMax all;
            for (auto r : ranges) all << r;
            return all;
        });
        if (output != oracle) throw std::runtime_error("partition mismatch");
    }
}
