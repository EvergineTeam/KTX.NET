import os
import sys
import subprocess
import argparse
import shutil
import platform
from pathlib import Path
abspath = os.path.abspath

# AndroidNDKPath = "C:/APPS/android-ndk-r26d"
# EmscriptenSDKPath = "C:/APPS/emsdk"

archTransltionStr = {"Win32":"x86", "x64":"x64", "ARM":"arm", "ARM64":"arm64"}

def rel_path(path):
    return abspath(os.path.join(os.path.dirname(__file__), path))

def built_lib_path(compilePath, fileName):
    # libktx 5 places its libraries under lib/, earlier versions at the root of the build folder.
    path = os.path.join(compilePath, "lib", fileName)
    return path if os.path.exists(path) else os.path.join(compilePath, fileName)

codePath = rel_path("KTX-Software")
runtimesRelPath = "KTXGen/Evergine.Bindings.KTX/runtimes"
outputRelPath = runtimesRelPath

# --- Windows ---
def build_windows(arch):
    print(f"Building for Windows {arch}...\n")
    compilePath = rel_path(f"build/windows/{arch}")
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-A", arch,
        "-DBUILD_TESTING=OFF",
    ]
    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    build_cmd = ["cmake", "--build", compilePath, "--config", "Release",]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    archStr = archTransltionStr[arch]

    srcPath = os.path.join(compilePath, "Release/ktx.dll")
    dstPath = rel_path(f"{outputRelPath}/win-{archStr}/native/ktx.dll")
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

# --- MacOS ---
def build_mac():
    print("Building for Mac...\n")
    arch = "x64" if platform.machine() == "x86_64" else "arm64"
    compilePath = rel_path(f"build/mac/{arch}")
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_TESTING=OFF",
        "-DKTX_FEATURE_TESTS=OFF",
        # libktx 5 defaults to macOS 13.3 only because its unit tests use std::filesystem. 12.0 is the minimum of .NET 10.
        "-DCMAKE_OSX_DEPLOYMENT_TARGET=12.0",
    ]
    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    build_cmd = ["cmake", "--build", compilePath, ]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)
    
    srcPath = os.path.join(compilePath, "Release/libktx.dylib")
    dstPath = f"{outputRelPath}/osx-{arch}/native/ktx.dylib"
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

# --- IOS ---
def build_ios_arm64(ios_platform):
    ios_platforms = {
        "OS64" : "ios-arm64",
        "SIMULATORARM64": "iossimulator-arm64",
    }
    build_output_folder = {
        "OS64" : "Release-iphoneos",
        "SIMULATORARM64": "Release-iphonesimulator",
    }[ios_platform]
    if not ios_platform in ios_platforms.keys():
        print(f"Invalid iOS platform({ios_platform}). Valid values are {ios_platforms.keys()}")
        sys.exit(1)
    runtimesFolderName = ios_platforms[ios_platform]

    print(f"Building for {runtimesFolderName} ...\n")
    compilePath = rel_path(f"build/{runtimesFolderName}")
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-G", "Xcode",
        "-DASTCENC_ISA_NEON=ON",
        f'-DCMAKE_TOOLCHAIN_FILE={rel_path("cmake/toolchains/ios.toolchain.cmake")}',
        f"-DPLATFORM={ios_platform}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=OFF",

        "-DBUILD_TESTING=OFF",
        "-DKTX_FEATURE_DOC=OFF",
        "-DKTX_FEATURE_LOAD_TEST_APPS=OFF",
        "-DKTX_FEATURE_PY=OFF",
        "-DKTX_FEATURE_TESTS=OFF",
        "-DKTX_FEATURE_TOOLS=OFF",
        "-DKTX_FEATURE_TOOLS_CTS=OFF",
        "-DKTX_FEATURE_VK_UPLOAD=OFF",
        "-DKTX_GENERATE_VK_FILES=OFF",
    ]
    print(cmake_cmd)
    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)
    
    build_cmd = ["cmake", "--build", compilePath, "--config", "Release"]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    # copy to OUT folder
    # libktx 5 builds the static library as ktx.framework/ktx under lib/, earlier versions as libktx.a.
    srcPath = os.path.join(compilePath, "lib", build_output_folder, "ktx.framework", "ktx")
    if not os.path.exists(srcPath):
        srcPath = os.path.join(compilePath, build_output_folder, "libktx.a")
    dstPath = rel_path(f"{outputRelPath}/{runtimesFolderName}/native/ktx.a")
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

# --- Wasm ---
def build_wasm(EmscriptenSDKPath):
    print("Building for WebAssembly...\n")
    emsdk_env = os.path.abspath(os.path.join(EmscriptenSDKPath, "emsdk_env.bat"))
    subprocess.run([emsdk_env])
    os.environ["EMSCRIPTEN"] = abspath(os.path.join(EmscriptenSDKPath, "upstream", "emscripten"))

    toolchainFile = abspath(f"{EmscriptenSDKPath}/upstream/emscripten/cmake/Modules/Platform/Emscripten.cmake")
    nodeDir = abspath(f"{EmscriptenSDKPath}/node")
    nodeVersion = os.listdir(nodeDir)[0]
    crosscompilingEmulator = os.path.join(nodeDir, nodeVersion, "/bin/node.exe")
    compilePath = rel_path("build/wasm")
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-GNinja",
        "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_TOOLCHAIN_FILE={toolchainFile}",
        f"-DCMAKE_CROSSCOMPILING_EMULATOR={crosscompilingEmulator}",
        "-DBUILD_TESTING=OFF",
        "-DKTX_FEATURE_JS=OFF",
        "-DKTX_FEATURE_TESTS=OFF",
        # The Basis Universal JPEG reader of libktx 5 uses setjmp. .NET links browser-wasm apps with WebAssembly exception
        # handling, and with it the WebAssembly setjmp, so the library must use the same one.
        "-DCMAKE_C_FLAGS=-sSUPPORT_LONGJMP=wasm",
        "-DCMAKE_CXX_FLAGS=-sSUPPORT_LONGJMP=wasm",
        # As on Android: astcenc builds with -Werror, and this clang warns that it does not support its floating point options.
        "-DASTCENC_WERROR=OFF",
    ]
    if ninjaExePath:
        ninjaExePath_absolute = abspath(ninjaExePath)
        cmake_cmd.append(f"-DCMAKE_MAKE_PROGRAM={ninjaExePath_absolute}")
        
    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    # Only the library: libktx 4 has no option to leave out its JavaScript bindings, which need C++17 with this Emscripten.
    build_cmd = ["cmake", "--build", compilePath, "--target", "ktx"]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    srcPath = abspath(built_lib_path(compilePath, "libktx.a"))
    dstPath = rel_path(f"{outputRelPath}/browser-wasm/native/ktx.a")
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

    # libktx 4 leaves astcenc in an archive of its own, and .NET links ktx.a into the app with nothing beside it.
    astcencPath = os.path.join(compilePath, "external", "astc-encoder", "Source", "libastcenc-none-static.a")
    if os.path.exists(astcencPath):
        result = subprocess.run([abspath(f"{EmscriptenSDKPath}/upstream/bin/llvm-ar"), "qL", dstPath, astcencPath])
        if result.returncode != 0:
            sys.exit(result.returncode)

    # Whatever the archive leaves undefined is missing in the browser, and with no entry point nothing is live,
    # so the linker has to be told to keep every section. Linked as .NET links: with WebAssembly exception handling.
    result = subprocess.run([
        abspath(f"{EmscriptenSDKPath}/upstream/emscripten/emcc"),
        "-Wl,--whole-archive", dstPath, "-Wl,--no-whole-archive", "-Wl,--no-gc-sections",
        "-fwasm-exceptions", "-sSUPPORT_LONGJMP=wasm", "--no-entry", "-o", os.path.join(compilePath, "link-check.js"),
    ])
    if result.returncode != 0:
        sys.exit(result.returncode)

# --- Android ---
def build_android(AndroidNDKPath, abi, abiFolder):
    print(f"Building for Android {abi}...\n")
    compilePath = rel_path(f"build/android/{abiFolder}")
    toolchainFile = abspath(os.path.join(AndroidNDKPath, "build/cmake/android.toolchain.cmake"))
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-G", "Ninja",
        f"-DCMAKE_TOOLCHAIN_FILE={toolchainFile}",
        "-DANDROID_TOOLCHAIN=clang",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_CXX_FLAGS_RELEASE=-O3",
        "-DANDROID_TOOLCHAIN=clang",
        f"-DANDROID_ABI={abi}",
        "-DANDROID_PLATFORM=android-28",
        "-DANDROID_STL=c++_static",
        "-DBUILD_TESTING=OFF",
        "-DKTX_FEATURE_TESTS=OFF",
        # astcenc builds with -Werror, and clang for armeabi-v7a warns that it does not support its floating point options.
        "-DASTCENC_WERROR=OFF",
    ]
    if ninjaExePath:
        ninjaExePath_absolute = abspath(ninjaExePath)
        cmake_cmd.append(f"-DCMAKE_MAKE_PROGRAM={ninjaExePath_absolute}")

    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    build_cmd = ["cmake", "--build", compilePath]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)

    builtLib = built_lib_path(compilePath, "libktx.so")
    llvm_strip = abspath(os.path.join(AndroidNDKPath, "toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-strip"))
    strip_cmd = [
        llvm_strip,
        "-s", builtLib
    ]
    result = subprocess.run(strip_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)
    
    srcPath = abspath(builtLib)
    dstPath = rel_path(f"{outputRelPath}/android-{abiFolder}/native/ktx.so")
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

# --- Linux ---
def build_linux(arch):
    print(f"Building for Linux {arch}...\n")
    compilePath = rel_path(f"build/linux/{arch}")
    cmake_cmd = [
        "cmake",
        "-S", codePath,
        "-B", compilePath,
        "-DCMAKE_BUILD_TYPE=Release",
        "-GNinja",
        "-DBUILD_TESTING=OFF",
    ]
    if platform.machine() == "x86_64" and arch == "ARM64":
        cmake_cmd += [ # crosscompiling
            "-DCMAKE_SYSTEM_PROCESSOR=aarch64",
            "-DCMAKE_C_COMPILER=aarch64-linux-gnu-gcc",
            "-DCMAKE_CXX_COMPILER=aarch64-linux-gnu-g++",
        ]

    result = subprocess.run(cmake_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)
    
    build_cmd = ["cmake", "--build", compilePath, "--config", "Release",]
    result = subprocess.run(build_cmd)
    if result.returncode != 0:
        sys.exit(result.returncode)
    
    archStr = archTransltionStr[arch]

    srcPath = os.path.join(compilePath, "Release/libktx.so")
    dstPath = rel_path(f"{outputRelPath}/linux-{archStr}/native/ktx.so")
    os.makedirs(os.path.dirname(dstPath), exist_ok=True)
    shutil.copy2(srcPath, dstPath)

parser = argparse.ArgumentParser()
parser.add_argument("-v", "--verbose", action="store_true")
parser.add_argument("--windows", help = "Build for Windows", action="store_true")
parser.add_argument("--emscripten_sdk", help = "Path to the Emscripten SDK install dir")
parser.add_argument("--android_ndk", help = "Path to the Android NDK install dir")
parser.add_argument("--ninja_path", help = "Path to the ninja executable")
parser.add_argument("--ios", action="store_true", help = "Build for iOS arm64")
parser.add_argument("--output_path", help = "Path to the output directory")
args = parser.parse_args()

ninjaExePath = args.ninja_path
outputRelPath = args.output_path if args.output_path else outputRelPath

if os.name == 'nt':
    if args.windows:
        build_windows("x64")
elif platform.system() == 'Darwin':
    build_mac()
    if args.ios:
        build_ios_arm64("OS64")
        build_ios_arm64("SIMULATORARM64")
elif platform.system() == 'Linux':
    build_linux("x64")
    build_linux("ARM64")

#build_uwp("Win32")
#build_uwp("x64")
#build_uwp("ARM")
#build_uwp("ARM64")

if args.emscripten_sdk:
    build_wasm(args.emscripten_sdk)

if args.android_ndk:
    if not "JAVA_HOME" in os.environ:
        java_path = abspath("openjdk/bin")
        os.environ["JAVA_HOME"] = java_path
        os.environ["PATH"] = f"{java_path};{os.environ['PATH']}"
    build_android(args.android_ndk, "arm64-v8a", "arm64")
    build_android(args.android_ndk, "armeabi-v7a", "arm")
    build_android(args.android_ndk, "x86_64", "x64")