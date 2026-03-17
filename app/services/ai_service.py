from typing import Optional
from app.core.config import settings


class AIService:
    """AI-powered features: question generation, lesson summaries, student analysis."""

    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY

    async def generate_questions(
        self,
        subject: str,
        topic: str,
        difficulty: str = "medium",
        count: int = 5,
        question_type: str = "mcq",
    ) -> list:
        """Generate quiz questions using AI."""
        
        difficulty_map = {"easy": "سهل", "medium": "متوسط", "hard": "صعب"}
        diff_ar = difficulty_map.get(difficulty, "متوسط")

        prompt = f"""أنت معلم مصري خبير في مادة {subject}.
أنشئ {count} أسئلة {question_type} عن موضوع "{topic}" بمستوى صعوبة {diff_ar}.

لكل سؤال قدم:
1. نص السؤال
2. 4 اختيارات (أ، ب، ج، د)
3. الإجابة الصحيحة
4. شرح مختصر للإجابة

أجب بصيغة JSON كالتالي:
[
  {{
    "question_text": "نص السؤال",
    "options": ["أ) ...", "ب) ...", "ج) ...", "د) ..."],
    "correct_answer": "أ",
    "explanation": "الشرح"
  }}
]"""

        if not self.api_key:
            # Return sample questions when no API key is configured
            return self._generate_sample_questions(subject, topic, count)

        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key)
            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
            )
            import json
            content = response.choices[0].message.content
            try:
                parsed = json.loads(content)
            except Exception:
                # Sometimes the model includes prose around JSON.
                import re
                match = re.search(r"\{.*\}|\[.*\]", content, re.S)
                if match:
                    try:
                        parsed = json.loads(match.group(0))
                    except Exception:
                        parsed = None
                else:
                    parsed = None

            if isinstance(parsed, list):
                return parsed
            if isinstance(parsed, dict):
                if "questions" in parsed and isinstance(parsed["questions"], list):
                    return parsed["questions"]
                # Accept open format object with keys as question entries
                return self._generate_sample_questions(subject, topic, count)

            return self._generate_sample_questions(subject, topic, count)
        except Exception as e:
            print(f"AI Error: {e}")
            return self._generate_sample_questions(subject, topic, count)

    async def summarize_lesson(self, content: str, language: str = "ar") -> str:
        """Summarize a lesson's content."""
        lang_instruction = "باللغة العربية" if language == "ar" else "in English"

        prompt = f"""لخّص المحتوى التعليمي التالي {lang_instruction} في نقاط مرتبة ومختصرة:

{content}

قدم الملخص في شكل نقاط واضحة ومنظمة."""

        if not self.api_key:
            return f"ملخص تجريبي للمحتوى: {content[:200]}..."

        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key)
            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5,
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"AI Error: {e}")
            return f"ملخص تجريبي: {content[:200]}..."

    async def analyze_student_performance(self, results: list) -> dict:
        """Analyze student quiz results and provide insights."""
        if not results:
            return {"analysis": "لا توجد بيانات كافية للتحليل", "recommendations": []}

        total_score = sum(r.get("score", 0) for r in results)
        total_possible = sum(r.get("total_marks", 100) for r in results)
        percentage = (total_score / total_possible * 100) if total_possible > 0 else 0

        analysis = {
            "total_quizzes": len(results),
            "average_percentage": round(percentage, 1),
            "level": "ممتاز" if percentage >= 85 else "جيد جداً" if percentage >= 70 else "جيد" if percentage >= 55 else "يحتاج تحسين",
            "recommendations": [],
        }

        if percentage < 55:
            analysis["recommendations"].append("يُنصح بمراجعة الدروس السابقة وحل تمارين إضافية")
            analysis["recommendations"].append("حاول حضور الحصص المباشرة للتفاعل مع المدرس")
        elif percentage < 70:
            analysis["recommendations"].append("مستواك جيد! حاول التركيز على النقاط الصعبة")
        else:
            analysis["recommendations"].append("أداء ممتاز! استمر على هذا المستوى")

        return analysis

    def _generate_sample_questions(self, subject: str, topic: str, count: int) -> list:
        """Generate sample questions when no AI API is available."""
        questions = []
        for i in range(count):
            questions.append({
                "question_text": f"سؤال {i+1} عن {topic} في مادة {subject}",
                "options": [
                    f"أ) الاختيار الأول",
                    f"ب) الاختيار الثاني",
                    f"ج) الاختيار الثالث",
                    f"د) الاختيار الرابع",
                ],
                "correct_answer": "أ",
                "explanation": f"شرح الإجابة الصحيحة لسؤال {i+1}",
            })
        return questions


ai_service = AIService()
