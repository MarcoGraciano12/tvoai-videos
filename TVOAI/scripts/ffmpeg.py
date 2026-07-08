import os
import uuid
import logging
import requests
import subprocess
from urllib.parse import urlparse
from PIL import Image, ImageDraw, ImageFont


ALLOWED_CONTENT_TYPES = {"video/mp4"}

ALLOWED_VIDEO_HOSTS = {"video.twimg.com"}

# Default font path inside Debian-based images
__DEFAULT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# Default regular and bold fonts for banner rendering
__DEFAULT_REGULAR_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# Default bold font path inside Debian-based images
__DEFAULT_BOLD_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

__logger = logging.getLogger(__name__)

media_session = requests.Session()

media_session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "video/mp4,video/*,*/*;q=0.8",
    "Referer": "https://x.com/",
})


def download_video(url: str, base_path: str, timeout: int = 30) -> str | None:
    """
    Downloads a video from the given URL and saves it with a UUID filename.
    Uses streaming to avoid loading the entire file into memory.
    Applies security validations before and during download.

    :param url: Direct URL of the video to download.
    :param base_path: Directory where the video will be saved.
    :param timeout: Max seconds to wait for the server response.
    :return: Full path of the saved file, or None if download failed.
    """
    # Ensure the output directory exists before attempting the download
    os.makedirs(base_path, exist_ok=True)

    try:
        parsed_url = urlparse(url)

        # Reject non-HTTPS and untrusted hosts before making any request
        if parsed_url.scheme != "https":
            raise ValueError("Only HTTPS URLs are allowed")
        if parsed_url.hostname not in ALLOWED_VIDEO_HOSTS:
            raise ValueError(f"Video host is not allowed: {parsed_url.hostname}")

        # Stream the response to avoid loading the full file into memory
        response = media_session.get(url, timeout=timeout, stream=True, allow_redirects=False)
        response.raise_for_status()

        # Validate content type before writing anything to disk
        content_type = response.headers.get("Content-Type", "").split(";")[0].strip()
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError(f"Unexpected content type: {content_type}")

        path = os.path.join(base_path, f"{uuid.uuid4()}.mp4")
        downloaded_bytes = 0

        with open(path, "wb") as file:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                downloaded_bytes += len(chunk)
                file.write(chunk)

        __logger.info("Video downloaded successfully: %s", path)
        return path

    except Exception as error:
        __logger.error("Failed to download video: %s", error)
        return None


# =========================
#    CREATE CREDIT ITEM
# =========================

def __measure_text_with_tracking(text: str, font: ImageFont.FreeTypeFont, tracking: int) -> tuple[int, int]:
    """
    Measure the rendered width and height of a string when drawn with letter tracking.

    :param text: Text to measure.
    :param font: Loaded ImageFont instance.
    :param tracking: Extra horizontal pixels between letters.
    :return: Tuple (width, height) in pixels.
    """
    total_width = 0
    max_height = 0

    for char in text:
        bbox = font.getbbox(char)
        char_width = bbox[2] - bbox[0]
        char_height = bbox[3] - bbox[1]
        total_width += char_width + tracking
        max_height = max(max_height, char_height)

    # Remove trailing tracking from the last character
    total_width -= tracking

    # Use font metrics for vertical extent to avoid descender clipping
    ascent, descent = font.getmetrics()
    return total_width, ascent + descent


def __draw_text_with_tracking(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, x: int, y: int, tracking: int, opacity: int) -> None:
    """
    Draw text character by character applying a fixed tracking between letters.

    Pillow does not support letter-spacing natively, so each character is rendered
    individually and its advance width plus tracking is used to position the next one.

    :param draw: Active ImageDraw instance bound to the target canvas.
    :param text: Text to draw.
    :param font: Loaded ImageFont instance.
    :param x: Starting X coordinate.
    :param y: Starting Y coordinate.
    :param tracking: Extra horizontal pixels between letters.
    :param opacity: Alpha channel value for the text color (0-255).
    :return: None.
    """
    cursor_x = x
    color = (255, 255, 255, opacity)  # white with given opacity

    for char in text:
        draw.text((cursor_x, y), char, font=font, fill=color)
        bbox = font.getbbox(char)
        char_width = bbox[2] - bbox[0]
        cursor_x += char_width + tracking


def generate_vertical_credit(text: str, output_path: str, font_size: int = 28, tracking: int = 6, opacity: int = 180, font_path: str = __DEFAULT_FONT) -> bool:
    """
    Generate a PNG with text rendered vertically (rotated 90 degrees counter-clockwise).

    Used for side credits like "Fuente: RedesSociales". Output PNG has a
    transparent background so it can be overlaid onto a video without occluding it.

    :param text: Text to render. Example: "Fuente: RedesSociales".
    :param output_path: Path where the resulting PNG will be saved.
    :param font_size: Font size in points. Defaults to 28.
    :param tracking: Extra horizontal spacing between letters, in pixels. Defaults to 6.
    :param opacity: Text alpha channel value, 0 (transparent) to 255 (opaque). Defaults to 180 (~70%).
    :param font_path: Path to a TrueType font file. Defaults to DejaVu Sans.
    :return: True if the PNG was generated successfully, False otherwise.
    """
    try:
        __logger.info("Generating vertical credit PNG with text %s", text)

        font = ImageFont.truetype(font_path, font_size)

        # Apply tracking by inserting a thin space between characters, then measure size
        spaced_text = (" " * 0).join(text)  # no-op placeholder; actual tracking handled below
        text_width, text_height = __measure_text_with_tracking(text, font, tracking)

        # Add small padding so anti-aliasing edges don't get clipped after rotation
        padding = 10
        canvas_width = text_width + padding * 2
        canvas_height = text_height + padding * 2

        # Create transparent RGBA canvas, draw the text horizontally first
        canvas = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        __draw_text_with_tracking(draw, text, font, padding, padding, tracking, opacity)

        # Rotate 90 degrees counter-clockwise; expand=True resizes the canvas to fit
        rotated = canvas.rotate(90, expand=True, resample=Image.BICUBIC)

        rotated.save(output_path, "PNG")
        __logger.info("Vertical credit PNG saved to %s", output_path)
        return True

    except FileNotFoundError as e:
        __logger.error("Font file not found: %s", e)
        return False

    except OSError as e:
        __logger.error("Failed to write PNG file: %s", e)
        return False

    except Exception as e:
        __logger.error("Unexpected error generating vertical credit: %s", e)
        return False

# =========================
#   CREATE BANNER ITEM
# =========================

def __hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """
    Convert a hexadecimal color string into an RGB tuple.

    Accepts formats with or without leading hash: "#RRGGBB" or "RRGGBB".
    Letters are case-insensitive.

    :param hex_color: Hexadecimal color string in 6-digit format.
    :return: Tuple (R, G, B) with values in the 0-255 range.
    :raises ValueError: If the input is not a valid 6-digit hexadecimal color.
    """
    normalized = hex_color.lstrip("#").strip()

    if len(normalized) != 6:
        raise ValueError(f"Invalid hex color length: {hex_color!r}. Expected 6 digits.")

    try:
        r = int(normalized[0:2], 16)
        g = int(normalized[2:4], 16)
        b = int(normalized[4:6], 16)
    except ValueError:
        raise ValueError(f"Invalid hex color digits: {hex_color!r}.")

    return (r, g, b)


def __wrap_text_to_lines(text: str, font: ImageFont.FreeTypeFont, max_width: int, max_lines: int) -> list[str]:
    """
    Wrap a text string into up to max_lines lines fitting within max_width pixels.

    If the text does not fit in max_lines, the last line is truncated with an ellipsis.

    :param text: Text to wrap.
    :param font: Loaded ImageFont instance used to measure word widths.
    :param max_width: Maximum width in pixels for any single line.
    :param max_lines: Maximum number of lines allowed.
    :return: List of strings, each fitting within max_width.
    """
    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        candidate = f"{current_line} {word}".strip()
        bbox = font.getbbox(candidate)
        candidate_width = bbox[2] - bbox[0]

        if candidate_width <= max_width:
            current_line = candidate
        else:
            if current_line:
                lines.append(current_line)
            current_line = word

            if len(lines) >= max_lines:
                break

    if current_line and len(lines) < max_lines:
        lines.append(current_line)

    # Truncate last line with ellipsis if we ran out of space
    if len(lines) == max_lines:
        remaining_words = words[sum(len(l.split()) for l in lines):]
        if remaining_words:
            last_line = lines[-1]
            while True:
                test_line = f"{last_line}..."
                bbox = font.getbbox(test_line)
                if bbox[2] - bbox[0] <= max_width or " " not in last_line:
                    break
                last_line = last_line.rsplit(" ", 1)[0]
            lines[-1] = f"{last_line}..."

    return lines


def __draw_wrapped_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, 
                        box: tuple[int, int, int, int], color: tuple[int, int, int, int], max_lines: int) -> None:
    """
    Draw text centered horizontally and vertically inside a bounding box, wrapping
    into multiple lines if necessary.

    :param draw: Active ImageDraw instance bound to the target canvas.
    :param text: Text to draw.
    :param font: Loaded ImageFont instance.
    :param box: Bounding box as (left, top, right, bottom).
    :param color: RGBA tuple for the text color.
    :param max_lines: Maximum number of lines to render.
    :return: None.
    """
    left, top, right, bottom = box
    box_width = right - left
    box_height = bottom - top

    lines = __wrap_text_to_lines(text, font, box_width, max_lines)

    # Measure total block height using font metrics for consistent line spacing
    ascent, descent = font.getmetrics()
    line_height = ascent + descent
    block_height = line_height * len(lines)

    # Vertical centering inside the box
    start_y = top + (box_height - block_height) // 2

    for i, line in enumerate(lines):
        bbox = font.getbbox(line)
        line_width = bbox[2] - bbox[0]
        x = left + (box_width - line_width) // 2
        y = start_y + i * line_height
        draw.text((x, y), line, font=font, fill=color)


def generate_title_banner(title: str, subtitle: str, color: str, output_path: str, 
                          title_font_size: int = 45, subtitle_font_size: int = 45) -> bool:
    """
    Generate a PNG banner split horizontally in two halves: the top half is filled
    with the given color and contains the title in white; the bottom half is white
    and contains the subtitle in the given color. Both texts are bold and centered.

    :param title: Main headline displayed in the colored half.
    :param subtitle: Secondary text displayed in the white half.
    :param color: Hexadecimal color string. Accepts "#RRGGBB" or "RRGGBB". Example: "#8A2BE2".
    :param output_path: Path where the resulting PNG will be saved.
    :param title_font_size: Font size in points for the title. Defaults to 72.
    :param subtitle_font_size: Font size in points for the subtitle. Defaults to 72.
    :return: True if the PNG was generated successfully, False otherwise.
    """
    try:
        __logger.info("Generating title banner PNG: %s | %s", title, subtitle)

        # Banner dimensions: taller to accommodate larger text comfortably
        banner_width = 800
        half_height = 100
        banner_height = half_height * 2
        corner_radius = 8

        # Both fonts in bold for stronger visual impact
        title_font = ImageFont.truetype(__DEFAULT_BOLD_FONT, title_font_size)
        subtitle_font = ImageFont.truetype(__DEFAULT_BOLD_FONT, subtitle_font_size)

        rgb = __hex_to_rgb(color)
        color_rgba = (rgb[0], rgb[1], rgb[2], 255)
        white_rgba = (255, 255, 255, 255)

        canvas = Image.new("RGBA", (banner_width, banner_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        # Rounded background, then split with a flat seam between halves
        draw.rounded_rectangle(
            (0, 0, banner_width, banner_height),
            radius=corner_radius,
            fill=white_rgba,
        )
        draw.rounded_rectangle(
            (0, 0, banner_width, half_height),
            radius=corner_radius,
            fill=color_rgba,
        )
        draw.rectangle(
            (0, half_height - corner_radius, banner_width, half_height),
            fill=color_rgba,
        )

        text_padding = 30

        __draw_wrapped_text(
            draw=draw,
            text=title,
            font=title_font,
            box=(text_padding, 0, banner_width - text_padding, half_height),
            color=white_rgba,
            max_lines=2,
        )

        __draw_wrapped_text(
            draw=draw,
            text=subtitle,
            font=subtitle_font,
            box=(text_padding, half_height, banner_width - text_padding, banner_height),
            color=color_rgba,
            max_lines=2,
        )

        canvas.save(output_path, "PNG")
        __logger.info("Title banner PNG saved to %s", output_path)
        return True

    except ValueError as e:
        __logger.error("Invalid color value: %s", e)
        return False

    except FileNotFoundError as e:
        __logger.error("Font file not found: %s", e)
        return False

    except OSError as e:
        __logger.error("Failed to write PNG file: %s", e)
        return False

    except Exception as e:
        __logger.error("Unexpected error generating title banner: %s", e)
        return False


# =========================
#       CREATE VIDEO
# =========================

# Output resolution targets vertical 9:16
__OUTPUT_WIDTH = 1080
__OUTPUT_HEIGHT = 1920

def compose_vertical_video(video_path: str, credit_png_path: str, 
                                       logo_png_path: str, banner_png_path: str, output_path: str,
                                        blur_strength: int = 20, credit_right_margin: int = 10, logo_bottom_margin: int = 80, 
                                        banner_x: int = 50, banner_y: int = 1240, banner_appear_at: float = 0.5, 
                                        banner_visible_duration: float = 4.5, animation_duration: float = 0.5) -> bool:
    """
    Compose a vertical 9:16 video with a blurred background, side credit, brand logo,
    and an animated title banner that slides in from below with a fade, stays visible,
    then slides back out.

    Slide animations use cubic easing for a polished motion: ease-out on entry
    (decelerating arrival) and ease-in on exit (accelerating departure).

    :param video_path: Path to the input MP4 file.
    :param credit_png_path: Path to the vertical credit PNG (right side).
    :param logo_png_path: Path to the brand logo PNG (bottom centered).
    :param banner_png_path: Path to the title banner PNG (animated).
    :param output_path: Path to the output MP4 file.
    :param blur_strength: Gaussian blur sigma for the background. Defaults to 20.
    :param credit_right_margin: Pixels from the right edge for the credit. Defaults to 10.
    :param logo_bottom_margin: Pixels from the bottom edge for the logo. Defaults to 80.
    :param banner_x: Horizontal position of the banner in pixels from the left edge. Defaults to 50.
    :param banner_y: Final vertical position of the banner in pixels. Defaults to 1340.
    :param banner_appear_at: Time in seconds when the banner starts appearing. Defaults to 0.5.
    :param banner_visible_duration: Time the banner stays fully visible. Defaults to 4.5.
    :param animation_duration: Duration of slide+fade transitions in seconds. Defaults to 0.5.
    :return: True if the composition succeeded, False otherwise.
    """
    bg_width = __OUTPUT_WIDTH + 200
    bg_height = __OUTPUT_HEIGHT + 200

    t_enter_start = banner_appear_at
    t_enter_end = banner_appear_at + animation_duration
    t_exit_start = t_enter_end + banner_visible_duration
    t_exit_end = t_exit_start + animation_duration

    y_offscreen = __OUTPUT_HEIGHT
    y_final = banner_y

    # Linear progress during each animation segment, clamped to [0, 1]
    progress_in = f"((t-{t_enter_start})/{animation_duration})"
    progress_out = f"((t-{t_exit_start})/{animation_duration})"

    # Ease-out cubic for entry: 1 - (1 - p)^3 — fast start, gentle landing
    eased_in = f"(1-pow(1-{progress_in},3))"

    # Ease-in cubic for exit: p^3 — gentle start, fast departure
    eased_out = f"pow({progress_out},3)"

    # Interpolation using the eased progress instead of a linear one
    y_during_entry = f"({y_offscreen}+({y_final}-{y_offscreen})*{eased_in})"
    y_during_exit = f"({y_final}+({y_offscreen}-{y_final})*{eased_out})"

    y_expression = (
        f"if(lt(t,{t_enter_start}),{y_offscreen},"
        f"if(lt(t,{t_enter_end}),{y_during_entry},"
        f"if(lt(t,{t_exit_start}),{y_final},"
        f"if(lt(t,{t_exit_end}),{y_during_exit},"
        f"{y_offscreen}))))"
    )

    video_filter = (
        f"[0:v]split=2[bg][fg];"
        f"[bg]scale={bg_width}:{bg_height}:force_original_aspect_ratio=increase,"
        f"crop={bg_width}:{bg_height},gblur=sigma={blur_strength},"
        f"crop={__OUTPUT_WIDTH}:{__OUTPUT_HEIGHT}:(iw-{__OUTPUT_WIDTH})/2:(ih-{__OUTPUT_HEIGHT})/2[bg_blurred];"
        f"[fg]scale={__OUTPUT_WIDTH}:{__OUTPUT_HEIGHT}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad=ceil(iw/2)*2:ceil(ih/2)*2[fg_scaled];"
        f"[bg_blurred][fg_scaled]overlay=(W-w)/2:(H-h)/2[base];"
        f"[base][1:v]overlay=W-w-{credit_right_margin}:(H-h)/2[with_credit];"
        f"[with_credit][2:v]overlay=(W-w)/2:H-h-{logo_bottom_margin}[with_logo];"
        f"[3:v]format=yuva420p,"
        f"fade=t=in:st={t_enter_start}:d={animation_duration}:alpha=1,"
        f"fade=t=out:st={t_exit_start}:d={animation_duration}:alpha=1[banner_faded];"
        f"[with_logo][banner_faded]overlay=x={banner_x}:y='{y_expression}':eval=frame,format=yuv420p"
    )

    command = [
        "ffmpeg",
        "-i", video_path,
        "-i", credit_png_path,
        "-i", logo_png_path,
        "-loop", "1", "-framerate", "30",
        "-i", banner_png_path,
        "-filter_complex", video_filter,
        "-c:a", "copy",
        "-shortest",
        "-y",
        output_path,
    ]

    try:
        __logger.info("Composing vertical video with eased banner animation")
        subprocess.run(command, check=True, capture_output=True, text=True)
        __logger.info("Vertical composition with banner completed: %s", output_path)
        return True

    except subprocess.CalledProcessError as e:
        __logger.error("FFmpeg failed with code %s: %s", e.returncode, e.stderr)
        return False

    except FileNotFoundError as e:
        __logger.error("FFmpeg binary not found: %s", e)
        return False

    except Exception as e:
        __logger.error("Unexpected error during composition with banner: %s", e)
        return False








