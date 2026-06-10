"""
Generate a default gradient background image for GrobeCam.
Run this once during setup: python generate_default_bg.py
"""
from PIL import Image, ImageDraw
import os

def generate_gradient(width=1280, height=720, output_path="assets/default_bg.jpg"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    # Deep space gradient: dark blue → purple → near-black
    for y in range(height):
        t = y / height
        r = int(10 + t * 30)
        g = int(8 + t * 15)
        b = int(40 + t * 60)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Add subtle diagonal accent
    for x in range(width):
        t = x / width
        r = int(20 + t * 50)
        g = int(10 + t * 20)
        b = int(60 + t * 80)
        alpha = 0.3
        pixel_y = int((x / width) * height * 0.4)
        if pixel_y < height:
            existing = img.getpixel((x, pixel_y))
            blended = (
                int(existing[0] * (1 - alpha) + r * alpha),
                int(existing[1] * (1 - alpha) + g * alpha),
                int(existing[2] * (1 - alpha) + b * alpha),
            )
            draw.point((x, pixel_y), fill=blended)

    img.save(output_path, "JPEG", quality=95)
    print(f"Generated: {output_path}")

if __name__ == "__main__":
    generate_gradient()
