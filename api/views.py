# api/views.py

from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
import google.generativeai as genai
from django.conf import settings
from django.http import Http404
import json

from .models import UserProfile, Skill, Resource, Quiz, Question, Choice
from .gemini_service import generate_roadmap_skills, generate_resources_for_skill, generate_quiz_for_skill
from .serializers import (
    UserSerializer, UserProfileSerializer, CurrentUserSerializer,
    DashboardStatsSerializer, SkillSerializer, SkillDetailSerializer,
    QuizSerializer, ChangePasswordSerializer
)
from .models import UserProfile, Skill, Resource, Quiz, Question, Choice
from urllib.parse import quote_plus


# --- Auth & Onboarding Views ---

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = UserSerializer

# api/views.py (REPLACE the old OnboardingView)

# Make sure these models are imported at the top of api/views.py
from .models import UserProfile, Skill, Quiz, Question, Choice

class OnboardingView(generics.UpdateAPIView):
    queryset = UserProfile.objects.all()
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated] 

    def get_object(self):
        return self.request.user.profile

    def perform_update(self, serializer):
        user_profile = serializer.save(onboarding_completed=True)
        
        # --- NEW: Call the simpler roadmap generator ---
        roadmap_data = generate_roadmap_skills(user_profile)

        if roadmap_data:
            try:
                for index, skill_data in enumerate(roadmap_data.get('roadmap', [])):
                    # Create the Skill, but no quiz or resources
                    Skill.objects.create(
                        user=self.request.user,
                        order=index + 1, 
                        title=skill_data.get('title'),
                        description=skill_data.get('description'),
                        difficulty=skill_data.get('difficulty', 'BEGINNER')
                    )
            except Exception as e:
                print(f"Error parsing and saving roadmap skills: {e}")

                
class CurrentUserView(generics.RetrieveUpdateAPIView):
    """
    Handles GET /api/users/me/ (Get user data)
    Handles PUT /api/users/me/ (Update user data)
    """
    serializer_class = CurrentUserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

# --- Dashboard View ---

class DashboardStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        profile = user.profile
        
        total_skills = Skill.objects.filter(user=user).count()
        completed_skills = profile.completed_skills.count()
        
        in_progress_skills = 0
        if completed_skills > 0 and completed_skills < total_skills:
             in_progress_skills = 1
        elif completed_skills == 0 and total_skills > 0:
            in_progress_skills = 1 
        else:
            in_progress_skills = 0 

        completion_percentage = 0
        if total_skills > 0:
            completion_percentage = int((completed_skills / total_skills) * 100)

        data = {
            'total_skills': total_skills,
            'completed_skills': completed_skills,
            'in_progress_skills': in_progress_skills,
            'completion_percentage': completion_percentage
        }
        
        serializer = DashboardStatsSerializer(data)
        return Response(serializer.data)

# --- Roadmap & Skill Views ---

class RoadmapListView(generics.ListAPIView):
    """
    Powers the /api/roadmap/ endpoint.
    """
    serializer_class = SkillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user).order_by('order')

    def get_serializer_context(self):
        return {'request': self.request}


class SkillListView(generics.ListAPIView):
    """
    Powers the /api/skills/ endpoint.
    """
    serializer_class = SkillSerializer 
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user).order_by('order')

    def get_serializer_context(self):
        return {'request': self.request}


class SkillDetailView(generics.RetrieveAPIView):
    """
    Powers the /api/skills/<id>/ endpoint.
    Returns one skill and its resources.
    IF resources don't exist, it generates them.
    """
    serializer_class = SkillDetailSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field='id'
    
    def get_queryset(self):
        return Skill.objects.filter(user=self.request.user)
    
    def get_serializer_context(self):
        return {'request': self.request}

    def get_object(self):
        # Get the skill normally
        skill = super().get_object()
        
        # Check if resources exist
        if not skill.resources.exists():
            # --- NEW: Generate resources on-demand ---
            print(f"No resources found for '{skill.title}'. Generating...")
            resources_data = generate_resources_for_skill(skill.title)
            
            if resources_data:
                for res_data in resources_data:
                    search_query = res_data.get('search_query')
                    google_search_url = f"https://www.google.com/search?q={quote_plus(search_query)}"
                    
                    Resource.objects.create(
                        skill=skill,
                        title=res_data.get('title'),
                        url=google_search_url,
                        resource_type=res_data.get('type', 'article')
                    )
        
        return skill # Return the skill (now with resources)
# --- Quiz Views ---

class QuizGetView(generics.RetrieveAPIView):
    """
    Powers GET /api/skills/<id>/quiz/
    Fetches the quiz for a specific skill.
    IF the quiz doesn't exist, it generates it.
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = QuizSerializer
    
    def get_object(self):
        skill_id = self.kwargs['id']
        user = self.request.user
        skill = get_object_or_404(Skill, user=user, id=skill_id)
        
        # Try to get the quiz
        try:
            return skill.quiz
        except Quiz.DoesNotExist:
            # --- NEW: Generate quiz on-demand ---
            print(f"No quiz found for '{skill.title}'. Generating...")
            quiz_data = generate_quiz_for_skill(skill.title)
            
            if not quiz_data:
                # AI call failed
                raise Http404("Could not generate quiz.")
            
            # Create the Quiz
            new_quiz = Quiz.objects.create(
                skill=skill,
                title=quiz_data.get('title'),
                passing_score=quiz_data.get('passing_score', 75)
            )
            
            # Create Questions and Choices
            for question_data in quiz_data.get('questions', []):
                new_question = Question.objects.create(
                    quiz=new_quiz,
                    text=question_data.get('text')
                )
                correct_answer = question_data.get('correct_answer')
                for option_text in question_data.get('options', []):
                    Choice.objects.create(
                        question=new_question,
                        text=option_text,
                        is_correct=(option_text == correct_answer)
                    )
            
            return new_quiz

class QuizCompleteView(APIView):
    """
    Powers POST /api/skills/<id>/complete/
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        try:
            skill = Skill.objects.get(user=request.user, id=id)
            quiz = skill.quiz
        except (Skill.DoesNotExist, Quiz.DoesNotExist):
            return Response({"error": "Quiz not found"}, status=status.HTTP_404_NOT_FOUND)

        answers = request.data.get('answers', [])
        questions = quiz.questions.all().order_by('id') 
        
        total_questions = questions.count()

        if len(answers) != total_questions:
            return Response({"error": "Invalid number of answers submitted"}, status=status.HTTP_400_BAD_REQUEST)

        score = 0
        
        for i, question in enumerate(questions):
            user_answer_index = answers[i] 
            
            if user_answer_index is None or user_answer_index == -1:
                continue 

            choices = question.choices.all().order_by('id')
            correct_index = -1
            for j, choice in enumerate(choices):
                if choice.is_correct:
                    correct_index = j
                    break
            
            if user_answer_index == correct_index:
                score += 1
        
        percentage_score = 0
        if total_questions > 0:
            percentage_score = int((score / total_questions) * 100)
        
        if percentage_score >= quiz.passing_score:
            profile = request.user.profile
            profile.completed_skills.add(skill)

        return Response({'score': score}, status=status.HTTP_200_OK)

# --- Settings Views ---

class ChangePasswordView(generics.UpdateAPIView):
    """
    Powers POST /api/auth/change-password/
    """
    serializer_class = ChangePasswordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = self.get_serializer(data=request.data, context={'request': request})
        
        if serializer.is_valid():
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            return Response({"message": "Password changed successfully"}, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ResetProgressView(APIView):
    """
    Powers POST /api/reset-progress/
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        profile = user.profile
        
        Skill.objects.filter(user=user).delete()
        profile.completed_skills.clear()
        
        profile.onboarding_completed = False
        profile.experience_level = None
        profile.learning_goal = None
        profile.learning_pace = None
        profile.save()
        
        return Response({"message": "Progress reset successfully"}, status=status.HTTP_200_OK)


# --- AI Chat View ---

class AIChatView(APIView):
    """
    Powers POST /api/chat/
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user_message = request.data.get('message')
        if not user_message:
            return Response({"error": "Message is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-2.5-flash')
            
            profile = request.user.profile
            learning_goal = profile.learning_goal or "general topics"
            
            prompt = f"""
            You are a helpful AI learning assistant for a platform called SkillRoad.
            The user you are talking to has a learning goal of: "{learning_goal}".
            
            Keep your answers concise, encouraging, and focused on their learning goal.
            
            User's question: "{user_message}"
            """
            
            response = model.generate_content(prompt)
            
            return Response({'response': response.text}, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"Error in AIChatView: {e}")
            return Response({"response": "Sorry, I'm having trouble connecting right now."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)