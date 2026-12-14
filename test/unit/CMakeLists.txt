set_property(DIRECTORY APPEND
        PROPERTY LABELS unit_tests
)

Spglib_add_gtest(TARGET Spglib_tests SOURCES
        test_dataset_access.cpp
        test_error.cpp
        test_version.cpp
)
target_compile_definitions(Spglib_tests PRIVATE
        Spglib_VERSION=${Spglib_VERSION}
        Spglib_VERSION_FULL=${Spglib_VERSION_FULL}
        Spglib_COMMIT=${Spglib_COMMIT}
)

if (TARGET Spglib_symspg)
    # Generate a symbol list for every SPG_API declaration in include/spglib.h
    set(_spglib_header_path "${Spglib_SOURCE_DIR}/include/spglib.h")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
            "${_spglib_header_path}"
    )
    file(READ "${_spglib_header_path}" _spglib_header)
    string(REPLACE "\r\n" "\n" _spglib_header "${_spglib_header}")
    string(REGEX MATCHALL "\nSPG_API[ \t\n]+[^;#]+;" _spglib_api_decls "\n${_spglib_header}")
    set(_spglib_api_symbols "")
    foreach (_decl IN LISTS _spglib_api_decls)
        if (_decl MATCHES "([A-Za-z_][A-Za-z0-9_]*)[ \t\n]*\\(")
            string(APPEND _spglib_api_symbols "SPG_API_SYMBOL(${CMAKE_MATCH_1})\n")
        endif ()
    endforeach ()
    file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/spglib_api_symbols.inc" "${_spglib_api_symbols}")
    target_include_directories(Spglib_tests PRIVATE
            "${CMAKE_CURRENT_BINARY_DIR}"
    )

    # Add non-public tests only if test-suite is run by main project
    target_include_directories(Spglib_tests PRIVATE
            ${Spglib_SOURCE_DIR}/src
    )
    target_compile_definitions(Spglib_symspg PRIVATE SPG_TESTING)
    Spglib_add_gtest(TARGET Spglib_tests SOURCES
            test_delaunay.cpp
            test_niggli.cpp
            test_public_api.cpp
            test_symmetry.cpp
    )
endif ()
