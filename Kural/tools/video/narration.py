"""Voice-over script for the Kural tour, written to be spoken (not read). One entry per scene, in tour order.
Edit the lines here, then run tools/video/make_voiceover.py again."""

LANGS = {
    "en": {"name": "English", "voice": "coral",
           "style": "Warm, friendly and natural Indian English, like a product specialist giving a live demo to a city "
                    "official. Relaxed, clear, medium pace, small natural pauses between ideas. Not salesy, not robotic."},
    "ta": {"name": "தமிழ்", "voice": "coral",
           "style": "Natural spoken Tamil as people speak in Tamil Nadu (Coimbatore/Chennai), warm and friendly, like "
                    "explaining to a corporation officer face to face. Clear, medium pace. Say English product words like "
                    "Kural, AI, demo, WhatsApp, CSV the way Tamil speakers say them. Not formal news-reading, not robotic."},
    "hi": {"name": "हिन्दी", "voice": "coral",
           "style": "Natural conversational Hindi as spoken in India, warm and friendly, like a product demo to a city "
                    "official. Clear, medium pace. Keep English product words (Kural, AI, demo, SLA) as Indians say them."},
}

SCENES = [
    ("title", {
        "en": ("How to use Kural", "Hi! This is Kural, an AI grievance desk for cities. Let me show you how it works in about a minute and a half."),
        "ta": ("குரலை எப்படிப் பயன்படுத்துவது", "வணக்கம்! இது குரல் — நகரங்களுக்கான AI குறைதீர் மேசை. இது எப்படி வேலை செய்கிறது என்று ஒன்றரை நிமிடத்தில் பார்க்கலாம்."),
        "hi": ("कुरल का इस्तेमाल कैसे करें", "नमस्ते! यह है कुरल — शहरों के लिए एक AI शिकायत डेस्क। चलिए, डेढ़ मिनट में देखते हैं कि यह कैसे काम करता है।")}),
    ("home", {
        "en": ("Meet Kural", "Kural reads every complaint that comes in, works out where it belongs, and sends it to the right team, automatically."),
        "ta": ("இது குரல்", "வரும் ஒவ்வொரு புகாரையும் குரல் படித்து, அது எந்த வார்டு, எந்தத் துறை என்று கண்டுபிடித்து, சரியான குழுவுக்குத் தானாகவே அனுப்புகிறது."),
        "hi": ("यह है कुरल", "कुरल हर आने वाली शिकायत को पढ़ता है, समझता है कि वह किस वार्ड और विभाग की है, और उसे अपने-आप सही टीम तक पहुँचा देता है।")}),
    ("report", {
        "en": ("A citizen reports a problem", "A resident opens the citizen app, picks their zone and ward, and types the problem, in English, Tamil, or even Tanglish."),
        "ta": ("குடிமகன் புகார் அளிக்கிறார்", "ஒருவர் குடிமக்கள் செயலியைத் திறந்து, தன் மண்டலத்தையும் வார்டையும் தேர்வு செய்து, பிரச்சினையை எழுதுகிறார் — தமிழிலோ, ஆங்கிலத்திலோ, Tanglish-லோ கூட."),
        "hi": ("नागरिक शिकायत दर्ज करता है", "कोई नागरिक ऐप खोलता है, अपना ज़ोन और वार्ड चुनता है, और समस्या लिख देता है — अंग्रेज़ी, तमिल या टैंग्लिश में भी।")}),
    ("voice", {
        "en": ("Or just say it", "Prefer to talk? Tap Say it, speak in Tamil, English or Hindi, and Kural writes it out. The recording, mobile number and location go straight to the ward team."),
        "ta": ("அல்லது பேசியே சொல்லுங்கள்", "எழுத விருப்பம் இல்லையா? 'பேசி அனுப்ப' தட்டி, தமிழிலோ ஆங்கிலத்திலோ இந்தியிலோ பேசுங்கள் — குரல் அதை எழுத்தாக்கும். குரல் பதிவு, கைபேசி எண், இருப்பிடம் நேரடியாக வார்டு குழுவுக்குச் செல்லும்."),
        "hi": ("या बस बोलकर बताइए", "लिखना नहीं चाहते? 'बोलकर' दबाइए, तमिल, अंग्रेज़ी या हिन्दी में बोलिए — कुरल उसे लिख देता है। रिकॉर्डिंग, मोबाइल नंबर और लोकेशन सीधे वार्ड टीम तक पहुँचते हैं।")}),
    ("receipt", {
        "en": ("Instant tracking number", "They get a tracking number straight away. Behind the scenes, the agents have already picked the team, the priority, and a target date."),
        "ta": ("உடனே கண்காணிப்பு எண்", "உடனே ஒரு கண்காணிப்பு எண் கிடைக்கிறது. அதற்குள்ளேயே முகவர்கள் எந்தக் குழு, எவ்வளவு அவசரம், எந்தத் தேதிக்குள் முடிக்க வேண்டும் என்பதை முடிவு செய்துவிட்டன."),
        "hi": ("तुरंत ट्रैकिंग नंबर", "तुरंत एक ट्रैकिंग नंबर मिल जाता है। इतने में एजेंट्स टीम, प्राथमिकता और काम पूरा करने की तारीख तय कर चुके होते हैं।")}),
    ("track", {
        "en": ("Citizens track every step", "With that number, they can check progress any time, and read the reply in their own language."),
        "ta": ("ஒவ்வொரு படியையும் அறியலாம்", "அந்த எண்ணை வைத்து எப்போது வேண்டுமானாலும் நிலையைப் பார்க்கலாம். பதிலும் அவர்களுடைய மொழியிலேயே வரும்."),
        "hi": ("हर कदम की जानकारी", "उस नंबर से वे कभी भी प्रगति देख सकते हैं, और जवाब अपनी ही भाषा में पढ़ सकते हैं।")}),
    ("pulse", {
        "en": ("Ward team: the Pulse", "Now the ward team's side. One click on Start live demo, and you're on the Pulse: what's open, what's urgent, and what's running late."),
        "ta": ("வார்டு குழு: நிலவரம்", "இப்போது வார்டு குழுவின் பக்கம். 'நேரடி டெமோ'வை ஒருமுறை கிளிக் செய்தால் நிலவரம் பக்கம் திறக்கும் — எது நிலுவையில் இருக்கிறது, எது அவசரம், எது தாமதம் என்று ஒரே பார்வையில் தெரியும்."),
        "hi": ("वार्ड टीम: पल्स", "अब वार्ड टीम की तरफ़ चलते हैं। 'लाइव डेमो' पर एक क्लिक, और आप पल्स पेज पर — क्या खुला है, क्या ज़रूरी है, और क्या देर से चल रहा है।")}),
    ("ward", {
        "en": ("Pick a ward", "Use the zone and ward picker at the top, and every page follows the ward you choose."),
        "ta": ("வார்டைத் தேர்வு செய்யுங்கள்", "மேலே உள்ள மண்டலம், வார்டு தேர்வைப் பயன்படுத்துங்கள். நீங்கள் தேர்ந்தெடுக்கும் வார்டையே எல்லாப் பக்கங்களும் காட்டும்."),
        "hi": ("वार्ड चुनिए", "ऊपर ज़ोन और वार्ड चुनिए — हर पेज उसी वार्ड के हिसाब से दिखेगा।")}),
    ("urgent", {
        "en": ("Work the queue", "Start with the urgent list. Anything dangerous, like a live wire or sewage getting into homes, is always marked critical."),
        "ta": ("அவசரப் பட்டியல்", "முதலில் அவசரப் பட்டியலைப் பாருங்கள். மின்கம்பி அறுந்து கிடப்பது, வீட்டுக்குள் கழிவுநீர் வருவது போன்ற ஆபத்தானவை எப்போதும் 'மிக அவசரம்' என்றே குறிக்கப்படும்."),
        "hi": ("ज़रूरी लिस्ट", "शुरुआत ज़रूरी लिस्ट से कीजिए। कुछ भी ख़तरनाक — जैसे खुला बिजली का तार या घरों में घुसता गंदा पानी — हमेशा क्रिटिकल माना जाता है।")}),
    ("issue", {
        "en": ("Open an issue", "Open any issue to see the summary, the category, the exact place, and a ready reply in English and Tamil. Phone numbers are hidden from the AI."),
        "ta": ("புகாரைத் திறக்கவும்", "எந்தப் புகாரைத் திறந்தாலும் சுருக்கம், வகை, சரியான இடம், ஆங்கிலத்திலும் தமிழிலும் தயாரான பதில் — எல்லாம் தெரியும். தொலைபேசி எண்கள் AI-க்குக் காட்டப்படுவதில்லை."),
        "hi": ("शिकायत खोलिए", "कोई भी शिकायत खोलिए — सारांश, श्रेणी, सही जगह और अंग्रेज़ी-तमिल में तैयार जवाब दिखेगा। फ़ोन नंबर AI से छिपे रहते हैं।")}),
    ("close", {
        "en": ("Assign crew and close", "Assign someone from the field crew, write down what was done, and close it. The resident sees the update, and can rate the work."),
        "ta": ("ஒதுக்கி, முடித்து வையுங்கள்", "களக் குழுவில் ஒருவரை ஒதுக்கி, என்ன செய்யப்பட்டது என்று எழுதி, புகாரை முடித்து வையுங்கள். புகார் அளித்தவருக்கு அது தெரியும்; வேலையை மதிப்பிடவும் முடியும்."),
        "hi": ("काम सौंपें और बंद करें", "फ़ील्ड टीम से किसी को काम सौंपिए, क्या किया गया लिखिए, और शिकायत बंद कीजिए। नागरिक को यह अपडेट दिखता है और वह काम को रेटिंग दे सकता है।")}),
    ("agents", {
        "en": ("The agent map", "Here's the agent map. One main agent hands the work to six specialists, and each of them has its own small helpers."),
        "ta": ("முகவர் வரைபடம்", "இது முகவர் வரைபடம். ஒரு தலைமை முகவர் வேலையை ஆறு நிபுணர் முகவர்களுக்குப் பிரித்துக் கொடுக்கிறது. ஒவ்வொன்றுக்கும் தனியாகச் சிறிய உதவியாளர்கள் இருக்கின்றன."),
        "hi": ("एजेंट मैप", "यह है एजेंट मैप। एक मुख्य एजेंट काम को छह विशेषज्ञ एजेंट्स में बाँटता है, और हर एक के अपने छोटे सहायक हैं।")}),
    ("runs", {
        "en": ("Every agent run is logged", "Every run is logged, so you can see exactly which agent did what, how long it took, and what it cost."),
        "ta": ("ஒவ்வொரு ஓட்டமும் பதிவு", "ஒவ்வொரு ஓட்டமும் பதிவாகிறது. எந்த முகவர் என்ன செய்தது, எவ்வளவு நேரம் ஆனது, எவ்வளவு செலவு என்று துல்லியமாகப் பார்க்கலாம்."),
        "hi": ("हर रन का रिकॉर्ड", "हर रन का रिकॉर्ड रहता है — किस एजेंट ने क्या किया, कितना समय लगा और कितना खर्च आया, सब साफ़ दिखता है।")}),
    ("brief", {
        "en": ("AI weekly brief", "Need a report for the weekly meeting? The brief counts the real numbers first, then writes them up in plain words."),
        "ta": ("வார அறிக்கை", "வாரக் கூட்டத்துக்கு அறிக்கை வேண்டுமா? முதலில் உண்மையான எண்ணிக்கைகளைக் கணக்கிட்டு, பிறகு எளிய வார்த்தைகளில் எழுதித் தருகிறது."),
        "hi": ("साप्ताहिक ब्रीफ़", "साप्ताहिक मीटिंग के लिए रिपोर्ट चाहिए? ब्रीफ़ पहले असली आँकड़े गिनता है, फिर उन्हें आसान शब्दों में लिख देता है।")}),
    ("sla", {
        "en": ("SLA tracker", "The SLA tracker shows how often each ward finishes on time. Anything late moves up to the zone lead, and then to the city head."),
        "ta": ("காலக்கெடு கண்காணிப்பு", "ஒவ்வொரு வார்டும் எத்தனை முறை நேரத்துக்குள் முடிக்கிறது என்பதை இது காட்டுகிறது. தாமதமானவை தானாக மண்டலத் தலைவருக்கும், பிறகு நகரத் தலைவருக்கும் செல்லும்."),
        "hi": ("SLA ट्रैकर", "SLA ट्रैकर दिखाता है कि हर वार्ड कितनी बार समय पर काम पूरा करता है। देर होने पर शिकायत ज़ोन लीड और फिर सिटी हेड तक अपने-आप पहुँचती है।")}),
    ("city", {
        "en": ("Admin: City pulse", "The admin sees the whole city at once: every zone, every escalation, and any ward that still needs a team."),
        "ta": ("நிர்வாகி: நகர நிலவரம்", "நிர்வாகி முழு நகரத்தையும் ஒரே இடத்தில் பார்க்கலாம் — எல்லா மண்டலங்கள், மேலனுப்பப்பட்ட புகார்கள், இன்னும் குழு இல்லாத வார்டுகள்."),
        "hi": ("एडमिन: सिटी पल्स", "एडमिन पूरे शहर को एक साथ देखता है — हर ज़ोन, हर एस्केलेशन, और वे वार्ड जिन्हें अभी टीम चाहिए।")}),
    ("team", {
        "en": ("Team & access", "And from Team and access, they add ward teams and zone leads, and decide who looks after which wards."),
        "ta": ("குழு & அணுகல்", "'குழு & அணுகல்' பகுதியில் வார்டு குழுக்களையும் மண்டலத் தலைவர்களையும் சேர்த்து, யார் எந்த வார்டுகளைப் பார்த்துக்கொள்வது என்று முடிவு செய்யலாம்."),
        "hi": ("टीम और एक्सेस", "और 'टीम और एक्सेस' से वे वार्ड टीमें और ज़ोन लीड जोड़ते हैं, और तय करते हैं कि कौन किन वार्डों को संभालेगा।")}),
    ("help", {
        "en": ("Ask quick help anything", "Got a question? Quick help answers from everything on this site, in your language, and tells you honestly when something isn't covered."),
        "ta": ("விரைவு உதவியிடம் கேளுங்கள்", "ஏதாவது சந்தேகமா? விரைவு உதவி இந்த இணையதளத்தில் உள்ள தகவல்களிலிருந்து உங்கள் மொழியிலேயே பதில் சொல்லும். இல்லாத தகவல் என்றால், அதையும் நேர்மையாகச் சொல்லும்."),
        "hi": ("क्विक हेल्प से पूछिए", "कोई सवाल? क्विक हेल्प इस साइट की जानकारी से आपकी भाषा में जवाब देता है, और जो जानकारी यहाँ नहीं है, वह साफ़ बता देता है।")}),
    ("end", {
        "en": ("Try it yourself", "That's Kural. Try the live demo yourself. It only takes one click."),
        "ta": ("நீங்களே முயற்சி செய்யுங்கள்", "இதுதான் குரல். நேரடி டெமோவை நீங்களே முயற்சி செய்து பாருங்கள் — ஒரு கிளிக் போதும்."),
        "hi": ("ख़ुद आज़माइए", "यही है कुरल। लाइव डेमो ख़ुद आज़माइए — बस एक क्लिक काफ़ी है।")}),
]
