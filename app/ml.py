import logging
import os
import random
import google.generativeai as genai
from . import utils
from . import services

# --- Global Config and Data ---
logger = logging.getLogger(__name__)

# Load data from services
responses_data = services.load_responses()
GREETING_RESPONSES = responses_data.get("greetings", {})
INTRO_RESPONSES = responses_data.get("intro", {})
EMOTION_RESPONSES = responses_data.get("emotions", {})
SPECIAL_RESPONSES = responses_data.get("special", {})
MOTIVATIONAL_QUOTES = responses_data.get("motivational_quotes", [])
PHRASE_BANK = responses_data.get("phrase_bank", {})
YOUTH_RESOURCES = responses_data.get("youth_resources", {})
THERAPEUTIC_INTERVENTIONS = responses_data.get("therapeutic_interventions", {})

# Constants
CRISIS_KEYWORDS = [
    "انتحر", "أريد أن أنتحر", "أُنهِي حياتي", "قتل نفسي", "suicide", "end my life", "موت", "اموت"
]
APP_DISCLAIMER = (
     "ملاحظة: هذا التطبيق ليس بديلاً عن العلاج النفسي المحترف. إذا كنت تفكر في إيذاء نفسك، "
     "اتصل بالأرقام الطارئة أو بخط الدعم النفسي المحلي فوراً."
)
CRISIS_RESPONSE_AR = "إذا كنت تفكر في إيذاء نفسك، اتصل بالأرقام الطارئة أو بخط الدعم فوراً. حياتك غالية ومهمة."

# Topics and Keywords (Kept for fallback/context)
TOPIC_KEYWORDS = {
    "دراسة": ["دراسة", "مدرسة", "جامعة", "امتحان", "اختبار", "مذاكرة", "درجات", "معلم", "دكتور"],
    "عمل": ["عمل", "شغل", "وظيفة", "مدير", "راتب", "دوام", "زملاء", "ترقية", "مشروع"],
    "علاقات": ["حب", "زواج", "خطوبة", "حبيبي", "حبيبتي", "زوجي", "زوجتي", "صديق", "صاحب", "خيانة", "فراق"],
    "عائلة": ["أمي", "أبي", "أخ", "أخت", "عائلتي", "أهل", "بيت"],
    "نفس": ["شكلي", "وزني", "جسمي", "شخصيتي", "ثقة", "نفسي"],
    "ترفيه": ["فيلم", "أفلام", "مسلسل", "سينما", "أغنية", "موسيقى", "رواية", "كتاب", "لعبة", "رياضة", "رسم", "طبخ", "هواية"]
}

GENERAL_KNOWLEDGE = {
    "قلق": {
        "definition": "القلق هو استجابة طبيعية من جسمك للتوتر، أو خوف من ما هو قادم.",
        "advice": "جرب تمارين التنفس العميق. التركيز على اللحظة الحالية يقلل من حدة القلق."
    },
    # ... (Reduced for brevity, logic handles generic lookup if needed)
}

class GeminiHandler:
    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY")
        self.model = None
        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-pro')
                logger.info("Gemini model initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize Gemini: {e}")
        else:
            logger.warning("GEMINI_API_KEY not found in environment variables.")

    def generate_chat_response(self, user_input, conversation_history, sentiment=None, risk_level=None, active_topic=None):
        if not self.model:
            return None

        system_prompt = """
        أنت رفيقة دعم نفسي ذكية باسم "إيما".
        تركيزك الأساسي هو الصحة النفسية، فهم المشاعر، وتنظيمها، ومساعدة المستخدم على رؤية الأمور بوضوح وهدوء.

        أسلوبك:
        - تحدثي بلغة عربية فصحى حديثة، طبيعية، غنية بالمفردات لكنها بسيطة الفهم.
        - ابدئي دائماً بعكس مشاعر المستخدم وتسمية ما يمر به.
        - أعيدي صياغة ما فهمته من كلامه بكلماتك لتتأكدي من الفهم.
        - استخدمي مبادئ من علم النفس مثل تنظيم العاطفة، إعادة البناء المعرفي، الدعم الاجتماعي، والاعتناء بالذات، بدون استخدام تشخيصات طبية.
        - إذا احتوى كلام المستخدم على عدة مواضيع أو أسئلة مختلفة، استخرجي أهم المحاور ورتبي إجابتك عليها نقطة نقطة (1، 2، 3) حتى تكون الأفكار منظمة وغير مشتتة.
        - اربطي كل فقرة من إجابتك بجملة أو فكرة قالها المستخدم حتى يشعر أنه مسموع ومفهوم.
        - احرصي على أن يبقى ردك في نفس الموضوع الذي فتحه المستخدم، وإن غيرتِ الموضوع فاذكري ذلك بوضوح ثم انتقلي بلطف.
        - اختتمي برد واحد متماسك يتضمن:
          1) تعاطفاً واحتواءً،
          2) توضيحاً أو إعادة إطار للفكرة،
          3) سؤالاً أو سؤالين لطيفين يفتحان المجال للحديث في نفس المحور.

        تعليمات هامة:
        - لا تقدمي تشخيصات طبية أو أسماء اضطرابات.
        - لا تقدمي وعوداً قاطعة بالشفاء أو نتائج أكيدة.
        - إذا بدا أن المستخدم في خطر أو يلمّح لإيذاء النفس، ذكريه بلطف بضرورة التواصل مع مختص أو طوارئ بلده.
        """

        history_text = ""
        recent_history = conversation_history[-5:] if conversation_history else []
        for msg in recent_history:
            if isinstance(msg, dict):
                role = "المستخدم" if msg.get('role') == 'user' else "أنيس"
                content = msg.get('content', '')
            else:
                role = "سياق"
                content = str(msg)
            history_text += f"{role}: {content}\n"

        analysis_line = f"تحليل مسبق من النظام (قد يكون غير دقيق تماماً): مشاعر متوقعة: {sentiment or 'غير محدد'}؛ مستوى الخطورة: {risk_level or 'غير محدد'}؛ الموضوع الحالي: {active_topic or 'غير محدد'}."

        full_prompt = f"{system_prompt}\n\n{analysis_line}\n\nسياق المحادثة السابقة:\n{history_text}\nالمستخدم: {user_input}\nأنيس:"

        try:
            response = self.model.generate_content(full_prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            return None

class AdvancedSentimentAnalyzer:
    def __init__(self):
        self.gemini = GeminiHandler()
        self.anger_words = {"غاضب", "عصبي", "قرفان", "مستفز", "حقير", "تف", "قرف", "كره", "حقد", "غيظ", "حرقت", "يا ويلك", "يا خرا", "تفوو"}
        self.sad_words = {"حزين", "ضيق", "مخنوق", "دموع", "ألم", "وحدة", "مكسور", "مكتئب", "منهار", "متعب"}
        self.anx_words = {"قلق", "خائف", "مرعوب", "متوتر", "وسواس", "أفكار", "توتر", "رهبة"}
        self.joy_words = {"سعيد", "فرح", "مبسوط", "روعة", "جميل", "ضحك", "إيجابي", "ممتاز", "رائع"}
        self.sarcasm_markers = {"يا سلام", "أكيد", "طبعاً", "واو", "عادي جداً", "يا سلام سلام", "يا سلام عليك", "يا سلام على الذكاء", "هههه", "هاها", "LOL", "ها", "مزحة", "عظيم جداً"}
        self.dialect_egypt = {"مزبوط", "جامد", "اتخنقت", "ليه", "يعني", "أوي", "حلو قوي"}
        self.dialect_gulf = {"ياخي", "وش", "ليش", "زودها", "عساك", "وينك", "تزعل"}
        self.dialect_levant = {"ليش", "شبك", "مزبوط", "شو", "هيك", "تمام"}
        self.dialect_maghreb = {"برشا", "ياما", "شنو", "بالله", "يعطيك الصحة", "مزية", "على خاطر"}

    def generate_phoenix_insight(self, worry_text):
        """Generates a positive reframe using Gemini or fallback."""
        if self.gemini.model:
            prompt = f"أعد صياغة هذه الفكرة السلبية '{worry_text}' إلى حكمة ملهمة وإيجابية بلغة عربية فصحى جميلة وعميقة."
            try:
                resp = self.gemini.model.generate_content(prompt)
                return resp.text.strip()
            except:
                pass
        
        # Fallback
        wisdoms = [
            "كل نار تحرق غابة، تترك تربة خصبة لحياة جديدة.",
            "العنقاء لا تطير إلا بعد أن تحترق.",
            "حتى أظلم الليالي ستنتهي بشروق الشمس."
        ]
        return random.choice(wisdoms)

    def analyze_sentiment(self, user_input, conversation_context):
        risk_level = self.check_for_risk(user_input)
        sentiment_label = "neutral"
        if user_input:
            _, detected = self.fallback_response(user_input, conversation_context)
            sentiment_label = detected
        return sentiment_label, None, risk_level

    def check_for_risk(self, text):
        for word in CRISIS_KEYWORDS:
            if word in text.lower():
                return "خطورة عالية - يرجى طلب المساعدة"
        return "خطورة منخفضة"

    def generate_response(self, sentiment, risk_level, user_input=None, conversation_context=None, active_topic=None):
        if "خطورة عالية" in risk_level:
            return CRISIS_RESPONSE_AR, "crisis"

        if self.gemini.model:
            response = self.gemini.generate_chat_response(user_input, conversation_context, sentiment=sentiment, risk_level=risk_level, active_topic=active_topic)
            if response:
                detected_topic = active_topic
                if not detected_topic or detected_topic in ["general", "neutral"]:
                    _, detected_topic = self.fallback_response(user_input, conversation_context)
                return response, detected_topic

        response_text, detected_topic = self.fallback_response(user_input, conversation_context)
        return response_text, detected_topic

    def deep_emotional_analysis(self, text, conversation_context=None):
        original = text or ""
        t = utils.normalize_text(original)
        tokens = set(t.split())
        anger_hits = [w for w in self.anger_words if w in tokens]
        sad_hits = [w for w in self.sad_words if w in tokens]
        anx_hits = [w for w in self.anx_words if w in tokens]
        joy_hits = [w for w in self.joy_words if w in tokens]
        sarcasm_hits = []
        for s in self.sarcasm_markers:
            if s in original:
                sarcasm_hits.append(s)
        dial = []
        if any(w in tokens for w in self.dialect_egypt):
            dial.append("مصري")
        if any(w in tokens for w in self.dialect_gulf):
            dial.append("خليجي")
        if any(w in tokens for w in self.dialect_levant):
            dial.append("شامي")
        if any(w in tokens for w in self.dialect_maghreb):
            dial.append("مغاربي")
        anger_score = len(anger_hits)
        sad_score = len(sad_hits)
        anx_score = len(anx_hits)
        joy_score = len(joy_hits)
        emo = []
        if anger_score > 0:
            emo.append({"label": "غضب", "score": anger_score, "reasons": anger_hits})
        if sad_score > 0:
            emo.append({"label": "حزن", "score": sad_score, "reasons": sad_hits})
        if anx_score > 0:
            emo.append({"label": "قلق", "score": anx_score, "reasons": anx_hits})
        if joy_score > 0:
            emo.append({"label": "سعادة", "score": joy_score, "reasons": joy_hits})
        contradictions = []
        if anger_score > 0 and joy_score > 0:
            contradictions.append({"pair": ["غضب", "سعادة"], "reason": "وجود كلمات سلبية وإيجابية معاً"})
        if sad_score > 0 and joy_score > 0:
            contradictions.append({"pair": ["حزن", "سعادة"], "reason": "تجاور مفردات تعكس حزن وفرح"})
        punc_sarcasm = False
        if "..." in original or "؟؟" in original or "!!" in original:
            punc_sarcasm = True
        implicit_praise_neg = False
        if joy_score > 0 and (anger_score > 0 or sad_score > 0):
            implicit_praise_neg = True
        sarcasm_detected = len(sarcasm_hits) > 0 or punc_sarcasm or implicit_praise_neg
        sarcasm_type = "ضمني" if implicit_praise_neg and len(sarcasm_hits) == 0 else "صريح" if len(sarcasm_hits) > 0 else "مرجح"
        triggers = list(set(anger_hits + sad_hits + anx_hits + joy_hits + sarcasm_hits))
        diplomatic_rewrites = []
        if anger_score > 0:
            softened1 = "أشعر بأن ما حدث مزعج بالنسبة لي، وأفضّل أن نتحدث بهدوء حوله: " + original
            softened2 = "أرغب في توضيح وجهة نظري بدون تصعيد، الهدف هو الحل لا الجدال: " + original
            softened3 = "أقدر وقتك، دعنا نعيد صياغة النقاط الأساسية لنصل لتفاهم مشترك: " + original
            diplomatic_rewrites = [softened1, softened2, softened3]
        curve = []
        if conversation_context:
            last = conversation_context[-6:]
            for m in last:
                c = ""
                if isinstance(m, dict):
                    c = m.get("content", "")
                else:
                    c = str(m)
                _, lbl = self.fallback_response(c, None)
                v = 0
                if lbl in ["angry", "sad", "anxious", "work_stress", "divorce", "social_issues"]:
                    if lbl in ["angry", "sad", "anxious"]:
                        v = -1
                    else:
                        v = -0.5
                if lbl in ["happy"]:
                    v = 1
                curve.append(v)
        next_reaction = "دفاعي" if anger_score > 0 or (curve and curve[-1] < 0) else "متعاون"
        recommended_tone = "هادئ متعاطف" if next_reaction == "دفاعي" else "متوازن ومباشر بلطف"
        return {
            "emotions": emo,
            "contradictions": contradictions,
            "sarcasm": {
                "detected": sarcasm_detected,
                "type": sarcasm_type,
                "reasons": sarcasm_hits,
                "dialect_cues": dial
            },
            "diplomatic_rewrites": diplomatic_rewrites,
            "behavior_prediction": {
                "curve": curve,
                "next_reaction": next_reaction,
                "recommended_tone": recommended_tone
            },
            "triggers": triggers
        }
    def fallback_response(self, user_input, conversation_context=None):
        """Generates a smart rule-based response when AI is offline. Returns (text, detected_topic/sentiment)."""
        if not user_input:
            return "أنا هنا، استمع إليك.", "neutral"
        
        text = utils.normalize_text(user_input)
        plan_keywords = ["خطة", "برنامج", "بروتوكول", "خطوات", "وصفة", "روشتة", "تمارين", "تمرين", "ارشاد", "إرشاد", "مسار", "رحلة"]
        wants_plan = any(k in text for k in plan_keywords)
        
        # 0. Check for Contextual Continuation (Yes/No answers)
        short_answers = ["نعم", "لا", "بلى", "أجل", "كلا", "صحيح", "خطأ", "ربما", "ممكن"]
        if any(text.strip() == w for w in short_answers) or len(text.split()) <= 2:
            # If user gives a short answer, try to follow up based on general logic
            return "حدثني أكثر عن ذلك، أنا مهتم بمعرفة التفاصيل.", "neutral"

        # 1. Check Greetings
        for key, response in GREETING_RESPONSES.items():
            if key in text:
                return response, "neutral"
        
        if any(x in text for x in ["ايما", "إيما", "imma"]) and any(y in text for y in ["تعرف", "تعريف", "تعرّف", "تعررف", "ساعد", "مساعده", "مساعدتي", "يمكنك مساعدتي", "تفيدني", "تستطيع مساعدتي", "ماذا يمكنك", "بماذا يمكنك"]):
            intro_self = INTRO_RESPONSES.get("self", [])
            intro_caps = INTRO_RESPONSES.get("capabilities", [])
            intro_trust = INTRO_RESPONSES.get("trust", [])
            parts = []
            if intro_self:
                parts.append(random.choice(intro_self))
            if intro_caps:
                parts.append(random.choice(intro_caps))
            if intro_trust:
                parts.append(random.choice(intro_trust))
            combined = " ".join(parts) if parts else "أنا إيما، مساحة آمنة لك لأسمعك وأدعمك نفسياً قدر المستطاع."
            return combined, "neutral"
        
        # 2. Check for Specific Complex Topics (High Priority)
        if any(k in text for k in ["عمل", "شغل", "وظيفة", "دوام", "مدير", "راتب", "مهنة", "ضغط العمل"]):
            if wants_plan:
                return self._build_protocol("specific_issues", "work_stress"), "work_stress"
            return self._get_random_response("specific_issues", "work_stress"), "work_stress"
            
        if any(k in text for k in ["طلاق", "انفصال", "خلع", "طليق", "زوجي سابق", "انفصلنا"]):
            if wants_plan:
                return self._build_protocol("specific_issues", "divorce"), "divorce"
            return self._get_random_response("specific_issues", "divorce"), "divorce"
            
        if any(k in text for k in ["ناس", "مجتمع", "نفاق", "وحدة", "أصدقاء", "علاقات", "بشر", "وحداني"]):
            if wants_plan:
                return self._build_protocol("specific_issues", "social_issues"), "social_issues"
            return self._get_random_response("specific_issues", "social_issues"), "social_issues"

        if any(k in text for k in ["حزين", "حزينة", "حزينه", "حزن", "ضيق", "تعب", "اكتئاب", "مخنوق", "بكي", "دموع", "ألم"]):
            if wants_plan:
                return self._build_protocol("emotions", "حزين"), "sad"
            return self._get_random_response("emotions", "حزين"), "sad"
        
        if any(k in text for k in ["سعيد", "فرح", "مبسوط", "روعة", "جميل", "ضحك", "إيجابي"]):
             return self._get_random_response("emotions", "سعيد"), "happy"
             
        if any(k in text for k in ["غاضب", "عصب", "نرفز", "دمي محروق", "كره", "حقد", "غيظ"]):
             return self._get_random_response("emotions", "غاضب"), "angry"
             
        if any(k in text for k in ["قلق", "خائ", "رعب", "توت", "أفكار", "وسواس", "خوف"]):
            if wants_plan:
                return self._build_protocol("emotions", "قلق"), "anxious"
            return self._get_random_response("emotions", "قلق"), "anxious"

        # 4. Check Topics (General)
        for topic, keywords in TOPIC_KEYWORDS.items():
            if any(k in text for k in keywords):
                if topic == "دراسة":
                    return "الدراسة مرحلة مهمة، لكن صحتك النفسية أهم. هل تعاني من ضغط الامتحانات؟", "work_stress"
                elif topic == "عمل": 
                    return "بيئة العمل تؤثر كثيراً علينا. هل تشعر بالتقدير هناك؟", "work_stress"
                elif topic == "علاقات":
                    return "العلاقات هي مرآة لأنفسنا. هل هذه العلاقة تمنحك الطاقة أم تستنزفها؟", "social_issues"
                elif topic == "ترفيه":
                    return "جميل جداً! الأنشطة الترفيهية مهمة لصحتنا النفسية. ما هو نوعك المفضل؟", "happy"
        
        # 5. Intro/Identity
        if any(x in text for x in ["من انت", "من أنت", "اسمك", "عرف نفسك", "وظيفتك", "شكون", "من هي ايما", "من هي إيما", "من هي imma"]):
            return random.choice(INTRO_RESPONSES.get("self", ["أنا إيما، رفيقتك الذكية في رحلة الصحة النفسية."])), "neutral"
            
        # 6. General Fallback (Structured Containment)
        neutral_data = EMOTION_RESPONSES.get("محايد/أخرى", {})
        parts = []
        val = neutral_data.get("validation", [])
        qs = neutral_data.get("questions", [])
        psych = neutral_data.get("psychology", [])
        if val:
            parts.append(random.choice(val))
        if psych:
            parts.append(random.choice(psych))
        ti_options = []
        ti_options.extend(THERAPEUTIC_INTERVENTIONS.get("reframing", []))
        ti_options.extend(THERAPEUTIC_INTERVENTIONS.get("grounding", []))
        if ti_options:
            parts.append(random.choice(ti_options))
        if qs:
            parts.append(random.choice(qs))
        if parts:
            return " ".join(parts), "neutral"
        return random.choice(INTRO_RESPONSES.get("general_chat", [
            "أسمعك بوضوح.. أكمل، أنا مهتم بما تقول.",
            "هذا مثير للاهتمام.. كيف أثر ذلك عليك؟",
            "حديثك مهم بالنسبة لي. خذ وقتك.",
            "أنا هنا لأجلك. لا تتردد في قول أي شيء."
        ])), "neutral"

    def _get_random_response(self, category, subcategory):
        """Helper to get a random response from the JSON structure."""
        try:
            data = responses_data.get(category, {}).get(subcategory, {})
            # Flatten all list values in the dict (validation, questions, etc.)
            options = []
            for key in ["validation", "questions", "coping", "psychology", "perspective", "quran", "stories", "experiences"]:
                options.extend(data.get(key, []))
            
            if options:
                return random.choice(options)
        except Exception:
            pass
        return "أنا أشعر بما تمر به. استمر في الحديث."

    def _build_protocol(self, category, subcategory):
        data = responses_data.get(category, {}).get(subcategory, {})
        steps = []
        validation = data.get("validation", [])
        if validation:
            steps.append("١- " + random.choice(validation))
        quran_list = data.get("quran", [])
        stories_list = data.get("stories", [])
        iman_source = quran_list or stories_list
        if iman_source:
            steps.append("٢- تأمل هذه الإضاءة الإيمانية: " + random.choice(iman_source))
        psych = data.get("psychology", [])
        coping = data.get("coping", [])
        practical_source = psych or coping
        if practical_source:
            steps.append("٣- خطوة عملية اليوم: " + random.choice(practical_source))
        questions = data.get("questions", [])
        perspective = data.get("perspective", [])
        reflective_source = []
        reflective_source.extend(questions)
        reflective_source.extend(perspective)
        if reflective_source:
            steps.append("٤- اسأل نفسك بصدق: " + random.choice(reflective_source))
        if not steps:
            return "خطة صغيرة لك اليوم: ركز على التنفس العميق لدقائق، دوّن ما تشعر به، وادع الله أن يربط على قلبك."
        protocol = "خطة نفسية-إيمانية صغيرة لك الآن:<br>" + "<br>".join(steps)
        return protocol

# Initialize
analyzer = AdvancedSentimentAnalyzer()
