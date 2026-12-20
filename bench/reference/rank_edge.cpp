#include <FastNoise/FastNoise.h>

#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>

int main() {
    auto field = FastNoise::New<FastNoise::Simplex>();
    field->SetScale(1);
    field->SetSeedOffset(0);
    constexpr float x = -0.16862745583057404f; // 0xbe2cacad
    constexpr float z = -0.6705882549285889f;  // 0xbf2babac
    float below = std::nextafter(x, -std::numeric_limits<float>::infinity());
    std::cout << std::setprecision(10)
              << FastSIMD::GetFeatureSetString(field->GetActiveFeatureSet()) << "\n";
    for (int seed : {0, 1, -1, 1337, -1729, 17, 101, 404, 997, 4099, -37, -733, -8191}) {
        float a = field->GenSingle3D(x, x, z, seed);
        float b = field->GenSingle3D(below, x, z, seed);
        std::cout << seed << " " << a << " " << b << " " << std::abs(a-b) << "\n";
    }
}
