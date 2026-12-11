{
  description = "KeyWeave — layout-aware text conversion for Wayland";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs: rec {
        keyweave = pkgs.callPackage ./nix/package.nix { };
        default = keyweave;
      });

      homeManagerModules = {
        default = import ./nix/hm-module.nix;
        keyweave = import ./nix/hm-module.nix;
      };

      # Convenience alias for older flake consumers.
      homeManagerModule = import ./nix/hm-module.nix;
    };
}
