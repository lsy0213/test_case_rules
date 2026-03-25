"""
图形验证码生成模块（防暴力破解）

生成随机字符验证码图片，返回 base64 与唯一 uuid，供登录接口校验。
"""
import random
import string
import base64
from io import BytesIO
from typing import Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# 验证码字符集（去除易混淆的 0O1lI）
CAPTCHA_CHARS = string.ascii_uppercase + string.digits
CAPTCHA_CHARS = CAPTCHA_CHARS.replace('0', '').replace('O', '').replace('1', '').replace('I', '').replace('L', '')


def get_font(size: int = 32):
    """获取字体，优先系统字体，否则使用 Pillow 默认"""
    if not HAS_PIL:
        return None
    try:
        # Windows 常见字体
        for name in ('arial.ttf', 'Arial.ttf', 'C:\\Windows\\Fonts\\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
            try:
                return ImageFont.truetype(name, size)
            except (OSError, IOError):
                continue
    except Exception:
        pass
    return ImageFont.load_default()


def generate_captcha_image(text: str, width: int = 120, height: int = 40) -> bytes:
    """
    生成验证码图片 PNG 字节流。
    使用 Pillow 绘制文字与简单干扰
    """
    if not HAS_PIL:
        # 无 Pillow 时返回最小合法 PNG（1x1 像素），验证码逻辑仍可用
        return base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='
        )

    image = Image.new('RGB', (width, height), color=(248, 248, 252))
    draw = ImageDraw.Draw(image)
    font = get_font(28)

    # 绘制字符（略错位增加可读性）
    for i, ch in enumerate(text):
        x = 12 + i * 26 + random.randint(-2, 2)
        y = 6 + random.randint(-2, 2)
        color = (random.randint(30, 100), random.randint(30, 100), random.randint(30, 100))
        draw.text((x, y), ch, fill=color, font=font)

    # 简单干扰线
    for _ in range(3):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)], fill=(200, 200, 200), width=1)

    buf = BytesIO()
    image.save(buf, format='PNG')
    return buf.getvalue()


def create_captcha(length: int = 4) -> Tuple[str, bytes]:
    """
    生成一组验证码：随机字符串与 PNG 图片字节。
    返回 (text_lower, png_bytes)。uuid 由调用方生成并保存。
    """
    text = ''.join(random.choice(CAPTCHA_CHARS) for _ in range(length))
    text_lower = text.lower()
    png_bytes = generate_captcha_image(text)
    return text_lower, png_bytes
