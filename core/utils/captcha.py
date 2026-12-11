"""图片验证码：Pillow 绘制，验证码内容存放在 session。"""
import io
import random

from PIL import Image, ImageDraw, ImageFont

CAPTCHA_SESSION_KEY = 'login_captcha'
CAPTCHA_CHARS = '2345678ABCDEFGHJKLMNPQRSTUVWXY'
CAPTCHA_LENGTH = 4
FONT_CANDIDATES = [
    'C:/Windows/Fonts/arial.ttf',
    'C:/Windows/Fonts/Arial.ttf',
    'C:/Windows/Fonts/consola.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/System/Library/Fonts/Supplemental/Arial.ttf',
]


def _load_font(size):
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001 找不到字体时使用默认字体
            continue
    return ImageFont.load_default()


def generate_code(length=CAPTCHA_LENGTH):
    return ''.join(random.choice(CAPTCHA_CHARS) for _ in range(length))


def render_image(code, width=120, height=40):
    """绘制验证码图片，返回 BytesIO。"""
    image = Image.new('RGB', (width, height), (247, 249, 252))
    draw = ImageDraw.Draw(image)
    font = _load_font(26)

    # 干扰线
    for _ in range(6):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        draw.line((x1, y1, x2, y2), fill=(random.randint(150, 210),) * 3, width=1)

    # 干扰点
    for _ in range(80):
        draw.point((random.randint(0, width), random.randint(0, height)),
                   fill=(random.randint(120, 200),) * 3)

    step = width // (len(code) + 1)
    for index, char in enumerate(code):
        color = (random.randint(20, 90), random.randint(20, 90), random.randint(90, 160))
        x = step * (index + 1) - 12 + random.randint(-3, 3)
        y = random.randint(2, 8)
        draw.text((x, y), char, font=font, fill=color)

    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    buffer.seek(0)
    return buffer
