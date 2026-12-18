import argparse
from math import cos, tau

from PIL import GifImagePlugin, Image, ImageOps, ImageSequence


from desktop_pet.core.resource_paths import DEFAULT_CHARACTER, DEFAULT_SKIN, get_character_path, get_skin_path, is_asset_key


ASSET_DIR = get_character_path(DEFAULT_CHARACTER)
SOURCE_PNG = get_skin_path(DEFAULT_CHARACTER, DEFAULT_SKIN, "character.png")
CANVAS_SIZE = 200
FOOTLINE = 185
SUPERSAMPLE = 3
FRAME_MS = 50
TRANSPARENT_INDEX = 255
ALPHA_THRESHOLD = [0] * 128 + [255] * 128


def opaque_mask(image):
    return image.getchannel("A").point(ALPHA_THRESHOLD)


def load_character(path):
    with Image.open(path) as image:
        character = image.convert("RGBA")
    bounds = opaque_mask(character).getbbox()
    if bounds is None or character.getchannel("A").getextrema()[0] == 255:
        raise ValueError(f"{path} must contain a visible character on a transparent background.")
    return character.crop(bounds)


def make_frame(sprite, width_scale, height_scale):
    size = CANVAS_SIZE * SUPERSAMPLE
    left = (size - sprite.width * width_scale) / 2
    top = FOOTLINE * SUPERSAMPLE - sprite.height * height_scale
    frame = sprite.transform(
        (size, size),
        Image.Transform.AFFINE,
        (1 / width_scale, 0, -left / width_scale, 0, 1 / height_scale, -top / height_scale),
        resample=Image.Resampling.BICUBIC,
    ).resize((CANVAS_SIZE, CANVAS_SIZE), Image.Resampling.LANCZOS)

    # Align the visible silhouette after resampling and GIF's binary alpha threshold.
    left, _, right, bottom = opaque_mask(frame).getbbox()
    dx = (CANVAS_SIZE - (right - left)) // 2 - left
    dy = FOOTLINE - bottom
    if dx or dy:
        aligned_frame = Image.new("RGBA", frame.size)
        aligned_frame.paste(frame, (dx, dy))
        return aligned_frame
    return frame


def index_frame(frame, palette, colors):
    indexed = frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE)
    indexed.paste(TRANSPARENT_INDEX, mask=ImageOps.invert(opaque_mask(frame)))
    indexed.putpalette(colors + [0, 0, 0])
    return indexed


def write_gif(path, frames, loop):
    header_options = {"background": TRANSPARENT_INDEX, "transparency": TRANSPARENT_INDEX}
    if loop is not None:
        header_options["loop"] = loop
    header, _ = GifImagePlugin.getheader(frames[0], info=header_options)

    # Encode each frame explicitly. Pillow's high-level writer can merge equal frames.
    with path.open("wb") as output:
        output.writelines(header)
        for frame in frames:
            output.writelines(
                GifImagePlugin.getdata(
                    frame, duration=FRAME_MS, disposal=2, transparency=TRANSPARENT_INDEX
                )
            )
        output.write(b";")


def make_tray_icon(character, path, crop=None):
    # Fractions of the visible character, after removing transparent margins.
    if crop is not None:
        left, top, right, bottom = crop
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Invalid crop bounds")
        box = tuple(round(v * size) for v, size in zip(crop, character.size * 2))
        head = character.crop(box)
        if not head.getchannel("A").getbbox():
            raise ValueError("Empty portrait")
        ImageOps.pad(head, (64, 64), method=Image.Resampling.LANCZOS,
                     color=(0, 0, 0, 0)).save(path)
        return

    left = round(character.width * 0.21)
    head = character.crop((left, 0, character.width - left, round(character.height * 0.44)))
    icon = ImageOps.pad(head, (60, 60), method=Image.Resampling.LANCZOS, color=(0, 0, 0, 0))
    canvas = Image.new("RGBA", (64, 64))
    canvas.paste(icon, (2, 2))
    canvas.save(path)


def inspect_gif(path, expected_count, expected_loop):
    with Image.open(path) as image:
        loop = image.info.get("loop")
        count = image.n_frames
        durations = []
        poses = []
        if image.size != (CANVAS_SIZE, CANVAS_SIZE):
            raise ValueError(f"{path.name}: wrong canvas size {image.size}")
        for frame in ImageSequence.Iterator(image):
            durations.append(frame.info.get("duration"))
            rgba = frame.convert("RGBA")
            alpha = rgba.getchannel("A")
            bounds = alpha.getbbox()
            if (
                bounds is None
                or bounds[3] != FOOTLINE
                or abs(bounds[0] + bounds[2] - CANVAS_SIZE) > 1
                or alpha.getpixel((0, 0)) != 0
            ):
                raise ValueError(f"{path.name}: frame {frame.tell()} has an invalid silhouette or background")
            poses.append(rgba.tobytes())
    if (count, durations, loop) != (expected_count, [FRAME_MS] * expected_count, expected_loop):
        raise ValueError(f"{path.name}: unexpected GIF attributes: {count=}, {durations=}, {loop=}")
    if len(set(poses)) == 1:
        raise ValueError(f"{path.name}: all frames are identical")
    loop_label = "infinite (loop=0)" if loop == 0 else "once (no loop extension)"
    print(f"{path.name}: {count} frames, {FRAME_MS} ms each, {loop_label}, {sum(durations)} ms total")
    return poses[0], poses[-1]


def main():
    character = load_character(SOURCE_PNG)
    sprite = ImageOps.contain(
        character, (174 * SUPERSAMPLE, 165 * SUPERSAMPLE), method=Image.Resampling.LANCZOS
    )
    neutral = make_frame(sprite, 1, 1)
    palette_length = TRANSPARENT_INDEX * 3
    colors = neutral.convert("RGB").quantize(colors=TRANSPARENT_INDEX).getpalette()[:palette_length]
    colors += [0] * (palette_length - len(colors))
    palette = Image.new("P", (1, 1))
    palette.putpalette(colors)

    breath = [(1 - cos(tau * index / 40)) / 2 for index in range(40)]
    idle = [make_frame(sprite, 1 + 0.014 * phase, 1 + 0.023 * phase) for phase in breath]
    click_scales = (
        (1.000, 1.000), (1.019, 0.970), (1.043, 0.932), (1.060, 0.905),
        (1.046, 0.928), (1.014, 0.976), (0.990, 1.020), (0.983, 1.033),
        (0.990, 1.018), (1.004, 0.992), (1.002, 0.996), (1.000, 1.000),
    )
    click = [make_frame(sprite, width_scale, height_scale) for width_scale, height_scale in click_scales]
    idle_path = ASSET_DIR / "idle.gif"
    click_path = ASSET_DIR / "click.gif"
    write_gif(idle_path, [index_frame(frame, palette, colors) for frame in idle], loop=0)
    write_gif(click_path, [index_frame(frame, palette, colors) for frame in click], loop=None)
    make_tray_icon(character, ASSET_DIR / "tray_icon.png")

    idle_first, _ = inspect_gif(idle_path, expected_count=40, expected_loop=0)
    click_first, click_last = inspect_gif(click_path, expected_count=12, expected_loop=None)
    if idle_first != click_first or idle_first != click_last:
        raise ValueError("The first idle frame and the first and last click frames must match.")
    print("All frame silhouettes share a centered baseline; both click endpoints match idle exactly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tray-only", metavar="ROLE")
    parser.add_argument("--crop", type=float, nargs=4, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    args = parser.parse_args()
    if args.tray_only is not None:
        role = args.tray_only
        if not is_asset_key(role):
            parser.error("Invalid role")
        presets = {"hutao": (0.144, 0, 0.856, 0.52)}
        image = load_character(get_skin_path(role, DEFAULT_SKIN, "character.png"))
        make_tray_icon(image, get_character_path(role, "tray_icon.png"),
                       args.crop or presets.get(role))
    elif args.crop:
        parser.error("--crop requires --tray-only")
    else:
        main()
