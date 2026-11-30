#!/usr/bin/env bash
# Rebuilds assets/abyss.avif and assets/abyss.png from refs/*.png.
#   PCK=path/to/pck ./build.sh
# Needs Python with torch + transformers (Depth Anything V2) and ffmpeg with libaom-av1.
set -euo pipefail
cd "$(dirname "$0")"
: "${PCK:?set PCK to the pointcloud-kernel pck binary}"

python prep.py
python gen.py
rm -rf frames && mkdir frames
# 58.5 s loop at 24 fps; frame i shows time (i + 1) / 24, so the last frame is t = T = t0.
"$PCK" render profile.toml --sequence frames --frames 1404 --dt 0.041666667 --priority normal
# 10-bit bt709 limited range with the bt709 matrix, lifted by 80/65535: the page background
# #0d1117 then encodes to YUV (123, 524, 504), which Chrome decodes to exactly (13, 17, 23).
# Without the lift (Y = 121) it decodes to (13, 17, 22). The frames are already 900 px with
# 2x2 dither cells, which line up with the 4:2:0 chroma blocks; 16 fps keeps the dithered
# loop under 10 MB (936 frames, still 58.5 s).
ffmpeg -hide_banner -loglevel error -y -framerate 24 -i frames/frame_%05d.png \
  -vf "fps=16,format=rgb48le,lutrgb=r=val+80:g=val+80:b=val+80,scale=900:506:flags=neighbor+accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,format=yuv420p10le,setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709" \
  -c:v libaom-av1 -crf 44 -b:v 0 -cpu-used 5 -row-mt 1 -tiles 2x2 -g 240 -loop 0 ../assets/abyss.avif
# Reduced-motion still: the scale mark mid-hold (t = 2.5 s).
cp frames/frame_00059.png ../assets/abyss.png
