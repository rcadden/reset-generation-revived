# Native port: recompiled engine, desktop test host, Android APK

The Android version (and a future Java-free Windows build) runs the original x86 engine as
**portable C produced by static recompilation** — option C of `ANDROID_PLAN.md`. No emulator
and no JIT: every instruction of `ResetGeneration-Win32-Web.dll` is translated ahead of time.

```
game/ResetGeneration/ResetGeneration-Win32-Web.dll
   │  Ghidra (headless): tools/ghidra_scripts/ExportPcode.java
   ▼
decompiled/native/pcode.txt        raw P-code of all 468k instructions (local, git-ignored)
   │  tools/recomp/recomp.py
   ▼
$RG_BUILD/gen/rg_gen_*.c           ~12,000 C functions + address→function table (generated)
   │  + native/rt/      runtime: guest memory, dispatch, Win32 + JNI shims, engine glue, net client
   │  + native/host/desktop/rgtest.c   headless test driver (Windows, llvm-mingw)
   │  + native/android/main.c          NativeActivity host (NDK)
   ▼
rgtest.exe  /  libresetgen.so → dist/ResetGeneration-Revived-<ver>.apk
```

## How the translation works

* **Input is Ghidra P-code**, not x86 decoded by hand: Ghidra's SLEIGH spec gives exact
  semantics for every instruction, including flags. `ExportPcode.java` writes one line per
  instruction and P-code op, plus Ghidra's function entries and switch-table targets.
* **One C function per guest function.** Entries are Ghidra's functions, plus code addresses
  found in data (vtables: 1,271 extra) and in instruction immediates (callbacks pushed as
  arguments). A function's body is everything reachable from its entry without crossing a
  call; code shared between functions is duplicated; a jump into another entry is a tail call.
* **Guest memory** is one flat 4 GB reservation; guest pointers stay 32-bit (`M + addr`).
  Memory map: stack `0x00100000`, TEB `0x00400000`, JNI tables `0x00500000`, image
  `0x10000000`, heap `0x20000000`, VirtualAlloc `0x40000000`, host stubs `0xF0000000+`.
* **Registers:** EAX..EDI are copied into C locals at function entry and spilled around calls,
  so the C compiler keeps them in host registers. Flags are function-local (MSVC code never
  keeps flags live across a call) and dead flag computations disappear in the optimiser.
  x87, DF and rare registers live in a register file indexed by Ghidra's register offsets;
  80-bit x87 values are host doubles (the engine's hot code is integer/fixed-point).
* **Calls** push the real return address on the guest stack (code that inspects it still
  works) and call the C function; `RET` pops it and returns. Indirect calls and jumps go
  through `rt_call()` (hash table), which also routes the fake addresses of imports and JNI
  functions to host stubs.
* **Fast paths:** `REP MOVS/STOS` become `memmove`/`memset`; `CPUID` reports a Pentium
  without SSE2, so the CRT never takes its SSE2 paths (the only instructions left untranslated).

## Runtime (native/rt)

| File | Role |
|---|---|
| `rt.h`, `rt.c` | memory access helpers used by generated code, dispatch, string ops, CPUID, 80-bit floats |
| `win32.c` | PE loader (sections, exports, IAT → stubs), guest heap, the 86 kernel32/winmm imports |
| `jni.c` | fake `JNIEnv` (240-entry table in guest memory): strings, direct buffers, `Call*Method` → host |
| `engine.c`, `engine.h` | boot sequence and per-frame API (`rg_init`, `rg_tick`, `rg_key`, `rg_audio`, `rg_pixels`) |
| `net.c`, `net.h` | online play: the engine's SNAP Mobile interface on the relay (`MULTIPLAYER.md`), ws:// |

The Win32/JNI behaviour mirrors `tools/emu/rgemu.py`, the Unicorn emulator used as the oracle.

## Building

Prerequisites (portable, under `C:\dev\toolchains`): Ghidra 12 + JDK 21 (export), llvm-mingw
(desktop), Android SDK with NDK 29, build-tools 36 and platform 36 (APK), 32-bit JDK 17
(build-time data patching). Build outputs go to `$RG_BUILD` (default `C:\dev\rgbuild`) —
keep them out of OneDrive: the generated code is ~90 MB of C.

```bash
tools/ghidra_export.sh            # once per DLL change: Ghidra analysis -> decompiled/native/pcode.txt
tools/build_native_desktop.sh     # -> $RG_BUILD/rgtest.exe (headless test driver)
tools/build_android.sh            # -> dist/ResetGeneration-Revived-<version>.apk
```

`build_android.sh` options: `ABIS="arm64-v8a x86_64"` (default both), `VERSION=0.1.0`,
`SERVER=ws://host:8787/ws` (default relay address baked into the APK).

## Android app

Install the debug APK by sideloading: copy `dist/ResetGeneration-Revived-<version>.apk` to the
phone and open it (allow "install unknown apps" for the file manager), or
`adb install -r dist/ResetGeneration-Revived-<version>.apk`.

* NativeActivity with no Java code; min SDK 26 (Android 8), target 36; arm64-v8a + x86_64,
  16 KB page-aligned native library.
* Game data ships as assets and is copied to internal storage on first launch of each build
  (saves are kept). The paks are pre-patched for the 640×360 engine size (`rg.PatchTool`).
* The window buffer is 720 px high at the screen's aspect ratio; the game is drawn 2× in the
  middle and the touch controls sit in the side bars: d-pad (left), Action (right, tap/hold
  like Ctrl), Select and Back (top corners). Tapping the engine's "Select"/"Back" soft-key
  labels at the bottom corners works too. Gamepads and keyboards: d-pad/stick, A = Action,
  Start/X = Select, B/Back = Back; on-screen controls hide while a pad is used.
* **Drop button** (above Action): a tap that holds Ctrl for 700 ms by itself. The engine drops a
  piece when Ctrl has been held 500 ms (`FUN_100d4ed0` polls the key-down time), which is awkward
  on a touchscreen.
* The tutorial only accepts a drop at its forced target (position and rotation compared in
  `FUN_100d4c00`; the target is the blinking outline). The piece cursor starts one cell off and its
  ghost sits over existing blocks, so it is nearly invisible. Move it with the d-pad, tap Action
  to rotate, then drop. A tutorial popup swallows the first key press while it is shown.
* **Tutorial dialogue centring.** The tutorial / story dialogue screen (speech box, text, portrait)
  is laid out for 240 px width. `recomp.py` has a `PATCHES` table that shifts its three x
  positions by (640 - 240) / 2 = 200 at recompile time (`FUN_100b8570`: box centre `0x78`, text
  `0x4b`, portrait x). Constants are for the native 640x360 build.
* **Win/lose screen centring.** The end-of-match scenes (`menus.pak` `heroNN_win` / `_loseNN`,
  `end_arena_menu`) are drawn by `FUN_100dafa0` straight onto the screen with 240-wide coordinates.
  `recomp.py` (`XOFF_FUNCS`, `XOFF_DRAW`) sets `rt_xoff = 200` while that function runs, and the
  engine's device draw `FUN_10052de0` (surface, &pos, &rect, frame) adds it to pos.x (restored on
  return); draws coming from the text-box widgets (return address 0x100a2xxx) are skipped because
  they centre on the real screen width themselves. Verified in the headless driver with the
  engine's built-in `WIN_LOSE_TEST` screen (the debug "View" animation), sprites, labels and
  "ABUSED BY" text centred; a real match end was not reached. The debug screen is opened with
  `RG_DEBUG_WINLOSE=<tick>` (`engine.c`): after the main menu is up, DOWN x3 + RETURN on "View".
* **Ghost / highlight clipped on the right.** The board's tile views (the block-placement ghost,
  highlight layers; `FUN_100867c0`) draw only the viewport columns `[start, grid+0x18+1)`; `grid+0x18`
  is 13 (sized for 240 px). On 640 the centred board starts at viewport column 4, so tile columns 10-11
  were never drawn. `recomp.py` patches the viewport load at `0x10086822` (`VIEW_COLS_EXTRA`); the
  Windows build gets the same fix from `DllPatcher` (31 columns).
* **Tutorial piece ghost.** The ghost of the piece being placed lives in an overlay layer drawn
  under the blocks, and the tutorial starts the cursor on top of existing blocks, so it was
  invisible. `hook_tile_tool` (engine.c, hooked at `FUN_100d5350`, the placement tool's
  activation) moves the start of the cursor 3 cells left of the forced target when one is set.
  Full path: move Right x3, rotate once, hold (or tap Drop).
* The native host clears the framebuffer before every tick (the Java host's `CLEAR_EACH_FRAME`);
  a tick that draws nothing keeps the previous frame.
* Audio: AAudio, the engine's 8 kHz mono mix resampled to the device rate.
* Pause/resume freezes the engine clock so its 32 fps limiter does not race on resume.
* Online: `files/revived.ini` in the app's internal storage holds `server=` and `nickname=`
  (written on first launch with the build's default server and a random name).

## Testing

`rgtest.exe <dll> <data dir> <frames> <out dir> [--keys F:KEY,...] [--every N] [--realtime]`
runs the engine (virtual clock unless `--realtime`), writes `hashes.txt` (framebuffer hash per
frame) and PPM screenshots. `RG_NICK` / `RG_SERVER` set the online identity.

Verified (2026-10-17): boot, intro, menus, wipes, tutorial with input on the desktop driver;
the APK on an Android 15 x86_64 emulator (intro, menu, touch d-pad/Select into a mode);
Quick Match through login, casino and matchmaking against the local relay.

Differential testing against the original: `RT_API_TRACE=file rgtest …` and
`py -I tools/emu/rgemu.py <dir> <out> <frames> 640 360 --api-trace file` log every Win32/JNI
call; the first divergence points at the bug (155,659 calls matched after the fixes).

Debug build (`EXTRA_CFLAGS=-DRT_CALLTRACE tools/build_native_desktop.sh`): crashes print the
last 48 function entries and the guest call stack; `RECOMP_ARGS="--trace a,b"` logs entries of
chosen functions; `RT_LIVE_TRIGGER=addr:N` logs the N function entries after `addr`;
`RT_NET_DEBUG=1` logs incoming packets.

## Known limits

* On 20:9 phones the side bars are narrow, so the d-pad and Action button partially overlap the
  edges of the game image (translucent). Controls were reduced ~20% (`u = BH / 12.5f`, `sc=3`
  labels) to trim overlap; a layout option (smaller game, wider bars) would reduce it further.
* Downloading the APK on a Windows PC in Chrome/Edge can trigger a Microsoft Defender heuristic
  false positive (`Trojan:Win32/Wacatac.H!ml`, sometimes misread as `wacatac.html`) because the
  APK archive bundles `assets/game/ResetGeneration-Win32-Web.dll` (a 32-bit Windows PE DLL whose
  static data/exports/IAT are read by `rt_load_image()`). Future fix: replace the raw PE DLL in
  APK assets with a plain data-only image (no `MZ`/`PE` header, no `.text` x86 code).
* Debug-signed APK (`C:\dev\rgbuild\debug.keystore`); a release key is needed for Play.

* The fight-popup position patch (`DllPatcher`) is not in the recompiled build yet; it needs
  the P-code export to be taken from the patched DLL.
* C++ exceptions / SEH unwinding are not implemented (`RaiseException` aborts); none were seen.
* The native net client speaks plain `ws://` only (no TLS yet).
