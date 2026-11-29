import sys
"""Draws docs/images/logo.png:  python make_logo.py docs/images/logo.png  (needs Pillow + Inter font)"""
from PIL import Image, ImageDraw, ImageFont
S=4; N=256
img=Image.new("RGBA",(N*S,N*S),(0,0,0,0)); d=ImageDraw.Draw(img)
def P(*v): return [int(x*S) for x in v]
teal="#0F766E"; teal2="#14B8A6"; white="#FFFFFF"; orange="#EA580C"; red="#DC2626"
d.rounded_rectangle(P(8,8,248,248),radius=56*S,fill=teal)
# server / device body
d.rounded_rectangle(P(48,58,208,190),radius=18*S,fill="#0B5B55")
# documents stack
for i,(dx,dy) in enumerate([(14,-10),(7,-5),(0,0)]):
    x0,y0=72+dx,80+dy
    d.rounded_rectangle(P(x0,y0,x0+72,y0+92),radius=8*S,fill=white if i==2 else "#CCFBF1")
for k in range(4):
    d.rounded_rectangle(P(84,100+k*14,132-(k%2)*14,106+k*14),radius=3*S,fill="#99F6E4")
# magnifier
d.ellipse(P(118,112,178,172),outline=white,width=10*S,fill="#0B5B55")
d.ellipse(P(130,124,166,160),fill=teal2)
d.line(P(170,166,196,192),fill=white,width=13*S)
# cable from bottom
d.line(P(128,190,128,232),fill=orange,width=9*S)
d.ellipse(P(118,224,138,244),fill=orange)
# no-internet badge: crossed Wi-Fi
d.ellipse(P(172,26,236,90),fill=white)
cx,cy=204,72
for r,w in ((26,5),(17,5),(8,5)):
    d.arc(P(cx-r,cy-r,cx+r,cy+r),start=225,end=315,fill=red,width=w*S)
d.ellipse(P(cx-3.5,cy-3.5,cx+3.5,cy+3.5),fill=red)
d.line(P(182,84,226,36),fill=white,width=9*S)
d.line(P(182,84,226,36),fill=red,width=5*S)
img=img.resize((N,N),Image.LANCZOS); img.save(sys.argv[1] if len(sys.argv) > 1 else "logo.png")
print("ok")
