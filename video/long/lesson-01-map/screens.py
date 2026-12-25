"""On-screen texts of lesson 1 (Tamil + English)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from common import T, pick
STEPS = [T('அமெரிக்க டேட்டா', 'US data'), T('ஃபெட்', 'The Fed'), T('வட்டியும் டாலரும்', 'Yields and dollar'), T('உலக தங்கம்', 'World gold'), T('சென்னை ரேட்', 'Chennai rate')]
S = lambda n: T(f'படி {n}', f'Step {n}')
EVE = dict(scene='evening', title=T('அமெரிக்கா நம்பர், <mark>சென்னை ரேட்!</mark>', 'US number, <mark>Chennai rate!</mark>'), a=[T('அமெரிக்கா · மாலை 7:00', 'USA · 7:00 PM'), T('புது நம்பர் வந்தாச்சு', 'A new number is out')],
           b=[T('அடுத்த நாள் காலை · சென்னை', 'Next morning · Chennai'), T('தங்கம் ரேட் மாறிடுச்சு', 'The gold rate has changed')])
SCENES = [
 EVE,
 dict(scene='map', title=T('5 படி, <mark>ஒரே வழி</mark>', '5 steps, <mark>one path</mark>'), steps=STEPS),
 dict(scene='guess', no=S(1), title=T('ஒவ்வொரு மாசமும் <mark>வர்ற கணக்கு</mark>', 'Numbers <mark>every month</mark>'), notes=[[T('வேலை', 'Jobs'), T('எத்தனை பேருக்கு கிடைச்சது?', 'How many people got work?')], [T('விலைவாசி', 'Prices'), T('எவ்வளவு ஏறிச்சு?', 'How much did they rise?')], [T('செலவு', 'Spending'), T('மக்கள் எவ்வளவு செலவு பண்ணினா?', 'How much did families spend?')]]),
 dict(scene='report', no=S(1), title=T('இது ஒரு <mark>டெஸ்ட் ரிப்போர்ட்</mark>', 'It is a <mark>test report</mark>'), head=T('டெஸ்ட் ரிப்போர்ட்', 'TEST REPORT'), who=T('பேஷண்ட்: அமெரிக்க பொருளாதாரம் · உதாரணம்', 'Patient: US economy · example'), rows=[T('வேலைவாய்ப்பு', 'Jobs'), T('விலைவாசி', 'Prices'), T('செலவு', 'Spending')]),
 dict(scene='rx', no=S(2), title=T('ரிப்போர்ட்டை பாக்கற டாக்டர்: <mark>ஃபெட்</mark>', 'The doctor who reads it: <mark>the Fed</mark>'), head=T('ஃபெட்', 'The Fed'), who=T('அமெரிக்காவோட மத்திய வங்கி', 'US central bank'), rows=[[T('விலைவாசி ரொம்ப ஏறினா', 'Prices rise too fast'), T('வட்டி', 'Rates'), True], [T('பொருளாதாரம் மெதுவானா', 'Economy slows down'), T('வட்டி', 'Rates'), False]]),
 dict(scene='ask', no=S(2), title=T('மார்க்கெட் என்ன பண்ணும்?', 'What does the market do?'), no1=T('ஃபெட் முடிவு வரைக்கும் காத்திருக்கும்', 'Waits for the Fed decision'), yes=T('ரிப்போர்ட் வந்த உடனே கணக்கு!', 'Guesses the moment data is out!')),
 dict(scene='balance', no=S(3), title=T('வட்டி, டாலர் <mark>எதிர் தங்கம்</mark>', 'Rates and dollar <mark>against gold</mark>'), left=T('அமெரிக்க வட்டி, டாலர்', 'US rates, dollar'), right=T('தங்கம்', 'Gold'), up=T('வட்டி ஏறும்னு எதிர்பார்த்தா', 'If rates are expected to rise'), down=T('வட்டி குறையும்னு எதிர்பார்த்தா', 'If rates are expected to fall')),
 dict(scene='sum', no=T('படி 4, 5', 'Steps 4, 5'), title=T('உலக விலைல இருந்து <mark>சென்னைக்கு</mark>', 'From the world price <mark>to Chennai</mark>'), parts=[[T('உலக தங்கம்', 'World gold'), T('டாலர்ல', 'in dollars'), T('மாறல', 'no change')], [T('டாலர் விலை', 'Dollar price'), T('ரூபாய்ல', 'in rupees'), T('ஏறிச்சு', 'up')], [T('வரி', 'Tax'), T('இறக்குமதி + GST', 'import duty + GST'), '']], board=T('சென்னை ரேட்', 'Chennai rate')),
 dict(scene='coinbars', title=T('எந்த டேட்டா <mark>பெருசா நகர்த்தும்?</mark>', 'Which data <mark>moves gold most?</mark>'), normal=T('வழக்கமான ஒரு மணி நேரம்', 'A normal hour'), rows=[[T('ஃபெட் முடிவு', 'Fed decision'), 4.3], [T('வேலைவாய்ப்பு', 'Jobs report'), 2.2], [T('விலைவாசி (CPI)', 'Inflation (CPI)'), 1.9], [T('மத்த டேட்டா', 'Other data'), 1.15]], times=T('மடங்கு', 'times'), src=T('டேட்டா வந்த ஒரு மணி நேர ஆட்டம், 2024 முதல் 2026 · எங்க கணக்கு · பழைய கணக்கு, கணிப்பு இல்ல', 'Swing in the hour of the release, 2024 to 2026 · our count · past data, not a forecast')),
 dict(scene='swing', title=T('வெள்ளி: <mark>பெரிய ஆட்டம்</mark>', 'Silver: <mark>bigger swings</mark>'), cards=[T('பெரும்பாலும் அதே பக்கம்', 'Mostly the same direction'), T('ஆனா பெருசா ஆடும்', 'But it swings more')], gold=T('தங்கம்', 'Gold'), silver=T('வெள்ளி', 'Silver'), src=T('சராசரி ஒரு நாள் ஆட்டம், 2013 முதல் · எங்க கணக்கு', 'Average daily move since 2013 · our count')),
 dict(scene='guess', title=T('வெள்ளி <mark>எங்கெல்லாம் தேவை?</mark>', 'Where silver <mark>is needed</mark>'), notes=[[T('நகை', 'Jewellery'), '', 'ring'], [T('சோலார்', 'Solar'), '', 'solar'], [T('எலக்ட்ரிக் கார்', 'Electric cars'), '', 'car'], [T('ஃபேக்டரி', 'Factories'), '', 'factory']]),
 dict(scene='map', title=T('எப்பவும் <mark>இதே வழி இல்ல</mark>', 'Not always <mark>this path</mark>'), steps=STEPS, lit=True, side=T('போர் · பயம் · மத்திய வங்கிகள்', 'War · fear · central banks')),
 dict(scene='dates', title=T('அடுத்த <mark>பாடம்</mark>', 'The next <mark>lesson</mark>'), days=[dict(m=T('ஜனவரி', 'JANUARY'), d='8', t=T('வேலைவாய்ப்பு', 'US jobs'), q=T('மாலை 7:00', '7:00 PM'))], card=[T('தங்கம் பாடம் 2', 'Lesson 2'), T('வேலைவாய்ப்பு ரிப்போர்ட்', 'The jobs report')]),
 dict(scene='ask', title=T('உங்க கேள்வி என்ன?', 'Your question?'), yes=T('எந்த படி புரியலை? 1 · 2 · 3 · 4 · 5', 'Which step is unclear? 1 · 2 · 3 · 4 · 5'), vote=T('அடுத்த பாடம்: வேலைவாய்ப்பு ரிப்போர்ட்', 'Next: the jobs report'), btn=T('சப்ஸ்கிரைப் பண்ணுங்கோ', 'Subscribe')),
]
TRAILER = [
 EVE,
 dict(scene='map', title=T('5 படி, <mark>ஒரே வழி</mark>', '5 steps, <mark>one path</mark>'), steps=STEPS),
 dict(scene='guess', title=T('எது <mark>பெருசா நகர்த்தும்?</mark>', 'Which one <mark>moves gold most?</mark>'), notes=[T('ஃபெட் முடிவு?', 'The Fed?'), T('வேலை?', 'Jobs?'), T('விலைவாசி?', 'Prices?')]),
 dict(scene='soon', title=T('பதில், <mark>முழு பாடத்துல!</mark>', 'The answer is in <mark>the full lesson</mark>'), soon=T('யூடியூப்ல · தங்கம் பாடம் 1', 'On YouTube · Lesson 1'), btn=T('மறக்காம பாருங்கோ', 'Don’t miss it')),
]
