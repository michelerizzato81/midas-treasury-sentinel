"""Render demo-video frames from the tested synthetic browser screenshots."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import textwrap
P=Path(__file__).resolve().parent
W,H=1920,1080
BG="#0d1724"; WHITE="#e8eff7"; MUTED="#a7bacd"; TEAL="#56c7ad"; AMBER="#f1bc72"
def font(size,bold=False): return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
def text(d,x,y,s,size=32,fill=WHITE,bold=False): d.text((x,y),s,font=font(size,bold),fill=fill)
def lines(d,x,y,s,limit=28,size=29,fill=MUTED):
    for line in textwrap.wrap(s,width=limit):
        text(d,x,y,line,size,fill); y+=int(size*1.5)
    return y
def base(kicker):
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,10),fill=TEAL)
    text(d,70,44,"MIDAS / LONG TAIL AI AGENTS",25,TEAL,True)
    text(d,70,94,kicker,40,WHITE,True)
    d.line((70,164,1850,164),fill="#35485f",width=2)
    return im,d
def footer(d,n):
    d.line((70,994,1850,994),fill="#35485f",width=2)
    text(d,70,1014,"Treasury Sentinel v0.3  •  Synthetic demo; real Solana RPC adapter verified",21,MUTED)
    text(d,1780,1014,f"{n:02}/05",21,MUTED)
im,d=base("Observe. Validate. Explain.")
text(d,70,237,"Treasury Sentinel",94,WHITE,True)
text(d,75,365,"Read-only multi-asset monitoring for Solana protocol operators",35,MUTED)
for i,(title,desc) in enumerate([("01  Observe","Finalized account evidence and mint-specific price adapters"),("02  Validate","Complete valuation or explicit missing-data state"),("03  Explain","Balance effects, price effects, runway and policy events")]):
    x=75+i*600
    d.rounded_rectangle((x,505,x+560,790),radius=18,fill="#172536",outline="#34495e",width=2)
    text(d,x+26,543,title,37,TEAL,True)
    lines(d,x+26,625,desc,27,30)
text(d,75,866,"No custody. No signing. No transfers.",36,WHITE,True);footer(d,1);im.save(P/"frame-0.png")
stages=[
("Baseline",0,"BASELINE", "A complete synthetic observation becomes the comparison anchor.", ["SOL + classic SPL positions", "Configured monthly expense", "Allocation and runway"], TEAL),
("Policy breach",1,"INVESTIGATE","The simulated USDC reserve falls. Price and balance effects remain distinct.",["22,700 USD configured value","4.5 months indicative runway","60-second next observation"],AMBER),
("Incomplete evidence",2,"BACKOFF","The USDC price is missing. The agent suppresses the complete valuation.",["No assumed 1 USD price","No false zero valuation","Last complete anchor retained"],AMBER)]
for k,(title,step,decision,desc,points,color) in enumerate(stages,1):
    im,d=base(title)
    scr=Image.open(P.parent/"screenshots"/f"step-{step}.png").convert("RGB")
    # crop only browser scrollbar; preserve the synthetic-data label and UI.
    scr=scr.crop((0,0,1423,1180))
    scr.thumbnail((1150,804),Image.Resampling.LANCZOS)
    im.paste(scr,(70,185))
    x=1120
    text(d,x,207,decision,51,color,True)
    y=lines(d,x,302,desc,33,32,WHITE)+45
    for point in points:
        d.ellipse((x,y+12,x+11,y+23),fill=color)
        y=lines(d,x+30,y,point,33,28,MUTED)+23
    footer(d,k+1);im.save(P/f"frame-{k}.png")
im,d=base("Evidence, not fabricated certainty")
text(d,70,227,"79 / 79",95,TEAL,True)
text(d,75,350,"Automated tests passed",36,WHITE,True)
text(d,1010,227,"2 / 2",95,TEAL,True)
text(d,1015,350,"Public Solana accounts observed",34,WHITE,True)
d.rounded_rectangle((75,460,1845,865),radius=18,fill="#172536",outline="#34495e",width=2)
text(d,108,500,"Reproducible candidate",38,WHITE,True)
for i,s in enumerate(["Python standard-library engine, offline demo, test suite and source references.","Live Solana RPC adapter: finalized slot 478277110.","CoinGecko live integration: not yet verified in this release.","Optional local model router: mocked tests, real model not yet tested."]):
    text(d,108,585+i*62,s,29,TEAL if i==1 else MUTED)
footer(d,5);im.save(P/"frame-4.png")
