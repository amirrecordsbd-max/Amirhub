import io
import zipfile
from pathlib import Path

import cairosvg
from PIL import Image
import streamlit as st

st.set_page_config(page_title="SVG → JPG Batch Converter", page_icon="🖼️", layout="wide")
st.title("SVG to JPG Batch Converter")
st.caption("Fast batch conversion with retro pixel scaling, dimension lock/unlock, and ZIP download.")


def render_svg_to_image(svg_bytes: bytes, width: int | None, height: int | None) -> Image.Image:
    """Render SVG bytes to a PIL image with optional target dimensions."""
    png_bytes = cairosvg.svg2png(
        bytestring=svg_bytes,
        output_width=width,
        output_height=height,
    )
    return Image.open(io.BytesIO(png_bytes)).convert("RGB")


def to_jpg_bytes(image: Image.Image, quality: int) -> bytes:
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


@st.cache_data(show_spinner=False)
def convert_svg(svg_bytes: bytes, width: int | None, height: int | None, quality: int, retro_pixel: bool) -> tuple[bytes, tuple[int, int]]:
    """Cached conversion for faster repeated runs with unchanged settings/files."""
    img = render_svg_to_image(svg_bytes, width, height)

    if retro_pixel and (width is not None or height is not None):
        # Ensure hard pixel edges when custom sizing is requested.
        target_w, target_h = img.size
        img = img.resize((target_w, target_h), resample=Image.Resampling.NEAREST)

    return to_jpg_bytes(img, quality), img.size


with st.sidebar:
    st.header("Output Settings")
    quality = st.slider("JPEG Quality", min_value=40, max_value=100, value=92)
    retro_pixel = st.toggle("Retro Pixel Mode (NEAREST)", value=True)

    lock_dimensions = st.toggle("🔒 Lock dimensions to original", value=True)
    custom_width = None
    custom_height = None
    if not lock_dimensions:
        custom_width = st.number_input("Width (px)", min_value=1, max_value=16384, value=512, step=1)
        custom_height = st.number_input("Height (px)", min_value=1, max_value=16384, value=512, step=1)

uploaded = st.file_uploader("Upload SVG files", type=["svg"], accept_multiple_files=True)

if uploaded:
    st.success(f"Loaded {len(uploaded)} SVG file(s).")

    if st.button("⚡ Convert Batch", type="primary"):
        results: list[tuple[str, bytes, tuple[int, int]]] = []
        progress = st.progress(0.0, text="Converting...")

        target_w = None if lock_dimensions else int(custom_width)
        target_h = None if lock_dimensions else int(custom_height)

        for idx, file in enumerate(uploaded):
            svg_data = file.read()
            jpg_bytes, out_size = convert_svg(
                svg_bytes=svg_data,
                width=target_w,
                height=target_h,
                quality=quality,
                retro_pixel=retro_pixel,
            )

            out_name = f"{Path(file.name).stem}.jpg"
            results.append((out_name, jpg_bytes, out_size))
            progress.progress((idx + 1) / len(uploaded), text=f"Converted {idx + 1}/{len(uploaded)}")

        progress.empty()
        st.success(f"Done. Converted {len(results)} file(s).")

        st.subheader("Download JPG files")
        cols = st.columns(3)
        for i, (name, data, size) in enumerate(results):
            with cols[i % 3]:
                st.write(f"**{name}**")
                st.caption(f"Size: {size[0]}×{size[1]} px")
                st.download_button(
                    label=f"Download {name}",
                    data=data,
                    file_name=name,
                    mime="image/jpeg",
                    key=f"dl_{name}_{i}",
                )

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, data, _ in results:
                zf.writestr(name, data)

        st.download_button(
            label="📦 Download All as ZIP",
            data=zip_buffer.getvalue(),
            file_name="converted_jpgs.zip",
            mime="application/zip",
            type="secondary",
        )
else:
    st.info("Upload one or more SVG files to start batch conversion.")
