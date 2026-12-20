cmake_minimum_required(VERSION 3.20)
project(GrainConsumer LANGUAGES C)

add_executable(consumer consumer.c)
set_target_properties(consumer PROPERTIES
    C_STANDARD 11
    C_STANDARD_REQUIRED YES
    C_EXTENSIONS NO
    RUNTIME_OUTPUT_DIRECTORY "$<1:${CMAKE_BINARY_DIR}>")
target_include_directories(consumer PRIVATE "${GRAIN_INCLUDE}")
target_link_libraries(consumer PRIVATE "${GRAIN_LIBRARY}")
if(MSVC)
    target_compile_options(consumer PRIVATE /W4 /WX)
else()
    target_compile_options(consumer PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
