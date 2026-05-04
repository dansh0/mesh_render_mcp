from PIL import Image, ImageDraw, ImageFont
import numpy as np
from .views import CONTACT_SHEET_ORDER


_LABEL_HEIGHT = 20
_LABEL_FONT_SIZE = 13
_BG_COLOR = (30, 30, 30)
_LABEL_COLOR = (220, 220, 220)


def _get_font(size: int):
    try:
        return ImageFont.truetype("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()


def build_contact_sheet(
    renders: dict[str, np.ndarray],
    cell_w: int = 400,
    cell_h: int = 300,
    cols: int = 4,
    order: list[str] | None = None,
) -> Image.Image:
    if order is None:
        order = CONTACT_SHEET_ORDER

    names = [n for n in order if n in renders]
    # append any renders not in the standard order
    names += [n for n in renders if n not in names]

    rows = (len(names) + cols - 1) // cols
    sheet_w = cols * cell_w
    sheet_h = rows * (cell_h + _LABEL_HEIGHT)

    sheet = Image.new("RGB", (sheet_w, sheet_h), _BG_COLOR)
    font = _get_font(_LABEL_FONT_SIZE)

    for idx, name in enumerate(names):
        col = idx % cols
        row = idx // cols
        x = col * cell_w
        y = row * (cell_h + _LABEL_HEIGHT)

        img_arr = renders[name]
        cell_img = Image.fromarray(img_arr, "RGB").resize((cell_w, cell_h), Image.LANCZOS)
        sheet.paste(cell_img, (x, y))

        draw = ImageDraw.Draw(sheet)
        label_y = y + cell_h
        draw.rectangle([x, label_y, x + cell_w, label_y + _LABEL_HEIGHT], fill=(20, 20, 20))
        draw.text((x + 6, label_y + 3), name, fill=_LABEL_COLOR, font=font)

    return sheet
