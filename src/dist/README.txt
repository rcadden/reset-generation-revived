RESET GENERATION REVIVED
========================

Reset Generation (RedLynx / Nokia, 2008) running natively on Windows 10/11
in widescreen HD. Single-player: Tutorial, Story Mode and Arcade (you vs up to 3 AI).

RUN
  Double-click ResetGeneration-Revived.exe. No Java install needed.
  Keep this folder somewhere you can write to (Desktop, Documents, Games),
  not "Program Files": the game saves progress and settings inside it.

CONTROLS (keyboard)
  Arrow keys ........ move cursor / blocks / menu selection
  Ctrl .............. action: tap to rotate blocks or select, HOLD to drop blocks
  Enter ............. Select (left soft key)
  Esc ............... Back / skip intro
  F11 or Alt+Enter .. toggle fullscreen
  Keys can be remapped in Settings > Custom Keys.

HOW TO PLAY (short)
  Rescue your Princess and bring an enemy Princess to your Castle.
  Each round has simultaneous phases:
    1. Blocks  - drop Tetris-style blocks; five starred blocks in a row form a
                 Combo. You move farther and fight better on your own Combos.
    2. Cannons - shoot two enemy blocks (Combos and Heroes are immune).
    3. Move    - pick a path with the arrows, press Ctrl to move/attack/pick up.
  Items (grenades, batteries...) and each hero's special Power add chaos.

SETTINGS
  See app\revived.ini (resolution, fullscreen, scaling filter).

NOTES
  * Windows SmartScreen / Defender may flag unsigned builds (sometimes as a
    generic heuristic like "Wacatac.H!ml" — note "!ml" = Machine Learning, not
    ".html"). This is a false positive caused by the unsigned launcher and
    bundled 2008 game DLL; verify the release SHA-256 checksum on GitHub if in
    doubt.
  * "Quick Match" and "Online" use the Reset Generation Revived server (set server=
    in app\revived.ini). Online play is a work in progress: matchmaking works, but
    matches do not start yet. Play Arcade Mode against the AI meanwhile.
  * On first launch the game adapts its data files to your resolution
    (originals are kept as *.pak.orig).

Credits: Reset Generation (c) 2008 RedLynx / Nokia. 2020 standalone revival by
curoviyxru, bodyz and bs0dd. Widescreen/HD launcher: Reset Generation Revived.
