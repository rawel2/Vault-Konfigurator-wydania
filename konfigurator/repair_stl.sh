#!/usr/bin/env bash
# VAULT configurator – English name for napraw_stl.sh (repairs the STL meshes of the library, macOS/Linux).
# All the logic is in napraw_stl.sh; arguments (folders, --workers, --skip XL …) are passed on.
exec "$(dirname "$0")/napraw_stl.sh" "$@"
