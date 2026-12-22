from pathlib import Path
import cairosvg

root = Path("android/app/src/main/res")
source = "assets/my-umkm-logo.svg"
densities = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}
for density, size in densities.items():
    folder = root / f"mipmap-{density}"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("ic_launcher.png", "ic_launcher_round.png", "ic_launcher_foreground.png"):
        cairosvg.svg2png(
            url=source,
            write_to=str(folder / name),
            output_width=size,
            output_height=size,
        )
print("My UMKM launcher icons generated.")
