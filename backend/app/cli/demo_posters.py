"""Original, offline demonstration artwork; no organizer logos or external images."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw, ImageFont

from app.cli.demo_catalog import Listing

# Editorial palettes: background, ink, accent, secondary accent.
PALETTES = {
    'Sports': ('#E9EFDF', '#1F493C', '#B3D268', '#F5A36C'),
    'Outdoors': ('#F0E9D5', '#244C42', '#A2B78A', '#E0AB65'),
    'Music': ('#292647', '#F9E7C9', '#A995E3', '#F3A7BB'),
    'Arts & Culture': ('#F8E7D9', '#572E49', '#E99A9B', '#D7A65B'),
    'Technology': ('#DCE8F8', '#213B70', '#799AD6', '#F4CF75'),
    'Networking': ('#FAEAD4', '#623D28', '#D99771', '#8BACC2'),
    'Education': ('#F9EFCA', '#514531', '#E8B862', '#93A8CB'),
    'Workshop': ('#E7E1F4', '#43366E', '#ADA3D2', '#F6B6A0'),
    'Volunteering': ('#DDEADF', '#285B48', '#9BC4A0', '#F2CC79'),
    'Food & Drink': ('#F7E4D9', '#753C34', '#E7A27F', '#E9CA73'),
    'Social': ('#F6DFE6', '#683B5C', '#D594B5', '#F2C776'),
    'Community': ('#E3E9F7', '#314A79', '#9CAFDA', '#F2BC9C'),
}


def font(size: int):
    # Pillow bundles a scalable font, including in python:slim. No OS fonts.
    return ImageFont.load_default(size=size)


def wrap(draw, text, face, width):
    lines, line = [], ''
    for word in text.split():
        candidate = f'{line} {word}'.strip()
        if line and draw.textlength(candidate, font=face) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + ([line] if line else [])


def render_poster(item: Listing) -> tuple[str, bytes]:
    """Return a content-addressed WebP. All text fits in a central safe area."""
    background, ink, accent, secondary = PALETTES[item.category]
    seed = int(sha256(item.key.encode()).hexdigest()[:8], 16)
    image = Image.new('RGB', (900, 1120), background)
    draw = ImageDraw.Draw(image)
    # Category-specific motifs, with variation from the stable event key.
    shift = seed % 100
    if item.category in ('Sports', 'Outdoors', 'Volunteering'):
        for i in range(6):
            x = i * 185 - 110 + shift
            if item.category == 'Sports':
                draw.arc((x - 160, -110, x + 290, 310), 5, 175,
                         fill=accent if i % 2 else secondary, width=34)
            else:
                draw.polygon([(x - 130, 260), (x + 80, 25 + (seed >> i) % 100),
                              (x + 280, 260)], fill=accent if i % 2 else secondary)
        for i in range(6):
            x = i * 180 - 100 + shift
            draw.ellipse((x, 890, x + 300, 1190), fill=accent if i % 2 else secondary)
    elif item.category == 'Music':
        for i in range(12):
            x = 24 + i * 74
            h = 55 + ((seed >> (i % 12)) % 145)
            draw.rounded_rectangle((x, 145 - h // 2, x + 44, 145 + h // 2),
                                   radius=22, fill=accent if i % 2 else secondary)
            draw.ellipse((x - 65, 910, x + 85, 1060), outline=accent if i % 2 else secondary, width=14)
    elif item.category in ('Technology', 'Education', 'Workshop'):
        for i in range(10):
            x = i * 105 - 25 + shift // 2
            y = 18 + ((seed >> (i % 12)) % 90)
            draw.rounded_rectangle((x, y, x + 87, y + 145), radius=19,
                                   fill=accent if i % 2 else secondary)
            draw.line((x + 12, y + 35, x + 75, y + 35), fill=ink, width=3)
            draw.rounded_rectangle((x - 40, 925, x + 48, 1110), radius=20,
                                   fill=secondary if i % 2 else accent)
    else:
        for i in range(5):
            x = shift - 100 + i * 225
            y = 30 + ((seed >> (i * 3)) % 95)
            draw.ellipse((x, y, x + 240, y + 240), fill=accent if i % 2 else secondary)
        for i in range(6):
            x = -150 + i * 220 + shift
            draw.rounded_rectangle((x, 887, x + 160, 1150), radius=80,
                                   fill=secondary if i % 2 else accent)
    draw.rounded_rectangle((62, 250, 838, 865), radius=40, fill=background,
                           outline=ink, width=3)
    draw.text((102, 288), item.category.upper(), fill=ink, font=font(30))
    draw.line((102, 340, 798, 340), fill=ink, width=3)
    for size in range(76, 27, -2):
        face = font(size)
        lines = wrap(draw, item.title, face, 690)
        step = int(size * 1.13)
        if len(lines) * step <= 340 and all(draw.textlength(s, font=face) <= 690 for s in lines):
            break
    y = 370
    for line in lines:
        draw.text((102, y), line, font=face, fill=ink, stroke_width=1)
        y += step
    first, last = date.fromisoformat(item.first), date.fromisoformat(item.last)
    label = first.strftime('%d %b %Y')
    if first != last:
        label += ' - ' + last.strftime('%d %b %Y')
    draw.text((102, 738), label.upper(), font=font(29), fill=ink)
    draw.text((102, 790), 'ONLINE' if item.event_format == 'online' else 'BANDUNG', font=font(27), fill=ink)
    # Unofficial artwork is identifiable even when shared outside the app.
    draw.rounded_rectangle((150, 996, 750, 1060), radius=32, fill=background)
    disclaimer = 'UNOFFICIAL STUDENT ARTWORK' if item.source else 'FICTIONAL COMMUNITY ACTIVITY'
    draw.text((450, 1028), disclaimer, anchor='mm', font=font(23), fill=ink)
    output = BytesIO()
    image.save(output, format='WEBP', quality=84, method=3)
    data = output.getvalue()
    return sha256(data).hexdigest()[:32] + '.webp', data


def publish_posters(directory: Path, assets: dict[str, bytes], created: list[Path]) -> None:
    """Publish files before DB commit; never replace or delete pre-existing media.

    An interrupted process may leave unreferenced content-addressed files; identical
    files can be reused on retry. The caller rolls back and removes newly created
    files on ordinary pre-commit failures.
    """
    directory.mkdir(parents=True, exist_ok=True)
    for filename, data in assets.items():
        target = directory / filename
        if target.exists() or target.is_symlink():
            if target.is_symlink() or target.read_bytes() != data:
                raise ValueError(f'Conflicting poster file: {filename}')
            continue
        temporary = None
        try:
            with NamedTemporaryFile(dir=directory, prefix='.demo-', delete=False) as file:
                temporary = Path(file.name)
                file.write(data)
                file.flush()
                # Flush artwork before publishing the filename.
                os.fsync(file.fileno())
            # Atomic, exclusive link: no existing destination can be overwritten.
            target.hardlink_to(temporary)
            created.append(target)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    # On Linux, persist directory entries before the SQLite transaction commits.
    if os.name == 'posix':
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
