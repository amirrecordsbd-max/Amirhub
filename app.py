import io
import zipfile
from pathlib import Path

import streamlit as st
from PIL import Image
import cairosvg


st.set_page_config(page_title="SVG → JPG Batch Converter", page_icon="🖼️", layout="wide")
st.title("SVG to JPG Batch Converter")
st.caption("Fast batch conversion with retro pixel scaling, dimension lock/unlock, and ZIP download.")


def svg_to_jpg_bytes(svg_bytes: bytes, width: int | None, height: int | None, quality: int, retro_pixel: bool) -> bytes:
    png_bytes = cairosvg.svg2png(
        bytestring=svg_bytes,
        output_width=width,
        output_height=height,
    )
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")

    if retro_pixel:
        # Preserve hard pixel edges for retro art by avoiding smoothing.
        img = img.resize(img.size, resample=Image.Resampling.NEAREST)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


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

uploaded = st.file_uploader(
    "Upload SVG files",
    type=["svg"],
    accept_multiple_files=True,
)

if uploaded:
    st.success(f"Loaded {len(uploaded)} SVG file(s).")

    if st.button("⚡ Convert Batch", type="primary"):
        results: list[tuple[str, bytes, tuple[int, int]]] = []

        progress = st.progress(0.0, text="Converting...")
        for idx, file in enumerate(uploaded):
            svg_data = file.read()

            # Probe original dimensions first.
            probe_png = cairosvg.svg2png(bytestring=svg_data)
            probe_img = Image.open(io.BytesIO(probe_png))
            original_size = probe_img.size

            target_w = None if lock_dimensions else int(custom_width)
            target_h = None if lock_dimensions else int(custom_height)

            jpg_bytes = svg_to_jpg_bytes(
                svg_data,
                target_w,
                target_h,
                quality=quality,
                retro_pixel=retro_pixel,
            )

            stem = Path(file.name).stem
            out_name = f"{stem}.jpg"
            out_size = original_size if lock_dimensions else (int(custom_width), int(custom_height))
            results.append((out_name, jpg_bytes, out_size))

            progress.progress((idx + 1) / len(uploaded), text=f"Converted {idx + 1}/{len(uploaded)}")

        progress.empty()
        st.success(f"Done. Converted {len(results)} file(s).")

        # Per-file downloads.
        st.subheader("Download JPG files")
        cols = st.columns(3)
        for i, (name, data, size) in enumerate(results):
            with cols[i % 3]:
                st.write(f"**{name}**  ")
                st.caption(f"Size: {size[0]}×{size[1]} px")
                st.download_button(
                    label=f"Download {name}",
                    data=data,
                    file_name=name,
                    mime="image/jpeg",
                    key=f"dl_{name}_{i}",
                )

        # ZIP download button.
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
