# KeyWeave Home Manager module.
#
# Installs the `keyweave` executable and, unless disabled, the five Alt
# bindings in Hyprland. The bindings use evdev keycodes so they refer to the
# same physical keys under every active layout.
{ config, lib, pkgs, ... }:
let
  cfg = config.programs.keyweave;
  settings = cfg.settings;

  # The upstream WKLS configuration is compiled into keyweave.py. To keep the
  # upstream defaults untouched while still allowing declarative overrides, the
  # module exports the values as environment variables; keyweave.py falls back
  # to the upstream defaults when a variable is unset.
  envLines = lib.filter (line: line != "") [
    (lib.optionalString (settings.showNotify != null)
      "export KEYWEAVE_SHOW_NOTIFY=${if settings.showNotify then "1" else "0"}")
    (lib.optionalString (settings.timestampFormat != null)
      "export KEYWEAVE_TIMESTAMP_FORMAT=${lib.escapeShellArg settings.timestampFormat}")
    (lib.optionalString (settings.layouts != null)
      "export KEYWEAVE_LAYOUTS=${lib.escapeShellArg (builtins.toJSON settings.layouts)}")
    (lib.optionalString (settings.transitions != null)
      "export KEYWEAVE_TRANSITIONS=${lib.escapeShellArg (builtins.toJSON settings.transitions)}")
    (lib.optionalString cfg.paste "export KEYWEAVE_PASTE=1")
    (lib.optionalString (cfg.pasteSettleMs != null)
      "export KEYWEAVE_PASTE_SETTLE_MS=${toString cfg.pasteSettleMs}")
    (lib.optionalString (cfg.pasteDelayMs != null)
      "export KEYWEAVE_PASTE_DELAY_MS=${toString cfg.pasteDelayMs}")
  ];

  keyweave = pkgs.writeShellScriptBin "keyweave" ''
    ${lib.concatStringsSep "\n" envLines}
    exec ${cfg.package}/bin/keyweave "$@"
  '';

  bind = action: key:
    "bind = ${cfg.hyprland.modifier}, ${key}, exec, ${keyweave}/bin/keyweave ${action}";
in
{
  options.programs.keyweave = {
    enable = lib.mkEnableOption "KeyWeave layout-aware text conversion";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalExpression "keyweave";
      description = "The KeyWeave package to install.";
    };

    paste = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Paste the result into the focused window and restore the previous
        clipboard instead of leaving the converted text on the clipboard.
        Requires a compositor with the virtual-keyboard protocol (Hyprland,
        Sway, …) and the `wtype` tool, which the package provides.
      '';
    };

    pasteSettleMs = lib.mkOption {
      type = lib.types.nullOr lib.types.ints.unsigned;
      default = null;
      description = ''
        How long to wait (in milliseconds) before synthesizing Ctrl+V, so the
        shortcut modifier (Alt) can be released. null keeps the default
        (250 ms). Increase it if you tend to hold the shortcut for longer.
      '';
    };

    pasteDelayMs = lib.mkOption {
      type = lib.types.nullOr lib.types.ints.unsigned;
      default = null;
      description = ''
        How long to wait (in milliseconds) for the focused application to read
        the clipboard before it is restored. null keeps the default (400 ms).
      '';
    };

    settings = {
      showNotify = lib.mkOption {
        type = lib.types.nullOr lib.types.bool;
        default = null;
        description = ''
          Override SHOW_NOTIFY. null keeps the upstream default (true).
        '';
      };

      timestampFormat = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        description = ''
          Override TIMESTAMP_FORMAT (strftime). null keeps the upstream default.
        '';
      };

      layouts = lib.mkOption {
        type = lib.types.nullOr (lib.types.listOf lib.types.str);
        default = null;
        description = ''
          Override LAYOUTS. All strings must have the same length and matching
          key positions. null keeps the upstream EN/UA/RU layouts.
        '';
      };

      transitions = lib.mkOption {
        type = lib.types.nullOr (lib.types.attrsOf lib.types.int);
        default = null;
        description = ''
          Override TRANSITIONS as an attribute set of layout-index pairs.
          null keeps the upstream rules.
        '';
      };
    };

    hyprland = {
      enable = lib.mkOption {
        type = lib.types.bool;
        default = true;
        description = ''
          Add the five KeyWeave bindings to Hyprland. Disable this to install
          the executable only and wire the shortcuts yourself.
        '';
      };

      modifier = lib.mkOption {
        type = lib.types.str;
        default = "ALT";
        description = "Modifier used by the KeyWeave bindings.";
      };

      keys = {
        uppercase = lib.mkOption {
          type = lib.types.str;
          default = "code:30"; # physical U
          description = "Key for uppercase conversion.";
        };
        lowercase = lib.mkOption {
          type = lib.types.str;
          default = "code:46"; # physical L
          description = "Key for lowercase conversion.";
        };
        swapcase = lib.mkOption {
          type = lib.types.str;
          default = "code:39"; # physical S
          description = "Key for swapcase conversion.";
        };
        layout = lib.mkOption {
          type = lib.types.str;
          default = "code:45"; # physical K
          description = "Key for layout switching.";
        };
        timestamp = lib.mkOption {
          type = lib.types.str;
          default = "code:40"; # physical D
          description = "Key for inserting a timestamp.";
        };
      };
    };
  };

  config = lib.mkIf cfg.enable {
    home.packages = [ keyweave ];

    wayland.windowManager.hyprland.extraConfig =
      lib.mkIf cfg.hyprland.enable (lib.mkAfter ''
        # KeyWeave — layout-aware text conversion
        ${bind "--uppercase" cfg.hyprland.keys.uppercase}
        ${bind "--lowercase" cfg.hyprland.keys.lowercase}
        ${bind "--swapcase" cfg.hyprland.keys.swapcase}
        ${bind "" cfg.hyprland.keys.layout}
        ${bind "--timestamp" cfg.hyprland.keys.timestamp}
      '');
  };
}
