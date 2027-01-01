"""High-emotion, trend-aligned English Islamic TikTok content bank.

Designed around top-performing 2026-2027 Muslim TikTok formats:
  1. Raw, intimate late-night POV Hook (stops scroll in <2 seconds)
  2. Real Qari Quran Recitation Drop (authentic Arabic Tajweed from EveryAyah,
     paired with Arabic Mushaf calligraphy + English translation)
  3. Heartfelt short poetic English reflection beats (emotional pacing, never robotic)
  4. Authentic Arabic Dhikr/Dua spoken by a NATIVE Arabic voice (ar-SA-HamedNeural) —
     ZERO English-accented Arabic!
  5. Warm, high-share CTA & episodic series branding ("Night Reminders • Ep. 01")
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ContentTopic:
    """A verified, high-emotion English + Arabic Islamic TikTok concept."""

    id: str
    episode: str
    category: str
    theme: str  # "emerald", "midnight", "gold", "dawn"
    hook: str
    verse_arabic: str
    verse_text: str
    verse_ref: str
    quran_ayahs: tuple[tuple[int, int], ...]  # e.g. ((94, 5), (94, 6)) for authentic Qari MP3s
    quran_verse_key: str  # e.g. "94:5"
    body_segments: tuple[str, ...]  # Pure English emotional reflection (NO Romanized Arabic!)
    dhikr_intro_en: str             # Pure English lead-in before native Arabic voice speaks
    dhikr_arabic: str               # Fully voweled Arabic spoken by native Arabic voice
    dhikr_translation: str          # English meaning displayed under Arabic dhikr
    cta: str
    caption: str
    hashtags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def full_narration(self) -> str:
        """Human-readable combined script summary."""
        parts = [
            self.hook,
            f"[{self.verse_ref} - Qari Recitation]: {self.verse_arabic} ({self.verse_text})",
            *self.body_segments,
            self.dhikr_intro_en,
            f"[Arabic Voice]: {self.dhikr_arabic}",
            self.cta,
        ]
        return " ".join(parts)

    @property
    def full_caption(self) -> str:
        tags = " ".join(self.hashtags)
        return f"{self.caption}\n\n{tags}".strip()


CURATED_TOPICS: tuple[ContentTopic, ...] = (
    ContentTopic(
        id="anxiety_ease_94_5",
        episode="EP. 01",
        category="Night Reminders",
        theme="emerald",
        hook="Don't scroll... I know you're smiling in front of everyone while quietly breaking inside.",
        verse_arabic="فَإِنَّ مَعَ الْعُسْرِ يُسْرًا  •  إِنَّ مَعَ الْعُسْرِ يُسْرًا",
        verse_text="For indeed, with hardship comes ease. Indeed, with hardship comes ease.",
        verse_ref="Surah Ash-Sharh 94:5–6",
        quran_ayahs=((94, 5), (94, 6)),
        quran_verse_key="94:5",
        body_segments=(
            "Did you hear how Allah phrased it? Not after the storm. Inside the storm.",
            "Right now, He sees every silent tear you wiped away before walking back into the room.",
            "You were never meant to carry next year's weight tonight.",
        ),
        dhikr_intro_en="Close your eyes for three seconds, breathe out, and whisper with your heart...",
        dhikr_arabic="حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ",
        dhikr_translation="Allah is sufficient for us, and He is the best Disposer of affairs.",
        cta="Save this for the nights your chest feels too heavy. Send it to someone fighting a silent battle.",
        caption="If your heart feels heavy tonight, pause and listen to Surah Ash-Sharh (94:5-6). Ease is already written inside your test.",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranRecitation", "#Tawakkul", "#IslamicReminders", "#HealingHeart"),
    ),
    ContentTopic(
        id="fajr_discipline_29_69",
        episode="EP. 02",
        category="Night Reminders",
        theme="dawn",
        hook="4 AM. The room is dark, your bed is warm, and your soul is asking who you love more.",
        verse_arabic="وَالَّذِينَ جَاهَدُوا فِينَا لَنَهْدِيَنَّهُمْ سُبُلَنَا",
        verse_text="And those who strive for Us — We will surely guide them to Our ways.",
        verse_ref="Surah Al-Ankabut 29:69",
        quran_ayahs=((29, 69),),
        quran_verse_key="29:69",
        body_segments=(
            "The hardest step of your entire day isn't work or exams. It's throwing the blanket off before sunrise.",
            "When you stand in cold water while the whole city sleeps, Allah writes peace into the rest of your day.",
            "Even if you missed yesterday, tonight is your invitation back.",
        ),
        dhikr_intro_en="Before you close your eyes tonight, make this quiet prayer from the heart...",
        dhikr_arabic="اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ",
        dhikr_translation="O Allah, help me remember You, thank You, and worship You beautifully.",
        cta="Type 'Ameen' if you are waking up for Fajr tomorrow. Share this with your accountability partner.",
        caption="The 4 AM battle that changes your entire life. Surah Al-Ankabut (29:69) — Allah sees every quiet effort.",
        hashtags=("#Fajr", "#MuslimTikTok", "#QuranRecitation", "#IslamicReminders", "#Barakah", "#Deen"),
    ),
    ContentTopic(
        id="feeling_behind_93_3",
        episode="EP. 03",
        category="Night Reminders",
        theme="midnight",
        hook="You're scrolling at midnight feeling like everyone moved ahead while your life stood still.",
        verse_arabic="مَا وَدَّعَكَ رَبُّكَ وَمَا قَلَىٰ  •  وَلَسَوْفَ يُعْطِيكَ رَبُّكَ فَتَرْضَىٰ",
        verse_text="Your Lord has not abandoned you, nor is He displeased with you. And your Lord is going to give you until you are truly satisfied.",
        verse_ref="Surah Ad-Duha 93:3, 5",
        quran_ayahs=((93, 3), (93, 5)),
        quran_verse_key="93:3",
        body_segments=(
            "Listen to that promise again. Not just 'He will give you' — He will give you until your heart is completely satisfied.",
            "A delayed door is never a forgotten prayer. Allah is building you for what you asked for.",
            "Stop measuring your worth by someone else's timeline.",
        ),
        dhikr_intro_en="Let your heart settle tonight with these words of gratitude...",
        dhikr_arabic="الْحَمْدُ لِلَّهِ عَلَى كُلِّ حَالٍ",
        dhikr_translation="All praise belongs to Allah in every single circumstance.",
        cta="Save this for the days you feel left behind. Send it to someone waiting on Allah's timing.",
        caption="Your Lord has never forgotten you. Listen to Surah Ad-Duha (93:3-5) whenever you feel behind in life.",
        hashtags=("#SurahAdDuha", "#Tawakkul", "#QuranRecitation", "#MuslimTikTok", "#Sabr", "#Rizq"),
    ),
    ContentTopic(
        id="dua_not_wasted_40_60",
        episode="EP. 04",
        category="Night Reminders",
        theme="gold",
        hook="You whispered that same prayer for months... and tonight you almost stopped asking.",
        verse_arabic="وَقَالَ رَبُّكُمُ ادْعُونِي أَسْتَجِبْ لَكُمْ",
        verse_text="And your Lord says: Call upon Me; I will respond to you.",
        verse_ref="Surah Ghafir 40:60",
        quran_ayahs=((40, 60),),
        quran_verse_key="40:60",
        body_segments=(
            "No tear on your prayer mat has ever fallen to the ground unnoticed.",
            "Sometimes the answer is already on its way. Sometimes it is quietly shielding you from heartbreak you never saw.",
            "Keep raising your hands — even when your voice trembles and your words feel messy.",
        ),
        dhikr_intro_en="Call upon the Ever-Living tonight with the words our Prophet loved...",
        dhikr_arabic="يَا حَيُّ يَا قَيُّومُ بِرَحْمَتِكَ أَسْتَغِيثُ",
        dhikr_translation="O Ever-Living, O Sustainer, in Your mercy I seek relief.",
        cta="Share this with someone waiting on a miracle. May Allah answer the prayer you only tell Him in secret.",
        caption="Never give up on a sincere dua. Surah Ghafir (40:60) — your Lord hears every whisper in the dark.",
        hashtags=("#Dua", "#Tahajjud", "#QuranRecitation", "#MuslimTikTok", "#AllahIsNear", "#Faith"),
    ),
    ContentTopic(
        id="returning_to_allah_39_53",
        episode="EP. 05",
        category="Night Reminders",
        theme="emerald",
        hook="If shame is telling you that you've sinned too much to stand on your prayer mat tonight... listen.",
        verse_arabic="قُلْ يَا عِبَادِيَ الَّذِينَ أَسْرَفُوا عَلَىٰ أَنفُسِهِمْ لَا تَقْنَطُوا مِن رَّحْمَةِ اللَّهِ ۚ إِنَّ اللَّهَ يَغْفِرُ الذُّنُوبَ جَمِيعًا",
        verse_text="Say: O My servants who have wronged themselves, do not despair of the mercy of Allah. Indeed, Allah forgives all sins.",
        verse_ref="Surah Az-Zumar 39:53",
        quran_ayahs=((39, 53),),
        quran_verse_key="39:53",
        body_segments=(
            "Did you hear what He still called you? 'My servants.' Even after the mistakes. Even after the falls.",
            "Guilt that pulls you back to prayer is mercy. Shame that keeps you away is a trap.",
            "Wash your face, stand before Him tonight, and start clean.",
        ),
        dhikr_intro_en="Return to Him right now with these words on your tongue...",
        dhikr_arabic="أَسْتَغْفِرُ اللَّهَ الْعَظِيمَ وَأَتُوبُ إِلَيْهِ",
        dhikr_translation="I seek forgiveness from Allah the Almighty and turn back to Him.",
        cta="Save this whenever you feel unworthy. Allah's door never closes while your heart still beats.",
        caption="You are never too far gone to return. Surah Az-Zumar (39:53) — Allah's mercy is always bigger than your past.",
        hashtags=("#Tawbah", "#MercyOfAllah", "#QuranRecitation", "#Islam", "#Salah", "#MuslimTikTok"),
    ),
    ContentTopic(
        id="digital_peace_13_28",
        episode="EP. 06",
        category="Night Reminders",
        theme="midnight",
        hook="Ever wonder why two hours on your phone leaves your mind loud and your chest empty?",
        verse_arabic="الَّذِينَ آمَنُوا وَتَطْمَئِنُّ قُلُوبُهُم بِذِكْرِ اللَّهِ ۗ أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ",
        verse_text="Those who believe and whose hearts find rest in the remembrance of Allah. Truly, in the remembrance of Allah do hearts find peace.",
        verse_ref="Surah Ar-Ra'd 13:28",
        quran_ayahs=((13, 28),),
        quran_verse_key="13:28",
        body_segments=(
            "We feed our eyes endless noise and wonder why our souls are starving for stillness.",
            "Put the screen down for sixty seconds after this video. Let the silence return.",
            "Your heart was never made to find peace in the feed — it was made for its Creator.",
        ),
        dhikr_intro_en="Slow your breathing right now and repeat these timeless words...",
        dhikr_arabic="سُبْحَانَ اللَّهِ، وَالْحَمْدُ لِلَّهِ، وَلَا إِلَٰهَ إِلَّا اللَّهُ، وَاللَّهُ أَكْبَرُ",
        dhikr_translation="Glory be to Allah, all praise is to Allah, none is worthy of worship but Allah, and Allah is Greatest.",
        cta="Save this as your nightly reminder to put your phone down and protect your peace.",
        caption="Replace late-night doomscrolling with 60 seconds of remembrance. Surah Ar-Ra'd (13:28).",
        hashtags=("#Dhikr", "#PeaceOfHeart", "#QuranRecitation", "#MuslimTikTok", "#IslamicMindfulness", "#Islam"),
    ),
    ContentTopic(
        id="gratitude_multiplier_14_7",
        episode="EP. 07",
        category="Night Reminders",
        theme="gold",
        hook="Before you go to sleep stressed about what's missing... pause and remember what you once prayed for.",
        verse_arabic="لَئِن شَكَرْتُمْ لَأَزِيدَنَّكُمْ",
        verse_text="If you are grateful, I will surely increase you in favor.",
        verse_ref="Surah Ibrahim 14:7",
        quran_ayahs=((14, 7),),
        quran_verse_key="14:7",
        body_segments=(
            "Half the things you walk past today are answers to prayers you cried over years ago.",
            "Your breath. Your eyesight. A quiet roof. The gift of faith in a chaotic world.",
            "Gratitude doesn't just soften your heart — it unlocks Allah's promise of more.",
        ),
        dhikr_intro_en="Say it slowly tonight and truly feel it inside your chest...",
        dhikr_arabic="الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ",
        dhikr_translation="All praise and gratitude belong to Allah, Lord of all worlds.",
        cta="Write one blessing you are grateful for tonight in the comments.",
        caption="You are living inside answers to old prayers. Surah Ibrahim (14:7) — gratitude unlocks barakah.",
        hashtags=("#Alhamdulillah", "#Shukr", "#QuranRecitation", "#MuslimTikTok", "#Gratitude", "#DailyReminder"),
    ),
    ContentTopic(
        id="trust_when_lost_65_3",
        episode="EP. 08",
        category="Night Reminders",
        theme="dawn",
        hook="When every single plan falls apart and you don't see a way forward... remember this verse.",
        verse_arabic="وَمَن يَتَوَكَّلْ عَلَى اللَّهِ فَهُوَ حَسْبُهُ",
        verse_text="And whoever puts their trust in Allah — then He alone is sufficient for them.",
        verse_ref="Surah At-Talaq 65:3",
        quran_ayahs=((65, 3),),
        quran_verse_key="65:3",
        body_segments=(
            "You only see the closed door in front of you. Allah sees the entire road ahead.",
            "He parted a sea when there was no bridge, and cooled a fire when there was no escape.",
            "Do your honest best, then hand the outcome back to the One who never fails.",
        ),
        dhikr_intro_en="Surrender the fear tonight with the treasure of Paradise...",
        dhikr_arabic="لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ",
        dhikr_translation="There is no power and no strength except through Allah.",
        cta="Save this for every uncertain crossroads. Share it with someone who needs courage tonight.",
        caption="When you have no map left, trust the One who owns the road. Surah At-Talaq (65:3).",
        hashtags=("#Tawakkul", "#TrustAllah", "#QuranRecitation", "#MuslimTikTok", "#IslamicReminders", "#Hope"),
    ),
)


def get_topic_by_id(topic_id: str) -> ContentTopic:
    for topic in CURATED_TOPICS:
        if topic.id == topic_id:
            return topic
    available = ", ".join(t.id for t in CURATED_TOPICS)
    raise ValueError(f"Unknown topic id '{topic_id}'. Available: {available}")
