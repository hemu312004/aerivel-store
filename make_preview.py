"""Static design-preview mockup using the project's actual original vector images.
Not a screenshot. Requires Pillow; render the SVG assets to PNG with Inkscape first."""
from pathlib import Path
import argparse
from PIL import Image,ImageDraw,ImageFont,ImageOps
from catalogue import PRODUCTS
ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--rendered-assets",type=Path,default=ROOT/"preview-assets")
parser.add_argument("--output",type=Path,default=ROOT/"design_preview.png")
args=parser.parse_args();ASSETS=args.rendered_assets
W,H=1500,1680
im=Image.new("RGB",(W,H),"#f7f5ee");d=ImageDraw.Draw(im)
ink,green,soft,line,cream="#1a2925","#203d34","#61736a","#dfe3d9","#f7f5ee"
fontroot="/usr/share/fonts/truetype/dejavu"
def font(size,bold=False,serif=False):
 name="DejaVuSerif" if serif else "DejaVuSans"
 return ImageFont.truetype(f"{fontroot}/{name}{'-Bold' if bold else ''}.ttf",size)
def text(x,y,s,size=14,fill=ink,bold=False,serif=False,anchor=None):
 d.text((x,y),s,font=font(size,bold,serif),fill=fill,anchor=anchor)
def rounded(x,y,w,h,fill,outline=None,r=5):
 d.rounded_rectangle((x,y,x+w,y+h),radius=r,fill=fill,outline=outline,width=1)
def image(name,x,y,w,h):
 with Image.open(ASSETS/(name+".png")) as pic:
  fitted=ImageOps.fit(pic.convert("RGB"),(w,h),Image.Resampling.LANCZOS)
  im.paste(fitted,(x,y))
d.rectangle((0,0,W,32),fill="#173b30");text(W//2,17,"PORTFOLIO STOREFRONT / Fictional products · Simulated orders only · No real payments or shipping",12,"#ffffff",True,False,"mm")
text(38,51,"A E R I V E L .",25,green,True);text(40,81,"S T U D I O",9,green,True)
for i,label in enumerate(["Shop all","Living","Workspace","Travel","Ritual"]):text(486+i*119,71,label,14,green if i==0 else soft,i==0,False,"mm")
text(1262,71,"Account   ♡ 0",13,green,True,False,"mm");rounded(1371,51,91,39,green);text(1416,70,"Bag  0",13,"white",True,False,"mm")
x=38;hero_y=110;hw=1424;hh=496;left=690
d.rectangle((x,hero_y,x+left,hero_y+hh),fill="#e8eadf")
image("hero",x+left,hero_y,hw-left,hh)
text(x+53,hero_y+63,"OBJECT STUDIES / VOL. 01",11,soft,True)
text(x+48,hero_y+113,"Quiet forms.",62,green,False,True)
text(x+48,hero_y+187,"Everyday moments.",56,green,False,True)
text(x+53,hero_y+279,"Thoughtful fictional objects for the space you live in,",16,soft)
text(x+53,hero_y+304,"the work you create, and the places you go.",16,soft)
rounded(x+53,hero_y+360,252,49,green);text(x+73,hero_y+377,"Explore the collection    ↗",14,"white",True)
text(x+53,hero_y+466,"01 / ORIGINAL IMAGINED OBJECTS",10,soft,True)
for i,label in enumerate(["◈   Original product illustrations","◇   Real persistent wishlist & bag","◎   Fictional checkout · No payment"]):text(265+i*485,635,label,12,soft,True,False,"mm")
d.line((x,657,W-x,657),fill=line)
text(x,687,"THE COLLECTION",11,soft,True);text(x,711,"Objects worth keeping.",44,green,False,True)
text(x,768,"Browse original, thoughtfully illustrated fictional products.",14,soft)
for i,label in enumerate(["All pieces","Living","Workspace","Travel","Ritual"]):
 xx=x+i*134;w=120;rounded(xx,809,w,37,green if i==0 else cream,line if i else green,20);text(xx+w/2,828,label,12,"white" if i==0 else soft,True,False,"mm")
rounded(1155,809,307,37,"#fffef9",line);text(1171,820,"⌕   Search objects…",12,soft)
text(x,871,"20 fictional products",12,soft,True);text(1067,871,"Price: All prices     Sort: Featured     □ In stock",12,soft,True)
cw=344;ch=298
for i,p in enumerate(PRODUCTS[:8]):
 xx=x+(i%4)*360;yy=901+(i//4)*367
 image(p[0],xx,yy,cw,ch);rounded(xx+cw-42,yy+9,32,32,"#fffefa",None,16);text(xx+cw-26,yy+25,"♡",20,green,True,False,"mm")
 rounded(xx+8,yy+ch-25,95,17,"#fffef4",None,3);text(xx+15,yy+ch-22,p[2].upper(),9,soft,True)
 text(xx,yy+ch+11,p[1],14,green,True);text(xx+cw,yy+ch+18,f"${p[3]/100:.2f}",13,green,True,False,"rm")
 text(xx,yy+ch+36,f"In stock · {p[4]} demo units",11,soft);rounded(xx+cw-91,yy+ch+32,90,27,cream,line,4);text(xx+cw-46,yy+ch+46,"Add to bag",10,green,True,False,"mm")
# Last row bottom is just outside canvas; show static preview marker over clean footer.
d.rectangle((0,H-30,W,H),fill="#e8eadf");text(W//2,H-15,"STATIC DESIGN PREVIEW  •  Original rendered product assets  •  Not a browser screenshot",11,soft,True,False,"mm")
im.save(args.output)
