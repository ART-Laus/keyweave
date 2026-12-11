# KeyWeave package.
#
# The tool is a single stdlib-only Python script. This derivation only wraps it
# with the runtime tools it invokes: wl-clipboard and libnotify (notify-send).
{
  lib,
  writeShellApplication,
  python3,
  wl-clipboard,
  libnotify,
}:
writeShellApplication {
  name = "keyweave";
  runtimeInputs = [
    python3
    wl-clipboard
    libnotify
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
