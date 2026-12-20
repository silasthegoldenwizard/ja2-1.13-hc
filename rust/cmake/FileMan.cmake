find_package(Corrosion 0.5 REQUIRED CONFIG)
find_program(P710_CBINDGEN cbindgen REQUIRED)

set(_p710_file_crate "${CMAKE_CURRENT_LIST_DIR}/../ja2-file-ffi")
corrosion_import_crate(MANIFEST_PATH "${_p710_file_crate}/Cargo.toml"
  CRATES ja2_file_ffi FLAGS --offline --locked)

set(_p710_file_include "${CMAKE_CURRENT_BINARY_DIR}/generated")
set(_p710_file_header "${_p710_file_include}/ja2_file.h")
add_custom_command(OUTPUT "${_p710_file_header}"
  COMMAND "${CMAKE_COMMAND}" -E make_directory "${_p710_file_include}"
  COMMAND "${CMAKE_COMMAND}" -E env CARGO_NET_OFFLINE=true
    "${P710_CBINDGEN}" --config "${_p710_file_crate}/cbindgen.toml"
    --crate ja2_file_ffi --output "${_p710_file_header}" "${_p710_file_crate}"
  DEPENDS "${_p710_file_crate}/src/lib.rs" "${_p710_file_crate}/Cargo.toml"
    "${_p710_file_crate}/cbindgen.toml"
    "${_p710_file_crate}/src/io.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/io.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/opening.rs"
    "${_p710_file_crate}/src/query.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/query.rs"
    "${_p710_file_crate}/src/search.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/search.rs"
    "${_p710_file_crate}/src/paths.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/paths.rs"
    "${_p710_file_crate}/src/registry.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/registry.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/staging.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman/staging/ordered.rs"
    "${_p710_file_crate}/../ja2-core/src/fileman.rs"
    "${_p710_file_crate}/../ja2-core/src/lib.rs"
    "${_p710_file_crate}/../ja2-core/Cargo.toml"
    "${_p710_file_crate}/../Cargo.toml" "${_p710_file_crate}/../Cargo.lock"
  VERBATIM)
add_custom_target(p710_rust_file_header DEPENDS "${_p710_file_header}")
add_dependencies(ja2_file_ffi p710_rust_file_header)
target_include_directories(ja2_file_ffi INTERFACE "${_p710_file_include}")
