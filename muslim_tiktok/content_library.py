"""Verified, high-retention English Islamic content library.

Every Quranic reference and reminder here is grounded in authentic, verifiable
Surah/Ayah translations so AI never fabricates or misquotes scripture.
Each entry follows a proven short-form viral structure:
  1. Pattern-interrupt Hook (first 2 seconds — relatable Muslim struggle)
  2. Verified Anchor (authentic Quran verse with exact Surah:Ayah reference)
  3. Practical 3-Step / Micro-Action (immediately helpful in daily life)
  4. High-share CTA (save for hard days / share with someone who needs this)
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ContentTopic:
    """A verified English Islamic TikTok video concept."""

    id: str
    category: str
    theme: str  # "emerald", "midnight", "gold", "dawn"
    hook: str
    verse_text: str
    verse_ref: str
    quran_verse_key: str  # e.g. "94:5" for optional Quran.com API cross-check
    body_segments: tuple[str, ...]
    cta: str
    caption: str
    hashtags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def full_narration(self) -> str:
        """Full spoken script for TTS voiceover."""
        parts = [
            self.hook,
            f"Allah reminds us in {self.verse_ref}: {self.verse_text}",
            *self.body_segments,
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
        category="Mental Peace & Tawakkul",
        theme="emerald",
        hook="If your chest feels heavy right now, pause for 15 seconds.",
        verse_text="For indeed, with hardship will be ease. Indeed, with hardship will be ease.",
        verse_ref="Surah Ash-Sharh 94:5-6",
        quran_verse_key="94:5",
        body_segments=(
            "Notice Allah did not say ease comes only AFTER hardship.",
            "He said ease comes WITH the hardship — already woven into today.",
            "Right now, whisper 'Hasbunallahu wa ni'mal wakeel' and unclench your shoulders.",
            "You do not need to solve next year tonight. Just take the next sincere step.",
        ),
        cta="Save this for the days anxiety gets loud. Share it with a friend who needs peace.",
        caption="A 20-second reminder when your heart feels overwhelmed. With every hardship, Allah already placed ease.",
        hashtags=("#Islam", "#MuslimTikTok", "#QuranReminder", "#Tawakkul", "#IslamicReminders", "#MuslimMentalHealth"),
    ),
    ContentTopic(
        id="fajr_discipline_29_69",
        category="Fajr & Daily Habits",
        theme="dawn",
        hook="Why waking up for Fajr fixes more than just your morning.",
        verse_text="And those who strive for Us — We will surely guide them to Our ways.",
        verse_ref="Surah Al-Ankabut 29:69",
        quran_verse_key="29:69",
        body_segments=(
            "Before the world wakes up and demands your attention, you chose Allah first.",
            "Try this 3-step Fajr reset tonight: sleep 30 minutes earlier, put your phone across the room, and make wudu immediately.",
            "Even if you struggled yesterday, tonight is a clean slate.",
            "Barakah in your time starts with those two quiet rak'ahs before sunrise.",
        ),
        cta="Comment 'InshaAllah' if you're committing to Fajr tomorrow morning.",
        caption="How to build unshakable Fajr consistency starting tonight. Small sincere effort brings immense barakah.",
        hashtags=("#Fajr", "#MuslimHabits", "#IslamicProductivity", "#MuslimTikTok", "#Deen", "#Barakah"),
    ),
    ContentTopic(
        id="feeling_behind_2_286",
        category="Self-Worth & Patience",
        theme="midnight",
        hook="Stop comparing your timeline to everyone else's highlight reel.",
        verse_text="Allah does not burden a soul beyond that it can bear.",
        verse_ref="Surah Al-Baqarah 2:286",
        quran_verse_key="2:286",
        body_segments=(
            "Your rizq, your marriage, your career — none of it can ever miss you if it was written for you.",
            "Social media shows the harvest, never the silent tahajjud prayers behind it.",
            "Whenever envy creeps in, say 'Allahumma barik' for others — it cleans your heart immediately.",
            "Focus on obedience today, and leave the timing to Al-Wakeel.",
        ),
        cta="Save this whenever you feel behind in life. Send it to someone working silently.",
        caption="What is written for you will never pass you by. Protect your peace and trust Allah's timing.",
        hashtags=("#Tawakkul", "#Rizq", "#MuslimYouth", "#IslamicMotivation", "#Quran", "#Sabr"),
    ),
    ContentTopic(
        id="dua_not_wasted_2_186",
        category="Dua & Hope",
        theme="gold",
        hook="Think Allah isn't answering your dua? Read this closely.",
        verse_text="And when My servants ask you concerning Me — indeed I am near. I respond to the invocation of the supplicant when he calls upon Me.",
        verse_ref="Surah Al-Baqarah 2:186",
        quran_verse_key="2:186",
        body_segments=(
            "Notice Allah didn't even put 'Say' before 'I am near' — there is no barrier between you and Him.",
            "Every sincere dua is answered in one of three ways: given now, protecting you from harm you never saw, or stored as reward for the Hereafter.",
            "Never stop asking just because the answer looks delayed.",
            "Raise your hands tonight even if your words feel messy — He understands your heart.",
        ),
        cta="Share this with someone waiting on a breakthrough. May Allah answer your hidden duas.",
        caption="No sincere dua is ever wasted. Allah is closer to you than you realize.",
        hashtags=("#Dua", "#AllahIsNear", "#MuslimTikTok", "#IslamicQuotes", "#Faith", "#Tahajjud"),
    ),
    ContentTopic(
        id="returning_to_allah_39_53",
        category="Tawbah & Fresh Start",
        theme="emerald",
        hook="Shaytan's biggest lie? Telling you it's too late to come back to Allah.",
        verse_text="Say, O My servants who have transgressed against themselves, do not despair of the mercy of Allah. Indeed, Allah forgives all sins.",
        verse_ref="Surah Az-Zumar 39:53",
        quran_verse_key="39:53",
        body_segments=(
            "Guilt that pulls you toward Allah is mercy. Shame that pushes you away from prayer is a trap.",
            "Even if you slipped a hundred times, make wudu and pray two rak'ahs of tawbah right now.",
            "Allah loves the one who keeps turning back to Him.",
            "Your past is a lesson, not your identity.",
        ),
        cta="Save this reminder. Come back to Salah today — Allah's door is wide open.",
        caption="Never let guilt keep you away from prayer. Allah's mercy is always greater than your mistakes.",
        hashtags=("#Tawbah", "#MercyOfAllah", "#Islam", "#Salah", "#MuslimCommunity", "#QuranVerse"),
    ),
    ContentTopic(
        id="digital_peace_13_28",
        category="Focus & Mindfulness",
        theme="midnight",
        hook="Why scrolling for 2 hours leaves you exhausted, while 2 minutes of dhikr calms you.",
        verse_text="Unquestionably, by the remembrance of Allah hearts are assured.",
        verse_ref="Surah Ar-Ra'd 13:28",
        quran_verse_key="13:28",
        body_segments=(
            "Your feed floods your brain with noise, comparison, and urgency.",
            "Try the 60-second Dhikr Reset before touching your phone: 10x SubhanAllah, 10x Alhamdulillah, 10x Allahu Akbar.",
            "Watch how quickly your nervous system slows down when your heart reconnects to its Creator.",
            "Guard your eyes and your time — your peace is an amanah.",
        ),
        cta="Try the 60-second Dhikr Reset right after this video. Save to remember tomorrow.",
        caption="Replace doomscrolling with a 60-second dhikr reset and feel the difference in your heart.",
        hashtags=("#Dhikr", "#IslamicMindfulness", "#MuslimLifestyle", "#Quran", "#PeaceOfHeart", "#MuslimTikTok"),
    ),
    ContentTopic(
        id="gratitude_multiplier_14_7",
        category="Gratitude & Shukr",
        theme="gold",
        hook="The simplest Islamic habit that transforms your mindset in 7 days.",
        verse_text="If you are grateful, I will surely increase you in favor.",
        verse_ref="Surah Ibrahim 14:7",
        quran_verse_key="14:7",
        body_segments=(
            "Most of us pray hard for what's missing and forget the miracles we already live inside.",
            "Tonight before sleeping, name 3 specific blessings out loud and say Alhamdulillah for each one.",
            "Your eyesight, clean water, a roof, the gift of Iman — gratitude shifts your heart from scarcity to abundance.",
            "Shukr isn't just a feeling; it's a daily promise from Allah for increase.",
        ),
        cta="Drop one thing you're saying Alhamdulillah for today in the comments.",
        caption="Try naming 3 specific blessings every night before sleep. Gratitude unlocks barakah.",
        hashtags=("#Alhamdulillah", "#Shukr", "#Gratitude", "#IslamicHabits", "#MuslimTikTok", "#DailyReminder"),
    ),
    ContentTopic(
        id="speaking_kindly_17_53",
        category="Character & Akhlaq",
        theme="dawn",
        hook="One overlooked Sunnah that immediately elevates your character.",
        verse_text="And tell My servants to say that which is best.",
        verse_ref="Surah Al-Isra 17:53",
        quran_verse_key="17:53",
        body_segments=(
            "In a world addicted to sarcasm, gossip, and winning online arguments, gentle speech stands out.",
            "Before replying in anger — online or at home — pause for 5 seconds and ask: Is it true, necessary, and kind?",
            "A soft word can heal a relationship and earn you charity without spending a single dollar.",
            "Real strength in Islam is controlling your tongue when it's easiest to lose it.",
        ),
        cta="Share this as a reminder for all of us to guard our tongues today.",
        caption="Kind speech is charity. Real strength is controlling your tongue when you're tested.",
        hashtags=("#Akhlaq", "#Sunnah", "#IslamicCharacter", "#MuslimTikTok", "#Kindness", "#DeenOverDunya"),
    ),
)


def get_topic_by_id(topic_id: str) -> ContentTopic:
    for topic in CURATED_TOPICS:
        if topic.id == topic_id:
            return topic
    available = ", ".join(t.id for t in CURATED_TOPICS)
    raise ValueError(f"Unknown topic id '{topic_id}'. Available: {available}")
