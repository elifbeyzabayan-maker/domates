"""Kanal 2 Short'ları için yükleme metinleri: baslik.txt ve aciklama.txt.
Kaynak/görsel listesi render'ın ürettiği short-01-credits.txt'den alınır (görseller değişirse yeniden çalıştır).
Kullanım: python3 scripts/shorts_text.py <hedef-klasör>
"""
import os, sys

TAGS = {
    'bell-loyalty': '#shorts #economics #politics #corruption',
    'coffee-rent': '#shorts #economics #coffee #UndercoverEconomist',
    'fertilizer-timing': '#shorts #economics #behavioraleconomics #Kenya',
    'fine-is-a-price': '#shorts #economics #behavioraleconomics #Freakonomics',
    'teacher-cheating': '#shorts #economics #Freakonomics #education',
}

SHORTS = {
    'bell-loyalty': (
        'A Town of 40,000 Paid Its Manager $787,000 a Year',
        "Bell, California, had fewer than 40,000 people. Its city manager was paid $787,000 a year, "
        "and council members took nearly $100,000 for a job that normally paid about $400 a month.\n"
        "The Dictator's Handbook opens with this town. Its rule: the fewer people a leader needs, "
        "the more it pays to reward insiders.",
    ),
    'coffee-rent': (
        "Why Station Coffee Costs So Much (It's Not the Beans)",
        "Economist Tim Harford looked at a coffee bar in London's Waterloo station, where about 74 million "
        "passengers a year walk past.\nA spot like that is scarce, so coffee companies bid for it, and the rent "
        "climbs until the landlord takes most of the extra you pay.",
    ),
    'fertilizer-timing': (
        'A 70% Return, and Most Farmers Still Said No',
        "In western Kenya, fertilizer tested on farmers' own maize fields paid off, yet only about one farmer "
        "in four used it.\nThe problem was timing: cash comes at harvest, fertilizer is needed months later. "
        "A voucher offered right after harvest raised fertilizer use by 69%.",
    ),
    'fine-is-a-price': (
        'They Fined Late Parents. Lateness Doubled.',
        "Ten day-care centres in Haifa, Israel. Six added a small fine for late pickups, and late pickups "
        "roughly doubled.\nThe fine turned guilt into a price. When it was removed, lateness stayed high.",
    ),
    'teacher-cheating': (
        'How Economists Caught Teachers Cheating',
        "Chicago, 1996: test scores began deciding whether schools were punished.\nEconomists Brian Jacob "
        "and Steven Levitt found the cheating in the answer sheets themselves: whole classes with the same "
        "string of answers.",
    ),
}

out = sys.argv[1]
for name, (title, body) in SHORTS.items():
    credits = open(f'out/{name}-v2/shorts/short-01-credits.txt').read().strip()
    credits = credits.replace('Narration: ElevenLabs', 'Narration: ElevenLabs (AI voice). Music generated in code.')
    with open(f'{out}/{name}-baslik.txt', 'w') as f:
        f.write(title + '\n')
    with open(f'{out}/{name}-aciklama.txt', 'w') as f:
        f.write(f"{body}\n\n{credits}\n\n{TAGS[name]}\n")
    if os.path.exists(f'{out}/{name}-kaynaklar.txt'):
        os.remove(f'{out}/{name}-kaynaklar.txt')
    print(f'{name}: {title} ({len(title)} karakter)')
