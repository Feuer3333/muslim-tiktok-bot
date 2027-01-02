"""Balanced, high-emotion English Islamic TikTok content bank (12 Episodes).

Balances two proven growth pillars so the channel never feels repetitive:
  - Timeless / General Reminders (work any time of day: peace, trust, gratitude,
    mercy, character, Allah's remembrance)
  - Specific Relatable Moments (high save/share rate: Fajr, exam/interview stress
    with Musa's dua, feeling behind in life, doomscrolling detox, parents' barakah,
    delayed dua)

Every topic includes:
  - Verified Arabic Quran text + exact Surah:Ayah tuples for real Qari recitation
  - Pure English emotional narration (ZERO Romanized Arabic inside English text!)
  - Native Arabic Dhikr/Dua (spoken by ar-SA-HamedNeural)
  - Optimized 5-6 TikTok hashtags (2 niche + 2 format + 1-2 topic-specific)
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
    quran_ayahs: tuple[tuple[int, int], ...]
    quran_verse_key: str
    body_segments: tuple[str, ...]
    dhikr_intro_en: str
    dhikr_arabic: str
    dhikr_translation: str
    cta: str
    caption: str
    hashtags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def full_narration(self) -> str:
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
    # --- 1. GENERAL: Mental Peace & Ease ---
    ContentTopic(
        id="anxiety_ease_94_5",
        episode="EP. 01",
        category="Daily Deen",
        theme="emerald",
        hook="Don't scroll. If your chest feels heavy right now, stop for twenty seconds and listen.",
        verse_arabic="فَإِنَّ مَعَ الْعُسْرِ يُسْرًا  •  إِنَّ مَعَ الْعُسْرِ يُسْرًا",
        verse_text="For indeed, with hardship comes ease. Indeed, with hardship comes ease.",
        verse_ref="Surah Ash-Sharh 94:5–6",
        quran_ayahs=((94, 5), (94, 6)),
        quran_verse_key="94:5",
        body_segments=(
            "Notice how Allah phrased it. Not only after the storm. Right inside the storm.",
            "He sees every quiet battle you fight while still showing up with a smile.",
            "You do not need to carry the whole year today. Just take the next sincere step.",
        ),
        dhikr_intro_en="Unclench your shoulders, breathe slowly, and say with your heart...",
        dhikr_arabic="حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ",
        dhikr_translation="Allah is sufficient for us, and He is the best Disposer of affairs.",
        cta="Save this for the hard days. Send it to someone who needs calm today.",
        caption="When life feels heavy, pause and listen to Surah Ash-Sharh (94:5–6). Ease is already woven into your test.",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranRecitation", "#IslamicReminders", "#Tawakkul", "#InnerPeace"),
    ),
    # --- 2. SPECIFIC: Exams, Interviews & Hard Tasks (Prayer of Prophet Musa AS) ---
    ContentTopic(
        id="exams_and_tasks_20_25",
        episode="EP. 02",
        category="Work & Study",
        theme="gold",
        hook="Have an exam, interview, or hard conversation coming up? Never walk into it without this Quranic prayer.",
        verse_arabic="قَالَ رَبِّ اشْرَحْ لِي صَدْرِي  •  وَيَسِّرْ لِي أَمْرِي",
        verse_text="He said: My Lord, expand for me my chest, and ease for me my task.",
        verse_ref="Surah Taha 20:25–26",
        quran_ayahs=((20, 25), (20, 26)),
        quran_verse_key="20:25",
        body_segments=(
            "Prophet Moses did not first ask for the test to disappear. He asked for strength inside his chest.",
            "Preparation is your duty, but calm focus and clarity come only from Allah.",
            "Read these two short verses right before you open the exam paper or step into the room.",
        ),
        dhikr_intro_en="Begin every important task with these words of trust...",
        dhikr_arabic="بِسْمِ اللَّهِ، تَوَكَّلْتُ عَلَى اللَّهِ",
        dhikr_translation="In the name of Allah, I place my trust in Allah.",
        cta="Save this before your next exam or interview. Share it with a student who needs blessings today.",
        caption="The most powerful Quranic dua before an exam, interview, or difficult meeting. Surah Taha (20:25–26).",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranRecitation", "#MuslimStudents", "#DuaForExams", "#Tawakkul"),
    ),
    # --- 3. GENERAL: Allah Remembers You ---
    ContentTopic(
        id="remembering_allah_2_152",
        episode="EP. 03",
        category="Quran Reflection",
        theme="dawn",
        hook="Pause and think about this: the Creator of the entire universe promises to mention YOUR name.",
        verse_arabic="فَاذْكُرُونِي أَذْكُرْكُمْ وَاشْكُرُوا لِي وَلَا تَكْفُرُونِ",
        verse_text="So remember Me; I will remember you. And be grateful to Me and do not deny Me.",
        verse_ref="Surah Al-Baqarah 2:152",
        quran_ayahs=((2, 152),),
        quran_verse_key="2:152",
        body_segments=(
            "You do not need status, followers, or applause to be known where it truly matters.",
            "The moment your tongue moves in remembrance, the Lord of the Heavens remembers you.",
            "Even ten quiet seconds between errands can change the weight of your entire day.",
        ),
        dhikr_intro_en="Take five seconds right now and let your heart remember Him...",
        dhikr_arabic="سُبْحَانَ اللَّهِ وَبِحَمْدِهِ، سُبْحَانَ اللَّهِ الْعَظِيمِ",
        dhikr_translation="Glory and praise be to Allah; glory be to Allah the Almighty.",
        cta="Save this reminder for whenever you feel unseen. Share the goodness with a friend.",
        caption="You are never forgotten when you remember Allah. Surah Al-Baqarah (2:152).",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranRecitation", "#IslamicReminders", "#Dhikr", "#Faith"),
    ),
    # --- 4. SPECIFIC: Waking Up for the Dawn Prayer ---
    ContentTopic(
        id="fajr_discipline_29_69",
        episode="EP. 04",
        category="Dawn Habits",
        theme="dawn",
        hook="The hardest battle of your entire day happens before sunrise, when your alarm goes off for the dawn prayer.",
        verse_arabic="وَالَّذِينَ جَاهَدُوا فِينَا لَنَهْدِيَنَّهُمْ سُبُلَنَا ۚ وَإِنَّ اللَّهَ لَمَعَ الْمُحْسِنِينَ",
        verse_text="And those who strive for Us — We will surely guide them to Our ways. And indeed, Allah is with the doers of good.",
        verse_ref="Surah Al-Ankabut 29:69",
        quran_ayahs=((29, 69),),
        quran_verse_key="29:69",
        body_segments=(
            "Before work, phone notifications, or anyone else gets your energy, you chose Allah first.",
            "That single decision brings hidden blessings into your time, focus, and peace all day long.",
            "Even if you struggled this week, tomorrow morning is a fresh chance.",
        ),
        dhikr_intro_en="Ask Allah for strength to stay consistent in prayer...",
        dhikr_arabic="اللَّهُمَّ أَعِنِّي عَلَى ذِكْرِكَ وَشُكْرِكَ وَحُسْنِ عِبَادَتِكَ",
        dhikr_translation="O Allah, help me remember You, thank You, and worship You beautifully.",
        cta="Comment Ameen if you are aiming for the dawn prayer tomorrow. Share with a friend to motivate them.",
        caption="How Fajr quietly transforms your entire day. Surah Al-Ankabut (29:69).",
        hashtags=("#Islam", "#MuslimTikTok", "#Fajr", "#IslamicHabits", "#QuranRecitation", "#Barakah"),
    ),
    # --- 5. SPECIFIC: Parents & Hidden Blessings ---
    ContentTopic(
        id="parents_barakah_17_24",
        episode="EP. 05",
        category="Family & Blessings",
        theme="gold",
        hook="Want to know one of the fastest ways to invite lasting blessings into your provision and life?",
        verse_arabic="وَاخْفِضْ لَهُمَا جَنَاحَ الذُّلِّ مِنَ الرَّحْمَةِ وَقُل رَّبِّ ارْحَمْهُمَا كَمَا رَبَّيَانِي صَغِيرًا",
        verse_text="And lower to them the wing of humility out of mercy and say: My Lord, have mercy upon them as they brought me up when I was small.",
        verse_ref="Surah Al-Isra 17:24",
        quran_ayahs=((17, 24),),
        quran_verse_key="17:24",
        body_segments=(
            "We get so busy chasing the future that we forget the two people who quietly sacrificed for ours.",
            "Call your mother or father today. Speak softly, even when you are tired.",
            "A single sincere prayer from your parents can open doors no effort on earth could force open.",
        ),
        dhikr_intro_en="Make this Quranic prayer for your parents right now...",
        dhikr_arabic="رَبِّ ارْحَمْهُمَا كَمَا رَبَّيَانِي صَغِيرًا",
        dhikr_translation="My Lord, have mercy upon them both as they raised me when I was small.",
        cta="Send this to your siblings today and never take a single day with your parents for granted.",
        caption="A gentle reminder to check on your parents today and make dua for them. Surah Al-Isra (17:24).",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranRecitation", "#ParentsInIslam", "#Barakah", "#IslamicReminders"),
    ),
    # --- 6. SPECIFIC: Feeling Behind in Life / Career / Marriage ---
    ContentTopic(
        id="feeling_behind_93_3",
        episode="EP. 06",
        category="Life & Provision",
        theme="emerald",
        hook="If you feel like everyone around you is moving ahead in career or marriage while you feel stuck, listen.",
        verse_arabic="مَا وَدَّعَكَ رَبُّكَ وَمَا قَلَىٰ  •  وَلَسَوْفَ يُعْطِيكَ رَبُّكَ فَتَرْضَىٰ",
        verse_text="Your Lord has not abandoned you, nor is He displeased with you. And your Lord is going to give you until you are truly satisfied.",
        verse_ref="Surah Ad-Duha 93:3, 5",
        quran_ayahs=((93, 3), (93, 5)),
        quran_verse_key="93:3",
        body_segments=(
            "Social media shows everyone else's harvest, never the silent years of patience behind it.",
            "A delayed blessing is not a denied blessing. Allah is preparing you for what He wrote for you.",
            "What Allah decreed for you has your name on it, and no one else can ever take it.",
        ),
        dhikr_intro_en="Free your heart from comparison with these words of contentment...",
        dhikr_arabic="الْحَمْدُ لِلَّهِ عَلَى كُلِّ حَالٍ",
        dhikr_translation="All praise belongs to Allah in every single circumstance.",
        cta="Save this whenever you feel behind in life. Share it with someone working silently.",
        caption="What is written for you will never pass you by. Surah Ad-Duha (93:3, 5).",
        hashtags=("#Islam", "#MuslimTikTok", "#SurahAdDuha", "#Rizq", "#Sabr", "#QuranRecitation"),
    ),
    # --- 7. GENERAL: Trusting Allah When Plans Collapse ---
    ContentTopic(
        id="trust_when_lost_65_3",
        episode="EP. 07",
        category="Daily Deen",
        theme="emerald",
        hook="When every single plan falls apart and you have no idea what comes next, remember this promise.",
        verse_arabic="وَيَرْزُقْهُ مِنْ حَيْثُ لَا يَحْتَسِبُ ۚ وَمَن يَتَوَكَّلْ عَلَى اللَّهِ فَهُوَ حَسْبُهُ ۚ إِنَّ اللَّهَ بَالِغُ أَمْرِهِ ۚ قَدْ جَعَلَ اللَّهُ لِكُلِّ شَيْءٍ قَدْرًا",
        verse_text="And He will provide for him from where he does not expect. And whoever relies upon Allah — then He is sufficient for him. Indeed, Allah will accomplish His purpose. Allah has already set for everything a decreed extent.",
        verse_ref="Surah At-Talaq 65:3",
        quran_ayahs=((65, 3),),
        quran_verse_key="65:3",
        body_segments=(
            "You only see the closed door right in front of you. Allah sees the entire road ahead.",
            "He parted a sea when there was no bridge, and cooled a fire when there was no escape.",
            "Do your honest best, then hand the outcome back to the One who never fails.",
        ),
        dhikr_intro_en="Let go of the fear with this treasure from Paradise...",
        dhikr_arabic="لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ",
        dhikr_translation="There is no power and no strength except through Allah.",
        cta="Save this for uncertain crossroads. Share it with someone who needs courage today.",
        caption="When you have no map left, trust the One who owns the road. Surah At-Talaq (65:3).",
        hashtags=("#Islam", "#MuslimTikTok", "#Tawakkul", "#QuranRecitation", "#IslamicReminders", "#TrustAllah"),
    ),
    # --- 8. GENERAL: Returning After Mistakes ---
    ContentTopic(
        id="returning_to_allah_39_53",
        episode="EP. 08",
        category="Heart Reset",
        theme="midnight",
        hook="If guilt is whispering that you've made too many mistakes to come back to prayer, listen closely.",
        verse_arabic="قُلْ يَا عِبَادِيَ الَّذِينَ أَسْرَفُوا عَلَىٰ أَنفُسِهِمْ لَا تَقْنَطُوا مِن رَّحْمَةِ اللَّهِ ۚ إِنَّ اللَّهَ يَغْفِرُ الذُّنُوبَ جَمِيعًا ۚ إِنَّهُ هُوَ الْغَفُورُ الرَّحِيمُ",
        verse_text="Say: O My servants who have wronged themselves, do not despair of the mercy of Allah. Indeed, Allah forgives all sins. Indeed, it is He who is the Forgiving, the Merciful.",
        verse_ref="Surah Az-Zumar 39:53",
        quran_ayahs=((39, 53),),
        quran_verse_key="39:53",
        body_segments=(
            "Listen to what He still called you: 'My servants.' Even after the slips. Even after the falls.",
            "Guilt that brings you back to Allah is mercy. Shame that keeps you away from prayer is a trap.",
            "Wash up, pray two sincere units of prayer, and leave the past behind.",
        ),
        dhikr_intro_en="Turn back to the Most Merciful right now with these words...",
        dhikr_arabic="أَسْتَغْفِرُ اللَّهَ الْعَظِيمَ وَأَتُوبُ إِلَيْهِ",
        dhikr_translation="I seek forgiveness from Allah the Almighty and turn back to Him.",
        cta="Save this whenever you feel unworthy. Allah's mercy is always greater than your past.",
        caption="You are never too far gone to return to prayer. Surah Az-Zumar (39:53).",
        hashtags=("#Islam", "#MuslimTikTok", "#Tawbah", "#MercyOfAllah", "#QuranRecitation", "#Salah"),
    ),
    # --- 9. SPECIFIC: Phone / Doomscrolling Detox ---
    ContentTopic(
        id="digital_peace_13_28",
        episode="EP. 09",
        category="Phone Detox",
        theme="midnight",
        hook="Ever notice how scrolling for two hours leaves your mind exhausted, while two minutes of remembering Allah calms you?",
        verse_arabic="الَّذِينَ آمَنُوا وَتَطْمَئِنُّ قُلُوبُهُم بِذِكْرِ اللَّهِ ۗ أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ",
        verse_text="Those who believe and whose hearts find rest in the remembrance of Allah. Truly, in the remembrance of Allah do hearts find peace.",
        verse_ref="Surah Ar-Ra'd 13:28",
        quran_ayahs=((13, 28),),
        quran_verse_key="13:28",
        body_segments=(
            "We flood our eyes with endless noise and wonder why our souls feel restless.",
            "Try a sixty-second phone reset right after this video. Lock the screen and sit in stillness.",
            "Your heart was never built to find peace in a feed. It was built for its Creator.",
        ),
        dhikr_intro_en="Slow your breathing right now and repeat these timeless words...",
        dhikr_arabic="سُبْحَانَ اللَّهِ، وَالْحَمْدُ لِلَّهِ، وَلَا إِلَٰهَ إِلَّا اللَّهُ، وَاللَّهُ أَكْبَرُ",
        dhikr_translation="Glory be to Allah, all praise is to Allah, none is worthy of worship but Allah, and Allah is Greatest.",
        cta="Lock your phone for one minute after this video. Save this as your daily reset.",
        caption="Replace mindless scrolling with 60 seconds of dhikr and feel the shift. Surah Ar-Ra'd (13:28).",
        hashtags=("#Islam", "#MuslimTikTok", "#Dhikr", "#PeaceOfHeart", "#QuranRecitation", "#DigitalDetox"),
    ),
    # --- 10. GENERAL: Gratitude Multiplier ---
    ContentTopic(
        id="gratitude_multiplier_14_7",
        episode="EP. 10",
        category="Daily Deen",
        theme="gold",
        hook="Stop stressing over what's missing for one minute and realize what you are already standing inside.",
        verse_arabic="وَإِذْ تَأَذَّنَ رَبُّكُمْ لَئِن شَكَرْتُمْ لَأَزِيدَنَّكُمْ ۖ وَلَئِن كَفَرْتُمْ إِنَّ عَذَابِي لَشَدِيدٌ",
        verse_text="And remember when your Lord proclaimed: If you are grateful, I will surely increase you; but if you deny, indeed My punishment is severe.",
        verse_ref="Surah Ibrahim 14:7",
        quran_ayahs=((14, 7),),
        quran_verse_key="14:7",
        body_segments=(
            "Half the ordinary things you walk past today are answers to prayers you cried over years ago.",
            "Your breath, your eyesight, clean water, and the gift of faith in a chaotic world.",
            "Gratitude does not just soften your heart. It unlocks Allah's direct promise of increase.",
        ),
        dhikr_intro_en="Say it slowly today and truly feel it inside your chest...",
        dhikr_arabic="الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ",
        dhikr_translation="All praise and gratitude belong to Allah, Lord of all worlds.",
        cta="Comment one blessing you are grateful for today.",
        caption="You are living inside answers to old prayers. Surah Ibrahim (14:7) — gratitude multiplies barakah.",
        hashtags=("#Islam", "#MuslimTikTok", "#Alhamdulillah", "#Shukr", "#QuranRecitation", "#IslamicReminders"),
    ),
    # --- 11. GENERAL: Prophetic Character & Kind Speech ---
    ContentTopic(
        id="kind_speech_17_53",
        episode="EP. 11",
        category="Islamic Character",
        theme="dawn",
        hook="In a world addicted to sarcasm and winning arguments, gentle speech is a superpower.",
        verse_arabic="وَقُل لِّعِبَادِي يَقُولُوا الَّتِي هِيَ أَحْسَنُ ۚ إِنَّ الشَّيْطَانَ يَنزَغُ بَيْنَهُمْ ۚ إِنَّ الشَّيْطَانَ كَانَ لِلْإِنسَانِ عَدُوًّا مُّبِينًا",
        verse_text="And tell My servants to say that which is best. Indeed, Satan induces dissension among them. Indeed, Satan is ever, to mankind, a clear enemy.",
        verse_ref="Surah Al-Isra 17:53",
        quran_ayahs=((17, 53),),
        quran_verse_key="17:53",
        body_segments=(
            "Real strength in Islam is not having the sharpest comeback. It is controlling your tongue when you are angry.",
            "Before replying online or at home, pause for three seconds and ask: is it true, necessary, and kind?",
            "One gentle sentence can heal a heart and count as charity on your scale.",
        ),
        dhikr_intro_en="Ask Allah to beautify your character just as He beautified your creation...",
        dhikr_arabic="اللَّهُمَّ حَسِّنْ خُلُقِي",
        dhikr_translation="O Allah, make my character noble and beautiful.",
        cta="Share this as a reminder for all of us to guard our tongues today.",
        caption="Kind speech is charity. Real strength is controlling your tongue when tested. Surah Al-Isra (17:53).",
        hashtags=("#Islam", "#MuslimTikTok", "#Akhlaq", "#Sunnah", "#QuranRecitation", "#IslamicCharacter"),
    ),
    # --- 12. SPECIFIC: Late-Night / Delayed Prayer (Surah Al-Baqarah 2:186 — 100% comforting from first to last word) ---
    ContentTopic(
        id="dua_not_wasted_40_60",
        episode="EP. 12",
        category="Night Reminders",
        theme="midnight",
        hook="You whispered that same prayer for months, and tonight you almost gave up asking.",
        verse_arabic="وَإِذَا سَأَلَكَ عِبَادِي عَنِّي فَإِنِّي قَرِيبٌ ۖ أُجِيبُ دَعْوَةَ الدَّاعِ إِذَا دَعَانِ ۖ فَلْيَسْتَجِيبُوا لِي وَلْيُؤْمِنُوا بِي لَعَلَّهُمْ يَرْشُدُونَ",
        verse_text="And when My servants ask you concerning Me — indeed I am near. I respond to the call of the caller when they call upon Me. So let them respond to Me and believe in Me that they may be guided.",
        verse_ref="Surah Al-Baqarah 2:186",
        quran_ayahs=((2, 186),),
        quran_verse_key="2:186",
        body_segments=(
            "No tear on your prayer mat has ever fallen unnoticed.",
            "Sometimes the answer is already on its way, and sometimes it is shielding you from heartbreak you never saw.",
            "Keep raising your hands, even when your voice trembles and your words feel messy.",
        ),
        dhikr_intro_en="Call upon the Ever-Living tonight with the words our Prophet loved...",
        dhikr_arabic="يَا حَيُّ يَا قَيُّومُ بِرَحْمَتِكَ أَسْتَغِيثُ",
        dhikr_translation="O Ever-Living, O Sustainer, in Your mercy I seek relief.",
        cta="Share this with someone waiting on a breakthrough. May Allah answer your hidden prayers.",
        caption="No sincere dua is ever wasted. Surah Al-Baqarah (2:186) — indeed He is near.",
        hashtags=("#Islam", "#MuslimTikTok", "#Dua", "#Tahajjud", "#QuranRecitation", "#AllahIsNear"),
    ),
)


def get_topic_by_id(topic_id: str) -> ContentTopic:
    for topic in CURATED_TOPICS:
        if topic.id == topic_id:
            return topic
    available = ", ".join(t.id for t in CURATED_TOPICS)
    raise ValueError(f"Unknown topic id '{topic_id}'. Available: {available}")
