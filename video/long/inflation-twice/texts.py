"""Titles, descriptions, pinned comment and cover words (from the Claude Doc the user approved on 25 Dec 2026)."""
from screens import T
THUMB = dict(scene='thumb', title=T('ஒரே செய்தி, <mark>ரெண்டு முடிவு!</mark>', 'Same news, <mark>two results!</mark>'),
             days=[dict(m=T('நவம்பர்', 'NOVEMBER'), d='10', first=T('விலைவாசி', 'Inflation'), t=T('தங்கம்', 'Gold'), up=False), dict(m=T('டிசம்பர்', 'DECEMBER'), d='23', first=T('விலைவாசி', 'Inflation'), t=T('தங்கம்', 'Gold'), up=True)])

TRAILER_THUMB = dict(THUMB, title=T('தங்கம் <mark>ஏன் ஏறிச்சு?</mark>', 'Why did <mark>gold rise?</mark>'))


def posts(name, lang, chapters):
    if lang != 'ta': return {}
    if name == 'youtube':
        return {'youtube-title.txt': 'விலைவாசி ஏறியும் தங்கம் ஏன் ஏறிச்சு? 82 தடவை என்ன ஆச்சு?',
                'youtube-description.txt': f'''நவம்பர் 10ம் தேதி அமெரிக்க விலைவாசி கூடினபோது தங்கம் இறங்கிச்சு. டிசம்பர் 23ம் தேதி திரும்பவும் கூடிச்சு, ஆனா தங்கம் ஏறிச்சு. ஏன்? உண்மையான கணக்கோட, எளிமையா பாக்கலாம்.

{chapters}

தகவல்: BLS, BEA, US Census Bureau, CFTC, Yahoo Finance, MJDTA.
கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.

#தங்கம் #GoldRateToday #GoldPonStatus''',
                'youtube-pinned-comment.txt': 'தங்கம் ஏன் ஏறிச்சு? உங்களுக்கு எந்த காரணம் பலமா தோணறது: 1) ஃபெட் கணக்கு மாறல 2) மாச வேகம் குறைஞ்சது 3) ஏற்கனவே நிறைய இறங்கியிருந்தது? நம்பரை மட்டும் கமெண்ட் பண்ணுங்கோ. அடுத்த அமெரிக்க டேட்டா: ஜனவரி 8.'}
    if name == 'trailer':
        return {'trailer-youtube-short.txt': '''விலைவாசி ஏறிச்சு, தங்கமும் ஏறிச்சு! ஏன்? | முழு வீடியோ சீக்கிரமே #shorts

ஒரே செய்தி, ரெண்டு முடிவு. 2013ல இருந்து 82 தடவை என்ன ஆச்சுன்னு முழு வீடியோல பாக்கலாம்.

கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.

#தங்கம் #goldratetoday #goldponstatus''',
                'trailer-instagram.txt': '''விலைவாசி ஏறிச்சு, தங்கமும் ஏறிச்சு! ஏன்?

உங்க பதில் என்ன: டாலரா, வட்டியா, இல்ல வேற ஏதாவதா? கமெண்ட் பண்ணுங்கோ.
முழு வீடியோ சீக்கிரமே!

கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.

#தங்கம் #goldratetoday #goldrate #chennaigoldrate #tamilreels'''}
    return {'instagram-caption.txt': '''விலைவாசி ஏறிச்சு, தங்கமும் ஏறிச்சு! ஏன்?

நவம்பர் 10: அமெரிக்க விலைவாசி கூடிச்சு, தங்கம் இறங்கிச்சு.
டிசம்பர் 23: திரும்பவும் கூடிச்சு, ஆனா தங்கம் ஏறிச்சு.

உங்களுக்கு எந்த காரணம் பலமா தோணறது? 1, 2 இல்ல 3? கமெண்ட் பண்ணுங்கோ.
முழு வீடியோ யூடியூப்ல: Gold Pon Status

கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.

#தங்கம் #goldratetoday #goldrate #chennaigoldrate #tamilreels''',
            'instagram-first-comment.txt': 'அடுத்த அமெரிக்க டேட்டா ஜனவரி 8. அன்னைக்கு இந்த 3 விஷயம் பாருங்கோ: எதிர்பார்த்தது என்ன, டாலர் அசைஞ்சதா, முன்னாடியே தெரிஞ்ச செய்தியா.'}
