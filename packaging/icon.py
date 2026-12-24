"""Rasterize the application's geometric mark for the Windows shell."""
from PIL import Image,ImageDraw
from pathlib import Path
out=Path(__file__).resolve().parent/'studio.ico'
im=Image.new('RGBA',(640,640))
draw=ImageDraw.Draw(im)
draw.rounded_rectangle([12,12,627,627],radius=166,fill='#b0eed1')
for pts in [[(126,448),(298,167),(384,167),(213,448)],[(311,448),(434,252),(549,448)]]:
    draw.polygon(pts,fill='#152a25')
im.save(out,sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
