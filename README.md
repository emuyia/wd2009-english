An English translation of the 2009 feature phone version of *White Day: A Labyrinth Named School* (화이트데이: 학교라는 이름의 미궁).

Saves work across the original Korean and English patched versions.

## Applying the patch

Unpack the patch and run:

```bash
python3 patcher.py game.zip
```

## Building the patch

```bash
python3 build.py game.zip
```

Requirements:

- **Pillow** (`pip install pillow`)
- **An ARM compiler**, `arm-none-eabi-gcc`. It comes with devkitARM, or as the package `arm-none-eabi-gcc-cs` on Fedora, `gcc-arm-none-eabi` on Debian and Ubuntu, or `arm-none-eabi-gcc` in Homebrew.
