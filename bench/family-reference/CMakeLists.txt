cmake_minimum_required(VERSION 3.21)
project(GrainFamilyReference LANGUAGES CXX)
if(NOT WIN32 OR NOT CMAKE_CXX_COMPILER_ID STREQUAL "Clang" OR
   NOT CMAKE_CXX_COMPILER_FRONTEND_VARIANT STREQUAL "MSVC")
    message(FATAL_ERROR "Use the x64 ClangCL toolset from bench/reference/build.ps1")
endif()

get_filename_component(work "${CMAKE_CURRENT_SOURCE_DIR}/../../.work" ABSOLUTE)
set(fast "${work}/ref-fast")
set(lib "${fast}/fn2/src/Release/FastNoise.lib")
if(NOT EXISTS "${lib}")
    message(FATAL_ERROR "Build the pinned fast reference with bench/reference/build.ps1 first")
endif()

add_executable(family_reference main.cpp)
target_compile_features(family_reference PRIVATE cxx_std_17)
target_include_directories(family_reference SYSTEM PRIVATE
    "${work}/ref-src/include"
    "${fast}/_deps/fastsimd-src/include"
    "${fast}/fn2/src/fastsimd/FastSIMD_FastNoise/include")
target_compile_definitions(family_reference PRIVATE FASTNOISE_STATIC_LIB FASTSIMD_STATIC_LIB
    FASTNOISE2_VERSION="1.1.1" FASTSIMD_IS_RELAXED=1)
target_link_libraries(family_reference PRIVATE "${lib}")
