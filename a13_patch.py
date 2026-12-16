#!/usr/bin/env python3
"""Patch Kernarium source so the iOS device build uses the software GPU.

This is the A13 path: KosmicKrisp needs Metal 4 (A14+). The software renderer
already exists for ios-simulator; these edits make the device preset use it.
Run on a macOS Xcode 27 host inside a Kernarium checkout.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

EDITS = [
    (
        # Device preset becomes a software-GPU preset. The prefix points at
        # the simulator-built Apple GPU dependencies (llvmpipe + lavapipe).
        "CMakePresets.json",
        '"UML_APPLE_PLATFORM": "ios",',
        '"UML_APPLE_PLATFORM": "ios-simulator",',
    ),
    (
        "CMakePresets.json",
        '"UML_APPLE_GPU_DEPENDENCY_PREFIX": "${sourceDir}/.build/dependencies/apple-gpu-vulkan-experiment/ios-device-arm64",',
        '"UML_APPLE_GPU_DEPENDENCY_PREFIX": "${sourceDir}/.build/dependencies/apple-gpu-vulkan-experiment/ios-simulator-arm64",',
    ),
    (
        # The device GL provider links the software prefix instead of
        # KosmicKrisp; the prefix verifier is relaxed below.
        "dependencies/cmake/AppleGpuDependencies.cmake",
        "elseif(UML_APPLE_PLATFORM STREQUAL \"ios-simulator\")",
        "elseif(UML_APPLE_PLATFORM STREQUAL \"ios-simulator\" OR UML_APPLE_PLATFORM STREQUAL \"ios\")",
    ),
    (
        "dependencies/cmake/VerifyAppleGpuPrefix.cmake",
        'elseif(PLATFORM STREQUAL "ios-simulator")',
        'elseif(PLATFORM STREQUAL "ios-simulator" OR PLATFORM STREQUAL "ios")',
    ),
    (
        "dependencies/cmake/VerifyAppleGpuPrefix.cmake",
        'if(PLATFORM STREQUAL "ios-simulator")',
        'if(PLATFORM STREQUAL "ios-simulator" OR PLATFORM STREQUAL "ios")',
    ),
    (
        # HostDevice gate no longer refuses A13.
        "Andarium/AndariumCore/Sources/AndariumCore/HostDevice.swift",
        "public static let title = String(localized: \"Needs an A14 chip or later\", bundle: .module)",
        "public static let title = String(localized: \"Software graphics\", bundle: .module)",
    ),
    (
        # Device packaging must carry Lavapipe, not KosmicKrisp.
        "Kernarium/scripts/package-ios-frameworks.sh",
        "GPU_FRAMEWORKS=\"$GL_FRAMEWORKS KosmicKrisp\"",
        "GPU_FRAMEWORKS=\"$GL_FRAMEWORKS Lavapipe\"",
    ),
    (
        # Point the device GPU prefix at the software renderer.
        "Kernarium/scripts/package-ios-frameworks.sh",
        'DEVICE_GPU_PREFIX=${KERNARIUM_DEVICE_GPU_PREFIX:-"$ROOT_DIR/.build/dependencies/apple-gpu-vulkan-experiment/ios-device-arm64"}',
        'DEVICE_GPU_PREFIX=${KERNARIUM_DEVICE_GPU_PREFIX:-"$ROOT_DIR/.build/dependencies/apple-gpu-vulkan-experiment/ios-simulator-arm64"}',
    ),
    (
        # savannah.gnu.org is unreachable from the Actions runner; use the
        # GitHub mirror of the exact pinned gnulib commit.
        "dependencies/manifest.tsv",
        "https://git.savannah.gnu.org/git/gnulib.git",
        "https://github.com/coreutils/gnulib.git",
    ),
    (
        "dependencies/manifest.tsv",
        "https://git.savannah.gnu.org/git/libiconv.git",
        "https://github.com/GitMirroring/libiconv.git",
    ),
    (
        "dependencies/manifest.tsv",
        "https://git.savannah.gnu.org/git/gawk.git",
        "https://github.com/GitMirroring/gawk.git",
    ),
]


def apply(root: Path) -> list[str]:
    changed = []
    for relative, old, new in EDITS:
        path = root / relative
        if not path.is_file():
            raise RuntimeError(f"missing source file: {relative}")
        text = path.read_text(encoding="utf-8")
        if old not in text:
            raise RuntimeError(f"pattern not found in {relative}: {old[:60]}")
        path.write_text(text.replace(old, new), encoding="utf-8")
        changed.append(relative)
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Kernarium checkout")
    args = parser.parse_args()
    root = args.source.resolve()
    if not (root / "AGENTS.md").is_file():
        parser.error(f"not a Kernarium checkout: {root}")
    for name in apply(root):
        print("patched", name)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
