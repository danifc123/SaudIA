import sys, glob, os
from PIL import Image
d, out, fps, ncol = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
files = sorted(glob.glob(d+"/f*.png"))
imgs = [Image.open(f).convert("RGB") for f in files]
w, h = imgs[0].size
step = max(1, len(imgs)//12)
sample = imgs[::step]
mont = Image.new("RGB", (w, h*len(sample)))
for i, im in enumerate(sample): mont.paste(im, (0, i*h))
pal = mont.quantize(colors=ncol, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
frames = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in imgs]
frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000/fps), loop=0, optimize=False, disposal=1)
print(out, len(frames), "frames", os.path.getsize(out)//1024, "KB")
