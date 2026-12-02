import random, json, math
from PIL import Image, ImageDraw, ImageFilter, ImageFont
random.seed(7)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def scene(i, bibs, hue):
    W, H = 1600, 1067
    im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
    sky = [(40+hue, 120+hue//3, 190), (250, 190-hue//2, 120)] if i % 3 == 0 else [(90, 160, 220), (215, 235, 245)]
    for y in range(H):
        t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(sky[0][k]*(1-t)+sky[1][k]*t) for k in range(3)))
    for k, col in enumerate([(70, 95, 110), (55, 85, 70), (40, 70, 50)]):
        base = 430 + k*120; pts = [(0, H)]
        for x in range(0, W+80, 80): pts.append((x, base - random.randint(0, 220-k*50)))
        pts.append((W, H)); d.polygon(pts, fill=col)
    d.polygon([(560, H), (1040, H), (860, 640), (760, 640)], fill=(150, 120, 90))   # sentier
    for j, b in enumerate(bibs):   # coureurs stylisés, dossard lisible
        cx = 640 + j*300 + random.randint(-40, 40); s = 1.0 - j*.18; top = int(470 + j*40)
        sh = random.choice([(220, 60, 80), (40, 140, 200), (250, 200, 40), (60, 170, 110)])
        d.ellipse([cx-28*s, top, cx+28*s, top+56*s], fill=(120, 80, 60))
        d.rounded_rectangle([cx-62*s, top+60*s, cx+62*s, top+250*s], 26*s, fill=sh)
        d.line([(cx-40*s, top+250*s), (cx-80*s, top+420*s)], fill=(30, 30, 30), width=int(34*s))
        d.line([(cx+40*s, top+250*s), (cx+70*s, top+400*s)], fill=(30, 30, 30), width=int(34*s))
        d.rectangle([cx-44*s, top+120*s, cx+44*s, top+190*s], fill=(250, 250, 250), outline=(20, 20, 20), width=3)
        f = ImageFont.truetype(F, int(44*s)); d.text((cx, top+156*s), str(b), font=f, fill=(15, 15, 15), anchor="mm")
    im = im.filter(ImageFilter.GaussianBlur(.6))
    d = ImageDraw.Draw(im); d.text((W-24, H-24), "PHOTO DE DÉMONSTRATION", font=ImageFont.truetype(F, 28), fill=(255, 255, 255), anchor="rd")
    return im
PH = [{"id": "p1", "nom": "Photographe Démo 1", "ig": "https://www.instagram.com/", "km": 4.2, "lieu": "Montée de Villèle"},
      {"id": "p2", "nom": "Photographe Démo 2", "fb": "https://www.facebook.com/", "km": 12.8, "lieu": "Crête"},
      {"id": "p3", "nom": "Photographe Démo 3", "site": "https://example.org/", "km": 24.6, "lieu": "Arrivée"}]
photos = []
for i in range(27):
    ph = PH[i % 3]; n = random.choice([1, 1, 2]); bibs = random.sample([12, 87, 154, 203, 318, 412, 1254, 1301, 77, 640], n)
    im = scene(i, bibs, random.randint(0, 40)); f = f"demo-{i:02d}"
    im.save(f"site/photos/demo/{f}.webp", quality=80); im.resize((600, 400)).save(f"site/photos/demo/{f}_s.webp", quality=72)
    h0 = {"p1": 6*60+50, "p2": 7*60+40, "p3": 8*60+50}[ph["id"]]; m = h0 + i*4 + random.randint(0, 20)
    photos.append({"f": f, "ph": ph["id"], "t": f"{m//60:02d}:{m%60:02d}", "dos": bibs, "w": 1600, "h": 1067})
photos.sort(key=lambda p: p["t"])
json.dump({"course": {"id": "trail-villele-2026-11", "nom": "Trail de Villèle", "date": "2026-11-29", "commune": "Saint-Paul"}, "photographes": PH, "photos": photos},
          open("site/photos/demo/trail-villele-2026-11.json", "w"), ensure_ascii=False)
print(len(photos))
