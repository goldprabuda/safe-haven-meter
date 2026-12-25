"""Titles, descriptions, comments and cover words of lesson 1."""
from common import T
THUMB = dict(scene='cover', title=T('அமெரிக்கா நம்பர், <mark>சென்னை ரேட்!</mark>', 'US number, <mark>Chennai rate!</mark>'), badge=T('தங்கம் பாடம் 1', 'Lesson 1'), a=T('அமெரிக்கா', 'USA'), an='7:00', at=T('மாலை', 'PM'), b=T('சென்னை தங்கம்', 'Chennai gold'))
TRAILER_THUMB = THUMB
OK = 'கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.'


def posts(name, lang, chapters):
    if lang != 'ta': return {}
    if name == 'youtube':
        return {'youtube-title.txt': 'அமெரிக்காவுல ஒரு நம்பர் வந்தா, சென்னைல தங்கம் ஏன் மாறுது? | தங்கம் பாடம் 1',
                'youtube-description.txt': f'''சாயந்திரம் 7 மணிக்கு அமெரிக்காவுல ஒரு நம்பர் வருது. அடுத்த நாள் சென்னைல தங்கம் ரேட் மாறிடறது. எப்படி? 5 படில, எளிமையா பாக்கலாம். எந்த டேட்டா தங்கத்தை ரொம்ப பெருசா நகர்த்தும்னு கணக்கும் இருக்கு.

{chapters}

தகவல்: Yahoo Finance விலைகள், எங்க சொந்த கணக்கு (டேட்டா நேர ஆட்டம்: 2024 முதல் 2026, வெள்ளி: 2013 முதல் 2026). பழைய கணக்கு, கணிப்பு இல்ல.
{OK}

#தங்கம் #வெள்ளி #GoldRateToday #GoldPonStatus''',
                'youtube-pinned-comment.txt': 'இதுல எந்த படி புரியலை? 1) டேட்டா 2) ஃபெட் 3) வட்டியும் டாலரும் 4) உலக தங்கம் 5) சென்னை ரேட். நம்பரை மட்டும் கமெண்ட் பண்ணுங்கோ, பதில் சொல்றோம். அடுத்த பாடம்: வேலைவாய்ப்பு ரிப்போர்ட்.'}
    return {'short-youtube.txt': f'''அமெரிக்காவுல ஒரு நம்பர், சென்னைல தங்கம் ரேட் மாறும்! எப்படி? #shorts

5 படில பதில். முழு பாடம் நம்ம சேனல்ல: தங்கம் பாடம் 1.

{OK}

#தங்கம் #goldratetoday #goldponstatus''',
            'short-instagram.txt': f'''அமெரிக்காவுல ஒரு நம்பர் வந்தா, சென்னைல தங்கம் ரேட் ஏன் மாறுது?

எது பெருசா நகர்த்தும்னு நினைக்கறீங்கோ: ஃபெட், வேலைவாய்ப்பு, விலைவாசி? கமெண்ட் பண்ணுங்கோ.
முழு பாடம் யூடியூப்ல: Gold Pon Status

{OK}

#தங்கம் #வெள்ளி #goldratetoday #chennaigoldrate #tamilreels'''}
