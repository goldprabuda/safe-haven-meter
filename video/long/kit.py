"""One-file lessons (25 Dec 2026): a topic folder with only lesson.py. load() turns it into the four parts make_long.py works with.

lesson.py holds:  N, PROP, NAME                       number, 3D background, short name
  CH    = [(id, chapter title, [(spoken words, {beat: words heard at that moment}, screen), ...]), ...]     one voice clip per chapter
  NEXT  = dict(say=, m=, d=, t=, q=, card=, on=, onc=)   closing: next data date and next lesson; on/onc = the words at which the date and the card appear
  ASK   = (spoken question, the same on screen)
  SHORT = [(spoken words, beats, screen), ...] + SHORT_END   the vertical cut under 1 minute; its last screen (cover + "watch the full lesson") is added here
  COVER = dict(title=, big=, sub=, cls=|tone=)
  TITLE, ABOUT, SOURCE, PIN, SHORT_T, SHORT_IG            texts for YouTube and Instagram
"""
import importlib.util, os
from types import SimpleNamespace as NS
from common import pick
STEPS = ['அமெரிக்க டேட்டா', 'ஃபெட்', 'வட்டியும் டாலரும்', 'உலக தங்கம்', 'சென்னை ரேட்']
OK = 'கல்விக்காக மட்டும். நாங்க SEBI பதிவு பெற்ற ஆலோசகர் இல்ல. இது AI குரல்.'
SAY_OK = 'இது கல்விக்காக மட்டும். நாங்க செபி பதிவு பெற்ற ஆலோசகர் இல்ல. இது ஏஐ குரல். நன்றி!'
ON_PROP = ('cards', 'slip', 'ask', 'cover2')


def load(folder):
    sp = importlib.util.spec_from_file_location('lesson', os.path.join(folder, 'lesson.py')); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
    prop = lambda s: dict(s, plate=L.PROP) if s['scene'] in ON_PROP and 'plate' not in s else dict(s, steps=STEPS) if s['scene'] == 'fits' else s
    N, X, last = L.N, L.NEXT, L.N == 24
    close = [(X['say'], dict(d1=X['on'], **({'card': X['onc']} if X.get('card') else {})), dict(scene='dates', title=X.get('title', 'அடுத்த <mark>பாடம்</mark>'), days=[dict(m=X['m'], d=X['d'], t=X['t'], q=X['q'])], **({'card': X['card']} if X.get('card') else {}))),
             (f'{L.ASK[0]} கமெண்ட்ல சொல்லுங்கோ. ' + ('கோல்ட் பொன் ஸ்டேட்டஸ்' if last else 'அடுத்த பாடத்துக்கு, கோல்ட் பொன் ஸ்டேட்டஸ்') + ' சப்ஸ்கிரைப் பண்ணுங்கோ. ' + SAY_OK, dict(yes=' '.join(L.ASK[0].split()[:2]), vote='கோல்ட் பொன்', btn='சப்ஸ்கிரைப் பண்ணுங்கோ'),
              dict(scene='ask', title='உங்க பதில் என்ன?', yes=L.ASK[1], vote=X.get('vote') or 'அடுத்த பாடம்: ' + X['card'][1], btn='சப்ஸ்கிரைப் பண்ணுங்கோ'))]
    ch = [*L.CH, ('close', 'முடிவு', close)]
    end = 'யூடியூப்ல முழு பாடத்துல இருக்கு. கோல்ட் பொன் ஸ்டேட்டஸ், மறக்காம பாருங்கோ!'
    short = [*L.SHORT, (L.SHORT_END + ' ' + end + ' கல்விக்காக மட்டும். இது ஏஐ குரல்.', dict(card=' '.join(L.SHORT_END.split()[:2]), btn='மறக்காம பாருங்கோ'), dict(scene='soon', title='முழு பதில், <mark>முழு பாடத்துல!</mark>', soon=f'யூடியூப்ல · தங்கம் பாடம் {N}', btn='மறக்காம பாருங்கோ'))]
    plan = NS(PLAN=[(c, k, k + 1, q[1]) for c, _, qs in ch for k, q in enumerate(qs)], CLIPS=[(c, 0, len(qs)) for c, _, qs in ch], TRAILER_NAME='short',
              TRAILER={'ta': [q[0] for q in short]}, TRAILER_PLAN=[('trailer', k, k + 1, q[1]) for k, q in enumerate(short)], TARGET=getattr(L, 'TARGET', 175))
    screens = NS(SCENES=[prop(q[2]) for _, _, qs in ch for q in qs], TRAILER=[prop(q[2]) for q in short], pick=pick)
    cover = dict(L.COVER, scene='cover2', badge=f'தங்கம் பாடம் {N}', plate=L.PROP)
    tags = getattr(L, 'TAGS', '#தங்கம் #வெள்ளி #GoldRateToday #GoldPonStatus')

    def posts(name, lang, chapters):
        if name == 'youtube':
            return {'youtube-title.txt': f'{L.TITLE} | தங்கம் பாடம் {N}', 'youtube-description.txt': f'{L.ABOUT}\n\n{chapters}\n\nதகவல்: {L.SOURCE} பழைய கணக்கு, கணிப்பு இல்ல.\n{OK}\n\n{tags}',
                    'youtube-pinned-comment.txt': L.PIN}
        return {'short-youtube.txt': f'{L.SHORT_T} #shorts\n\nமுழு பாடம் நம்ம சேனல்ல: தங்கம் பாடம் {N}, {L.NAME}.\n\n{OK}\n\n#தங்கம் #goldratetoday #goldponstatus',
                'short-instagram.txt': f'{L.SHORT_IG}\nமுழு பாடம் யூடியூப்ல: Gold Pon Status\n\n{OK}\n\n#தங்கம் #வெள்ளி #goldratetoday #chennaigoldrate #tamilreels'}
    return plan, screens, NS(THUMB=cover, TRAILER_THUMB=cover, posts=posts), [(c, t, t, [q[0] for q in qs], []) for c, t, qs in ch]
