# api/gemini_service.py
import google.generativeai as genai
from django.conf import settings
import json
from urllib.parse import quote_plus

def generate_roadmap_skills(user_profile):
    """
    Calls the Gemini API to generate ONLY the skill roadmap.
    This is fast and reliable.
    """
    if not settings.GEMINI_API_KEY:
        raise Exception("GEMINI_API_KEY not configured in settings")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash') # Using your model

    prompt = f"""
    You are an expert career coach for a learning platform called SkillRoad.
    A new user has signed up. Generate a personalized learning roadmap for them.
    
    The user's profile is:
    - Goal: {user_profile.learning_goal}
    - Experience: {user_profile.experience_level}
    - Learning Pace: {user_profile.learning_pace}

    --- RULES ---
    1.  **Learning Pace and Roadmap Length:**
        - **Casual:** 4 skills.
        - **Regular:** 5-6 skills.
        - **Intense:** 6-7 skills.
    
    2.  **Output Format:**
        - Your response MUST be a valid JSON object.
        - The "roadmap" array MUST contain the specified number of skill objects.
        - Do NOT generate quizzes or resources. Just title, description, and difficulty.

    Here is the exact format:
    {{
      "roadmap": [
        {{
          "title": "Skill 1 (e.g., HTML & CSS)",
          "description": "Why this skill is important for their goal.",
          "difficulty": "BEGINNER"
        }},
        {{
          "title": "Skill 2 (e.g., JavaScript)",
          "description": "Why this skill is important for their goal.",
          "difficulty": "INTERMEDIATE"
        }}
        // (rest of the skills)
      ]
    }}
    """
    try:
        response = model.generate_content(prompt)
        json_response = response.text.strip().replace('```json', '').replace('```', '')
        data = json.loads(json_response)
        return data
    except Exception as e:
        print(f"Error calling Gemini API (generate_roadmap_skills): {e}")
        return None

def generate_quiz_for_skill(skill_title):
    """
    Generates a 4-question quiz for a single skill.
    """
    if not settings.GEMINI_API_KEY:
        raise Exception("GEMINI_API_KEY not configured in settings")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash')

    prompt = f"""
    You are a quiz generator. Create a quiz for the skill: "{skill_title}".
    
    RULES:
    1.  The quiz MUST have 4 questions.
    2.  Each question MUST have 4 options.
    3.  You MUST identify the "correct_answer" (as a string).
    
    Return ONLY a single JSON object in this exact format:
    {{
      "quiz": {{
        "title": "{skill_title} Quiz",
        "passing_score": 75,
        "questions": [
          {{
            "text": "What is...?",
            "options": ["Option A", "Option B", "Option C", "Option D"],
            "correct_answer": "Option B"
          }},
          // (3 more questions)
        ]
      }}
    }}
    """
    try:
        response = model.generate_content(prompt)
        json_response = response.text.strip().replace('```json', '').replace('```', '')
        data = json.loads(json_response)
        return data.get('quiz')
    except Exception as e:
        print(f"Error calling Gemini API (generate_quiz_for_skill): {e}")
        return None

def generate_resources_for_skill(skill_title):
    """
    Generates 3 learning resources for a single skill.
    """
    if not settings.GEMINI_API_KEY:
        raise Exception("GEMINI_API_KEY not configured in settings")

    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash')

    prompt = f"""
    You are a research assistant. Generate 3 learning resources for the skill: "{skill_title}".
    
    RULES:
    1.  Create 3 resources: 1 article, 1 video, and 1 project.
    2.  Do NOT generate fake URLs.
    3.  For "search_query", write the perfect Google search query.
    
    Return ONLY a single JSON object in this exact format:
    {{
      "resources": [
        {{
          "title": "Official {skill_title} Documentation",
          "type": "article",
          "search_query": "MDN Web Docs {skill_title}"
        }},
        {{
          "title": "{skill_title} Full Course",
          "type": "video",
          "search_query": "{skill_title} crash course for beginners youtube"
        }},
        {{
          "title": "Project: Build a {skill_title} App",
          "type": "project",
          "search_query": "beginner project ideas for {skill_title}"
        }}
      ]
    }}
    """
    try:
        response = model.generate_content(prompt)
        json_response = response.text.strip().replace('```json', '').replace('```', '')
        data = json.loads(json_response)
        return data.get('resources')
    except Exception as e:
        print(f"Error calling Gemini API (generate_resources_for_skill): {e}")
        return None