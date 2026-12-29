# Rendering 3D scenes for 16K

Rendering natively beats any enlargement because textures, edges and reflections are real. But 16K has
16 times the pixels of 4K, so time and memory grow roughly as much.

**Practical target:** render at 7680x4320, then run `render16k.py image` for the last 2x. The difference
from native 16K is only visible with your nose to the screen. Render native 16K when it will be cropped
heavily or printed large, and the time is available.

## Before the long render

- Set the camera to 16:9 so nothing is cropped or barred later.
- Test one small region at final resolution. It shows noise, soft textures and time per pixel cheaply.
- Check textures. A 2K texture across a wall that fills the frame is stretched 7x at 16K. Use 4K-8K maps
  or tiling materials for large surfaces near the camera.
- Clean up noise with enough samples and a light denoise. Strong denoising erases fabric and wood grain, and
  the enlargement then has nothing to work from.
- Save 16-bit PNG/TIFF or EXR as the archive, and an 8-bit sRGB PNG for this tool. Avoid JPEG in between.

## Blender (Cycles)

```bash
blender -b scene.blend -P setup.py -f 1
```

```python
# setup.py
import bpy
s = bpy.context.scene
s.render.engine = "CYCLES"
s.render.resolution_x, s.render.resolution_y = 7680, 4320   # or 15360, 8640
s.render.resolution_percentage = 100
s.cycles.use_auto_tile = True      # keeps memory bounded
s.cycles.tile_size = 2048
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.color_depth = "8"
s.render.filepath = "//render_8k_"
```

If it still runs out of memory, render regions with `s.render.use_border`, `s.render.use_crop_to_border`
and `border_min_x` / `border_max_x` / `border_min_y` / `border_max_y` (0 to 1), and join them. Denoise after
joining, since denoising each region separately can leave visible seams.

## SketchUp, V-Ray, Enscape, Lumion, D5, Twinmotion

Export at the largest size the program and graphics card allow; limits differ by version, so check
the export dialog. In SketchUp's 2D export, turn off "Use view size", type the width, and turn on anti-aliasing.
Line thickness is set in pixels, so raise the line scale or edges will look hairline-thin at high resolution.
Choose PNG or TIFF, then enlarge the rest of the way with `render16k.py image`.
