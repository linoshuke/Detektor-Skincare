from __future__ import annotations
import csv, random
random.seed(7)

def load_existing():
    # handle possible BOM
    with open('eval/golden_intents.csv', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

rows = load_existing()
extra = [
    ("wardah sunscreen apa sudah halal bpjph", "check_product|check_halal"),
    ("emina sun protection spf 30 pa+++ ada bpom?", "check_product|check_bpom"),
    ("sunscreen azarine kuning kandungannya apa aja ya", "check_product|check_ingredients"),
    ("produk skintific 5x ceramide barrier moisturizer aman buat bumil ga", "check_product|check_ingredients"),
    ("somethinc niacinamide + moisture beet serum udah expired belum kalau PAO 6M", "check_product|check_expiry"),
    ("compare ms glow day cream vs scarlett day cream", "compare"),
    ("tolong cek kehalalan produk make over powerstay foundation", "check_product|check_halal"),
    ("bpom luxcrime blur & cover two way cake", "check_product|check_bpom"),
    ("bahan berbahaya dalam cream hn itu apa", "check_product|check_ingredients"),
    ("apakah produk ini sudah terdaftar di bpom? 8999909091234", "check_product|check_bpom"),
    ("cek masa berlaku sunscreen ini dari foto kemasan 12M", "check_expiry"),
    ("halal ga nih dear me beauty skin barrier sunscreen", "check_product|check_halal"),
    ("ingredients true to skin mugwort triacne essence", "check_product|check_ingredients"),
    ("azarine calm my acne sunscreen bisa buat kulit sensitif? lihat kandungan", "check_product|check_ingredients"),
    ("minyak zaitun mustika ratu ada sertifikat halal", "check_product|check_halal"),
    ("purbasari lulur mandi ada izin edar bpom kah", "check_product|check_bpom"),
    ("cari tau produk ini: Hanasui Mattedorable Lip Cream", "check_product"),
    ("bedanya niacinamide sama alpha arbutin di serum scarlett apa", "compare|check_ingredients"),
    ("kapan skincare harus dibuang setelah dibuka", "check_expiry"),
    ("apakah facial wash mengandung SLS itu bahaya", "check_ingredients"),
    ("ini aman?", "clarify"),
    ("tolong cek produk ini dong", "clarify"),
    ("bpom?", "clarify"),
    ("cek scarlet whitening", "check_product"),
    ("wardah lightening gentle wash kandungan dan halal", "check_product|check_ingredients|check_halal"),
    ("cosrx low ph good morning gel cleanser ingredients halal bpom", "check_product|check_ingredients|check_halal|check_bpom"),
    ("safi age defy cream aman gak kandungannya", "check_product|check_ingredients"),
    ("produk lokal yang sudah halal dan bpom: cek avoskin miraculous refining toner", "check_product|check_halal|check_bpom"),
    ("apakah olay total effects mengandung paraben", "check_product|check_ingredients"),
    ("my baby minyak telon expired ga boleh dipakai", "check_product|check_expiry"),
    ("biore uv aqua rich watery essence halal?", "check_product|check_halal"),
    ("hadalabo shirojyun premium whitening lotion bpom nomor berapa", "check_product|check_bpom"),
    ("skintific serum niacinamide ada kandungan alkohol?", "check_product|check_ingredients"),
    ("di kemasan tulis exp 10/2025 itu masih aman sekarang?", "check_expiry"),
    ("rekomendasi cek dulu: the bath box goats dont lie original", "check_product"),
    ("somethinc copy paste breathable cushion bpom", "check_product|check_bpom"),
    ("apa saja bahan moisturizer ini", "clarify"),
    ("cek halal dan bpom", "clarify"),
    ("implemor matte lipcream shade 01 bpom", "check_product|check_bpom"),
    ("vivelle hand body lotion halal ga", "check_product|check_halal"),
    ("marina uv white extra spf 30 pa++ ingredients", "check_product|check_ingredients"),
    ("g2g pomegranate brightening serum komedo ga kandungannya", "check_product|check_ingredients"),
    ("loreal paris revitalift serum ada pewangi ga", "check_product|check_ingredients"),
    ("npure cica face toner bpom dan halal", "check_product|check_bpom|check_halal"),
    ("oxy acne wash kadaluarsa", "check_product|check_expiry"),
    ("control acne serum scarlett vs skintific 2% salicylic acid", "compare|check_ingredients"),
    ("barenbliss cushion halal gak", "check_product|check_halal"),
    ("make up remover garnier micellar oil infused kandungan aman", "check_product|check_ingredients"),
    ("viva milk cleanser bengkuang bpom ada", "check_product|check_bpom"),
    ("sunscreen carasun solar smart uv protector halal", "check_product|check_halal"),
    ("apakah produk ini palsu? cek bpom nya 8999999", "check_product|check_bpom"),
    ("skin aqua uv moisture milk spf 50 komposisi lengkap", "check_product|check_ingredients"),
    ("glad2glow blueberry ceramide moisturizer bagus gak aman ga", "check_product|check_ingredients"),
    ("pyunkang yul essence toner halal certified", "check_product|check_halal"),
    ("some by mi yuja niacin serum ingredients list", "check_product|check_ingredients"),
    ("berapa bulan setelah buka boleh pakai clay mask", "check_expiry"),
    ("citra hazeline pearly white uv lotion bpom", "check_product|check_bpom"),
    ("ponds men lightning oil clear halal", "check_product|check_halal"),
    ("ms glow for men bahannya apa aja", "check_product|check_ingredients"),
    ("erha truwhite brightening facial wash bpom dan kadaluarsa", "check_product|check_bpom|check_expiry"),
    ("celeteque hydration moisturizer kandungan", "check_product|check_ingredients"),
    ("simple refreshing facial wash halal ga", "check_product|check_halal"),
    ("elsheskin radiant supple serum exp 2027", "check_product|check_expiry"),
    ("dorskin matcha glow sleeping mask bpom", "check_product|check_bpom"),
    ("whitelab brightening face serum aman buat remaja kandungan", "check_product|check_ingredients"),
    ("azarine vs carasun sunscreen mana yang halal", "compare|check_halal"),
    ("breylee acne patch ada bpom", "check_product|check_bpom"),
    ("thank you farmer sun project water sun cream halal?", "check_product|check_halal"),
    ("innisfree green tea seed serum ingredients", "check_product|check_ingredients"),
    ("kalo PAO 24M dibuka januari 2025 berarti sampai kapan", "check_expiry"),
    ("fanbo precious white moisturizer bpom halal", "check_product|check_bpom|check_halal"),
    ("kelly pearl cream komposisi", "check_product|check_ingredients"),
    ("temulawak new cell cream terdaftar bpom ga", "check_product|check_bpom"),
    ("wardah crystal secret body serum halal", "check_product|check_halal"),
    ("bio oil skincare oil ingredients safe?", "check_product|check_ingredients"),
    ("lervia milk cleanser expired?", "check_product|check_expiry"),
    ("scarlett acne serum vs emina ms pimple", "compare"),
    ("gak ngerti ini produk apa", "clarify"),
    ("cek", "clarify"),
    ("aman gak", "clarify"),
    ("8993137701341", "check_product"),
    ("cari produk dengan barcode 8999908000101", "check_product"),
    ("banobagi milk thistle repair serum halal bpom ingredients", "check_product|check_halal|check_bpom|check_ingredients"),
    ("avoskin ysb serum niacinamide 12% + centella asiatica aman kandungannya", "check_product|check_ingredients"),
    ("kahf soothing and calming face toner exp date", "check_product|check_expiry"),
    ("rivera facial wash bpom", "check_product|check_bpom"),
    ("pixy uv whitening sunscreen halal", "check_product|check_halal"),
    ("tulus essential oil kandungan", "check_product|check_ingredients"),
    ("wardah, emina, make over mana yg paling aman bahan", "compare|check_ingredients"),
    ("apakah sunscreen mengandung alkohol berbahaya?", "check_ingredients"),
    ("cream malam yang mengandung merkuri gimana cirinya", "check_ingredients"),
    ("status bpom skincare lokal gimana cara ceknya", "check_bpom"),
    ("sertifikasi halal kosmetik itu wajib ga", "check_halal"),
    ("masa simpan serum vitamin c setelah dibuka", "check_expiry"),
    ("ini kandungannya fragrance ga ya produk saya", "clarify"),
    ("product_name: azarine, mau cek semuanya", "check_product|check_halal|check_bpom|check_ingredients|check_expiry"),
    ("tolong cek label halal di kemasan somethinc", "check_product|check_halal"),
    ("foto komposisi ini ada bahan yang harus dihindari ga", "check_ingredients"),
    ("klairs supple preparation toner halal ga sih", "check_product|check_halal"),
    ("heimish all clean balm bpom", "check_product|check_bpom"),
    ("cosrx bha blackhead power liquid ingredients", "check_product|check_ingredients"),
    ("benton snail bee high content essence exp", "check_product|check_expiry"),
    ("bandingin 3 sunscreen: azarine, carasun, skin aqua", "compare"),
    ("apakah produk MS GLOW aman? kata orang ada mercury", "check_product|check_ingredients"),
]
seen = set(((r.get('text') or '').strip().lower(), r.get('labels')) for r in rows)
clean = []
for r in rows:
    t=(r.get('text') or '').strip(); l=(r.get('labels') or '').strip(); s=(r.get('source') or 'manual').strip()
    if not t: continue
    k=(t.lower(),l)
    if k in seen and len(clean) < 99999: pass
    clean.append({'text':t,'labels':l,'source':s})
# dedupe clean
seen2=set(); final=[]
for r in clean:
    k=(r['text'].lower(),r['labels'])
    if k in seen2: continue
    seen2.add(k); final.append(r)
for text, labels in extra:
    k=(text.lower(),labels)
    if k in seen2: continue
    seen2.add(k); final.append({'text':text,'labels':labels,'source':'manual'})

brands=['Wardah','Emina','Somethinc','Skintific','Azarine','Avoskin','Scarlett','Kahf','Npure','Glad2Glow','The Originote','Labore','Hanasui','Whitelab','Carasun','Facetology']
products=['sunscreen','facial wash','moisturizer','serum niacinamide','toner exfoliating','clay mask','micellar water','lip cream','day cream','eye cream']
templates=[
    ("cek halal {b} {p}", "check_product|check_halal"),
    ("apakah {b} {p} sudah punya izin bpom", "check_product|check_bpom"),
    ("kandungan {b} {p} aman gak buat kulit sensitif", "check_product|check_ingredients"),
    ("{b} {p} expired nya berapa lama setelah dibuka", "check_product|check_expiry"),
    ("tolong cek {b} {p} halal bpom sama bahannya", "check_product|check_halal|check_bpom|check_ingredients"),
    ("bandingkan {b} {p} dengan {b2} {p}", "compare"),
    ("{b} {p} sudah bersertifikat halal belum ya", "check_product|check_halal"),
    ("izin edar bpom {b} {p} cek", "check_product|check_bpom"),
    ("ada parfum atau alkohol di {b} {p}?", "check_product|check_ingredients"),
]
for i,(t,lbl) in enumerate(templates):
    for j in range(6):
        b=brands[(i*3+j)%len(brands)]; b2=brands[(i*3+j+5)%len(brands)]; p=products[(i+j*2)%len(products)]
        text=t.format(b=b,p=p,b2=b2); k=(text.lower(),lbl)
        if k in seen2: continue
        seen2.add(k); final.append({'text':text,'labels':lbl,'source':'paraphrase'})

random.shuffle(final)
with open('eval/golden_intents.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f, fieldnames=['text','labels','source'])
    w.writeheader(); w.writerows(final)
print('rows=',len(final))
