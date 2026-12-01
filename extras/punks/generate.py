#!/usr/bin/env python3
"""Original deterministic 16x16 portraits; no wallet, network or minting."""
import argparse, hashlib, json, random, struct, collections
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
VERSION='an0-punks-2'
QUOTAS={'Alien':2,'Singe':4,'Zombie':6}
KINDS=[('Humain',116),('Zombie',6),('Singe',4),('Alien',2)]
HAIRS=[('Court',20),('Crete',18),('Chauve',12),('Houppe',12),('Long',12),('Casquette',16),('Bonnet',10)]
EYES=[('Naturels',48),('Solaires',25),('Visiere',15),('Monocle',12)]
DETAILS=[('Aucun',55),('Barbe',18),('Boucle',20),('Masque',7)]
BG=['#293a41','#34415a','#3e3549','#33483e','#4b3f36','#3b4145']
SKINS={'Humain':[('#c58961','#e6b187'),('#714c39','#aa7655'),('#9f6650','#d49778')],'Zombie':[('#577b56','#93b36d')],'Singe':[('#533c2c','#8b6849')],'Alien':[('#518d94','#98d5bd')]}
HAIR_COLORS=[('#232126','#44414c'),('#4a2f26','#805437'),('#5d6b36','#b8cf75'),('#316c54','#71dba2'),('#603b69','#b16dc0'),('#7c663c','#e0be78')]
SHIRTS=[('#1d242b','#3d4857'),('#493336','#785352'),('#283e3c','#4d7268'),('#3c344b','#69617e')]
def pick(r, options):return r.choices([x[0] for x in options],weights=[x[1] for x in options],k=1)[0]
def portrait(r,forced_kind=None):
 kind=forced_kind or pick(r,KINDS); hair=pick(r,HAIRS);eyes=pick(r,EYES);detail=pick(r,DETAILS)
 # Explicit compatibility: a face mask never hides a generated beard.
 if kind=='Singe' and detail in ('Masque','Barbe'):detail='Aucun'
 bg=r.choice(BG);skin,light=r.choice(SKINS[kind]);hc,hl=r.choice(HAIR_COLORS);shirt,sl=r.choice(SHIRTS)
 palette=[bg,'#141b22',skin,light,hc,hl,shirt,sl,'#d8e5d8','#78ded0','#c5a565','#744e48','#3b535a','#e0867a','#eef3df','#536877']
 im=Image.new('P',(16,16),0);im.putpalette([int(c[j:j+2],16) for c in palette for j in (1,3,5)]+[0]*(768-48));d=ImageDraw.Draw(im)
 # Shoulders, collar and neck, then a right-facing silhouette.
 d.rectangle((3,14,13,15),fill=1);d.rectangle((4,14,12,15),fill=6);d.rectangle((6,12,9,14),fill=2);d.rectangle((7,12,9,13),fill=3)
 d.line((4,14,6,15),fill=7);d.line((11,14,10,15),fill=7);d.point((7,15),fill=1);d.point((9,15),fill=1)
 d.rectangle((5,4,10,11),fill=1);d.rectangle((6,3,9,3),fill=1);d.rectangle((6,4,10,11),fill=3);d.rectangle((5,5,6,10),fill=2)
 d.rectangle((10,6,11,10),fill=3);d.point((12,8),fill=3);d.line((8,12,10,12),fill=1);d.line((8,11,10,11),fill=2)
 d.rectangle((4,7,5,9),fill=2);d.point((4,8),fill=3);d.point((10,10),fill=11)
 if hair=='Court':
  d.rectangle((5,3,10,4),fill=4);d.rectangle((5,4,6,6),fill=4);d.line((6,3,9,3),fill=5);d.point((10,5),fill=4)
 elif hair=='Crete':
  d.line((6,3,10,3),fill=4);d.rectangle((7,1,8,3),fill=5);d.point((9,2),fill=5);d.point((6,2),fill=4)
 elif hair=='Houppe':
  d.rectangle((5,3,10,4),fill=4);d.rectangle((7,2,10,3),fill=5);d.point((11,2),fill=5);d.rectangle((5,4,6,6),fill=4)
 elif hair=='Long':
  d.rectangle((4,4,5,11),fill=4);d.rectangle((5,3,10,4),fill=4);d.line((5,4,5,10),fill=5);d.point((10,5),fill=4)
 elif hair=='Casquette':
  d.rectangle((5,3,10,5),fill=4);d.line((6,3,9,3),fill=5);d.line((6,5,12,5),fill=1);d.point((9,4),fill=8)
 elif hair=='Bonnet':
  d.rectangle((5,3,10,5),fill=4);d.line((6,2,9,2),fill=4);d.line((5,5,10,5),fill=5);d.point((8,3),fill=8)
 if eyes=='Naturels':d.point((9,7),fill=1);d.point((11,7),fill=1)
 elif eyes=='Solaires':
  d.line((5,7,11,7),fill=1);d.rectangle((8,7,9,8),fill=1);d.rectangle((11,7,11,8),fill=1);d.point((8,7),fill=12)
 elif eyes=='Visiere':
  d.rectangle((7,7,11,8),fill=1);d.line((8,7,11,7),fill=9);d.point((10,8),fill=12)
 elif eyes=='Monocle':
  d.rectangle((8,6,10,8),fill=10);d.point((9,7),fill=1);d.point((11,7),fill=1);d.point((8,9),fill=10)
 if detail=='Barbe':d.line((7,10,7,11),fill=4);d.line((8,11,10,11),fill=4)
 elif detail=='Boucle':d.point((4,10),fill=10)
 elif detail=='Masque':d.rectangle((8,9,11,10),fill=8);d.point((7,9),fill=12)
 if kind=='Singe':
  # Rounded ear and protruding light muzzle distinguish apes from humans.
  d.rectangle((3,7,5,9),fill=2);d.point((4,8),fill=3)
  d.rectangle((8,9,12,10),fill=2);d.line((9,11,11,11),fill=2)
  d.line((10,10,12,10),fill=1);d.point((11,9),fill=1)
  if detail=='Boucle':d.point((3,10),fill=10)
 traits={'Type':kind,'Coiffure':hair,'Yeux':eyes,'Detail':detail,'Fond':bg,'Cheveux':hl,'Peau':light,'Veste':sl}
 return im,palette,traits

def encode(im,palette):
 pixels=list(im.getdata());assert im.size==(16,16) and max(pixels)<16
 body=b'AN0I'+bytes([1,16,16,16])+bytes(int(c[j:j+2],16) for c in palette for j in (1,3,5))+bytes((pixels[i]<<4)|pixels[i+1] for i in range(0,256,2))
 assert len(body)==184
 return body

def decode(body):
 assert len(body)==184 and body[:8]==b'AN0I'+bytes([1,16,16,16])
 im=Image.new('P',(16,16));im.putpalette(list(body[8:56])+[0]*720);im.putdata([v for b in body[56:] for v in (b>>4,b&15)])
 return im

def generate(count,seed,out):
 out=Path(out)
 if (out/'manifest.json').exists():raise SystemExit('Output already exists; use a new --out folder.')
 (out/'native').mkdir(parents=True,exist_ok=True);(out/'preview').mkdir(exist_ok=True);(out/'payload').mkdir(exist_ok=True);(out/'metadata').mkdir(exist_ok=True)
 r=random.Random(int.from_bytes(hashlib.sha256((VERSION+':'+seed).encode()).digest(),'big'));seen=set();items=[];attempts=0
 if count<sum(QUOTAS.values()):raise ValueError('Count must be at least 12 for the fixed quotas.')
 schedule=['Humain']*(count-sum(QUOTAS.values()))+[kind for kind,n in QUOTAS.items() for _ in range(n)]
 r.shuffle(schedule)
 while len(items)<count:
  attempts+=1
  if attempts>count*1000:raise RuntimeError('Too many duplicate candidates; reduce count.')
  im,palette,traits=portrait(r,schedule[len(items)]);digest=hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
  if digest in seen:continue
  seen.add(digest);idx=len(items)+1;name=f'an0-punk-{idx:04d}';blob=encode(im,palette)
  assert decode(blob).convert('RGB').tobytes()==im.convert('RGB').tobytes()
  im.save(out/'native'/f'{name}.png',optimize=True);im.resize((512,512),Image.Resampling.NEAREST).save(out/'preview'/f'{name}.png');(out/'payload'/f'{name}.an0i').write_bytes(blob)
  meta={'name':f'ANzero Punk #{idx:04d}','edition':idx,'generator_version':VERSION,'seed':seed,'attributes':[{'trait_type':k,'value':v} for k,v in traits.items()],'pixel_sha256':digest,'payload_sha256':hashlib.sha256(blob).hexdigest(),'width':16,'height':16,'palette_entries':16,'used_colors':len(im.getcolors()),'payload_bytes':len(blob),'status':'unminted_experimental','image':f'../native/{name}.png'}
  (out/'metadata'/f'{name}.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2));items.append(meta)
 manifest={'name':'ANzero Punks — prototype original','version':VERSION,'seed':seed,'count':count,'type_quotas':dict(collections.Counter(dict((t['trait_type'],t['value']) for t in x['attributes'])['Type'] for x in items)),'minted':False,'items':items}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
 cols=8;rows=(count+cols-1)//cols;cell=148;sheet=Image.new('RGB',(cols*cell+64,rows*174+130),'#10191e');d=ImageDraw.Draw(sheet)
 fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
 try:titlefont=ImageFont.truetype(fontpath,27);font=ImageFont.truetype(fontpath,12)
 except OSError:titlefont=font=ImageFont.load_default()
 d.text((32,22),'ANZERO PUNKS  /  FIRST GENERATION',fill='#a4efd4',font=titlefont);d.text((32,65),'16 x 16 pixels  |  16 couleurs maximum  |  specimens non inscrits',fill='#9aabb2',font=font)
 for i,item in enumerate(items):
  name=f'an0-punk-{i+1:04d}';im=Image.open(out/'native'/f'{name}.png').convert('RGB').resize((128,128),Image.Resampling.NEAREST);x=32+i%cols*cell;y=108+i//cols*174;sheet.paste(im,(x,y));d.text((x,y+136),f'#{i+1:04d}  '+dict((a['trait_type'],a['value']) for a in item['attributes'])['Type'],fill='#c9d5d8',font=font)
 sheet.save(out/'contact-sheet.png');print(json.dumps({'count':count,'unique_pixels':len(seen),'payload_bytes':184,'max_colors':max(x['used_colors'] for x in items),'attempts':attempts}))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--count',type=int,default=128);p.add_argument('--seed',default='ANzero-Punks-Genesis-002');p.add_argument('--out',default='collection');a=p.parse_args()
 if not 12<=a.count<=10000:p.error('count must be between 12 and 10000')
 generate(a.count,a.seed,a.out)
