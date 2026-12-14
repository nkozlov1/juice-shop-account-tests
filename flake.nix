{
  description = "Linux development environment for the Juice Shop account tests";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { nixpkgs, ... }:
    {
      packages = nixpkgs.lib.genAttrs [ "x86_64-linux" "aarch64-linux" ] (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          default = pkgs.buildFHSEnv {
            name = "juice-shop-tests";
            # Playwright's downloaded Node and Chromium expect Linux system library paths.
            targetPkgs =
              pkgs: with pkgs; [
                python313
                curl
                alsa-lib
                at-spi2-core
                cairo
                cups
                dbus
                expat
                fontconfig
                glib
                gtk3
                libdrm
                libgbm
                libgcc
                libglvnd
                libx11
                libxcb
                libxcomposite
                libxdamage
                libxext
                libxfixes
                libxkbcommon
                libxrandr
                nspr
                nss
                pango
                liberation_ttf
                udev
              ];
            profile = ''
              export PLAYWRIGHT_BROWSERS_PATH="''${PLAYWRIGHT_BROWSERS_PATH:-0}"
            '';
            runScript = "bash";
          };
        }
      );
    };
}
