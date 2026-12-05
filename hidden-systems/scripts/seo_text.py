"""Teslim klasöründeki açıklamaları arama odaklı yeniden yazar (Kanal 1 Dust Bowl, Kanal 3 Nobel).
- Açıklamanın ilk ~150 karakteri: insanların aradığı ifade + merak (aramada ve "daha fazla" öncesinde görünen kısım)
- Videoda anlatılan konular, aranan kelimelerle bir paragraf ("In this documentary: ...")
- Sonda hashtag'ler: ilk 3'ü YouTube'da başlığın üstünde görünür
- etiketler.txt: YouTube Studio "Etiketler" alanına yapıştırılacak liste (500 karakter sınırı)
- Shorts: short-0N-baslik.txt + short-0N-aciklama.txt (kaynak listesi dahil)
Kullanım: python3 scripts/seo_text.py out/TESLIM
"""
import os, sys

T = sys.argv[1]

MAIN = {
    'kanal-1-hidden-systems/dust-bowl': dict(
        intro="What really caused the Dust Bowl? The story of Black Sunday, April 14, 1935, and the wheat boom that turned the Great Plains to dust.",
        topics="In this documentary: the Dust Bowl explained, the Great Plains wheat boom of the 1920s, how the Great Depression pushed farmers to plough more, black blizzards, the 1934 dust storm that reached New York and Washington, Black Sunday, Dust Bowl migration and the \"Okies\" myth, Hugh Hammond Bennett and the Soil Conservation Act of 1935.",
        tags=["dust bowl", "the dust bowl", "dust bowl documentary", "what caused the dust bowl", "dust bowl explained",
              "black sunday 1935", "black sunday dust storm", "great depression", "1930s", "great plains", "dust storm",
              "black blizzard", "okies", "soil conservation", "hugh hammond bennett", "american history", "history documentary"],
        hashtags="#DustBowl #BlackSunday #History #GreatDepression #Documentary #AmericanHistory",
    ),
    'kanal-3-one-life/alfred-nobel': dict(
        intro="Alfred Nobel invented dynamite. So why did he leave his fortune to a peace prize? The obituary, the will, and the man behind the Nobel Prize.",
        topics="In this documentary: Alfred Nobel's biography, the Nobel family business in naval mines, nitroglycerin, the 1864 Heleneborg explosion that killed his brother Emil, the invention of dynamite (patented 1867), the \"merchant of death\" obituary story, his friendship with Bertha von Suttner, Nobel's will and how the first Nobel Prizes nearly didn't happen.",
        tags=["alfred nobel", "nobel prize", "alfred nobel biography", "who was alfred nobel", "dynamite", "invention of dynamite",
              "merchant of death", "nobel obituary", "nobel peace prize", "nobel will", "bertha von suttner", "nitroglycerin",
              "biography documentary", "history documentary", "history of the nobel prize"],
        hashtags="#AlfredNobel #NobelPrize #Biography #History #Dynamite #Documentary",
    ),
}

SHORTS = {
    'kanal-1-hidden-systems/dust-bowl': {
        'short-01': ("The Day the Sky Went Black (Black Sunday, 1935)",
                     "April 14, 1935: a calm, sunny Sunday in the Oklahoma Panhandle. Then a black wall of dust rolled in and afternoon became night. This is how the Dust Bowl got its name.",
                     "#shorts #DustBowl #BlackSunday #History"),
        'short-02': ("The Dust Storm That Reached New York",
                     "In May 1934, soil from Kansas and Oklahoma blew all the way to Chicago, New York and Washington, and settled on ships far out in the Atlantic.",
                     "#shorts #DustBowl #History #1930s"),
        'short-03': ("The Dust Bowl Migration Myth",
                     "Ruined farmers driving west to California? Economists who traced Dust Bowl migrants through census records found a different story.",
                     "#shorts #DustBowl #History #Okies"),
        'short-04': ("He Kept Talking Until the Dust Arrived",
                     "March 1935: Hugh Hammond Bennett testified to Congress as Dust Bowl dust darkened the sky over Washington. Weeks later, the Soil Conservation Act became law.",
                     "#shorts #DustBowl #History #Congress"),
    },
    'kanal-3-one-life/alfred-nobel': {
        'short-01': ("Alfred Nobel Read His Own Obituary",
                     "In 1888 a French newspaper reported Alfred Nobel's death. It had the wrong brother. The \"merchant of death\" story that followed, and what no one has been able to prove.",
                     "#shorts #AlfredNobel #NobelPrize #History"),
        'short-02': ("Why Alfred Nobel Invented Dynamite",
                     "Nitroglycerin kept exploding on ships and in warehouses. Nobel's fix was a porous powder called kieselguhr, and in 1867 he patented the result: dynamite.",
                     "#shorts #AlfredNobel #Dynamite #History"),
        'short-03': ("The Nobel Prize Almost Didn't Happen",
                     "Nobel wrote his own will, without a lawyer. His relatives challenged it, and his assistant had to move his fortune out of Paris in secret.",
                     "#shorts #NobelPrize #AlfredNobel #History"),
    },
}

CREDIT = 'Narration: ElevenLabs (AI voice). Music generated in code.'

for d, m in MAIN.items():
    p = f'{T}/{d}/aciklama.txt'
    old = open(p).read()
    body, rest = old.split('\nCHAPTERS\n', 1)
    body = body.strip()
    if body.startswith(('What really caused', 'Alfred Nobel invented')):  # tekrar çalıştırmada eski girişi at
        body = body.split('\n\n', 1)[1].split('\n\nIn this documentary:')[0]
    rest = rest.rsplit('\n#', 1)[0].rstrip()
    rest = rest.replace('Narration: ElevenLabs (AI voice). Music: generated for this channel.', CREDIT)
    out = f"{m['intro']}\n\n{body}\n\n{m['topics']}\n\nCHAPTERS\n{rest}\n\n{m['hashtags']}\n"
    open(p, 'w').write(out)
    tags = ', '.join(m['tags'])
    assert len(tags) <= 500, len(tags)
    open(f'{T}/{d}/etiketler.txt', 'w').write(tags + '\n')
    print(d, '→ açıklama', len(out), 'karakter; etiketler', len(tags))

for d, shorts in SHORTS.items():
    for sid, (title, desc, tags) in shorts.items():
        base = f'{T}/{d}/shorts/{sid}'
        src = f'{base}-kaynaklar.txt'
        credits = open(src).read().strip() if os.path.exists(src) else open(f'{base}-aciklama.txt').read().split('\n\n', 1)[1].rsplit('\n\n', 1)[0]
        credits = credits.replace('Narration: ElevenLabs (AI voice). Music generated in code.', CREDIT)
        if CREDIT not in credits:
            credits = credits.replace('Narration: ElevenLabs', CREDIT)
        assert len(title) <= 100
        open(f'{base}-baslik.txt', 'w').write(title + '\n')
        open(f'{base}-aciklama.txt', 'w').write(f"{desc}\n\n{credits}\n\n{tags}\n")
        if os.path.exists(src):
            os.remove(src)
        print(d, sid, title, f'({len(title)})')
