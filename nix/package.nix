# KeyWeave package.
#
# The tool is a single stdlib-only Python script. This derivation only wraps it
# with the runtime tools it invokes: wl-clipboard, libnotify (notify-send) and
# wtype (auto-paste via the virtual keyboard protocol).
{
  lib,
  writeShellApplication,
  python3,
  wl-clipboard,
  libnotify,
  wtype,
}:
writeShellApplication {
  name = "keyweave";
  runtimeInputs = [
    python3
    wl-clipboard
    libnotify
    wtype
  ];
  text = ''
    exec python3 ${../keyweave.py} "$@"
  '';
  meta = {
    description = "Layout-aware text conversion for Wayland";
    homepage = "https://github.com/ART-Laus/keyweave";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "keyweave";
  };
}
