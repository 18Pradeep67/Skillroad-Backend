import json
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

# Import all your models
from .models import UserProfile, Skill, Quiz, Question, Choice

# --- Unit Tests ---
# We test services in isolation by "mocking" their dependencies.

class GeminiServiceUnitTests(TestCase):
    
    # api/tests.py

    @patch('api.gemini_service.genai.GenerativeModel')
    def test_generate_roadmap_skills_prompt(self, MockGenerativeModel):
        """
        Unit test to ensure the prompt sent to the AI is correct.
        """
        # 1. Setup
        mock_model_instance = MockGenerativeModel.return_value
        mock_model_instance.generate_content.return_value = MagicMock(text='{"roadmap": []}')
        
        mock_user = MagicMock(username='test')
        mock_profile = MagicMock(
            learning_goal="Test Goal",
            experience_level="BEGINNER",
            learning_pace="CASUAL",
            user=mock_user
        )

        # 2. Action
        from .gemini_service import generate_roadmap_skills
        generate_roadmap_skills(mock_profile)

        # 3. Assert
        self.assertTrue(mock_model_instance.generate_content.called)
        
        actual_prompt = mock_model_instance.generate_content.call_args[0][0]
        
        # Check if the user's details are in the prompt
        self.assertIn("Goal: Test Goal", actual_prompt)
        self.assertIn("Experience: BEGINNER", actual_prompt)
        self.assertIn("Learning Pace: CASUAL", actual_prompt)

        # --- FIX ---
        # Instead of one brittle check, let's check for the key concepts.
        # This is more robust against small formatting changes.
        self.assertIn("Casual", actual_prompt) 
        self.assertIn("4 skills", actual_prompt)
        # ----------------
    @patch('api.gemini_service.genai.GenerativeModel')
    def test_generate_roadmap_skills_parsing(self, MockGenerativeModel):
        """
        Unit test to ensure the service correctly parses the AI's JSON response.
        """
        # 1. Setup
        # Create a fake JSON response
        fake_json_string = """
        {
            "roadmap": [
                {"title": "Skill 1", "description": "Desc 1", "difficulty": "BEGINNER"}
            ]
        }
        """
        mock_model_instance = MockGenerativeModel.return_value
        mock_model_instance.generate_content.return_value = MagicMock(text=fake_json_string)
        mock_profile = MagicMock() # Profile content doesn't matter for this test

        # 2. Action
        from .gemini_service import generate_roadmap_skills
        data = generate_roadmap_skills(mock_profile)

        # 3. Assert
        # Check that the returned data is a Python dictionary, not a string
        self.assertIsInstance(data, dict)
        self.assertIn("roadmap", data)
        self.assertEqual(data["roadmap"][0]["title"], "Skill 1")


# --- API/Integration Tests ---
# We test the entire application flow by simulating web requests.

class AuthAPITests(TestCase):
    """
    Tests for the Registration and Login endpoints (unauthenticated).
    """
    def test_register_user_success(self):
        """
        Ensure we can create a new user and their profile.
        """
        url = reverse('register') 
        data = {
            "username": "testuser_unit",
            "email": "test@example.com",
            "password": "testpassword123"
        }
        
        response = self.client.post(url, data, format='json')
        
        # Check 1: Status code
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Check 2: User created in database
        self.assertTrue(User.objects.filter(username="testuser_unit").exists())
        
        # Check 3: Profile created and linked
        user = User.objects.get(username="testuser_unit")
        self.assertTrue(hasattr(user, 'profile'))
        self.assertEqual(user.profile.onboarding_completed, False)

    def test_register_user_duplicate_username(self):
        """
        Ensure we cannot create a user with a duplicate username.
        """
        # Create a user first
        User.objects.create_user(username="existing_user", password="pass")
        
        url = reverse('register')
        data = {
            "username": "existing_user", # This username already exists
            "email": "another@example.com",
            "password": "testpassword123"
        }
        
        response = self.client.post(url, data, format='json')
        
        # Check 1: Status code
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        # Check 2: Error message in response
        self.assertIn('username', response.data)

    def test_login_success(self):
        """
        Ensure a registered user can log in and get tokens.
        """
        User.objects.create_user(username="login_user", password="password123")
        
        url = reverse('token_obtain_pair') # This is the name for Login
        data = {"username": "login_user", "password": "password123"}
        
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_login_failure(self):
        """
        Ensure login fails with an incorrect password.
        """
        User.objects.create_user(username="login_user", password="password123")
        
        url = reverse('token_obtain_pair')
        data = {"username": "login_user", "password": "WRONG_password"}
        
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AppAPITests(TestCase):
    """
    Tests for the main app logic (authenticated endpoints).
    """
    
    def setUp(self):
        # This function runs before every test in this class
        self.user = User.objects.create_user(username='testuser', password='password123')
        self.profile = UserProfile.objects.create(user=self.user)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user) # Log in as this user

    @patch('api.views.generate_roadmap_skills') # Mock the AI call
    def test_onboarding_success(self, mock_generate_skills):
        """
        Ensure the onboarding endpoint saves data and creates skills.
        """
        # 1. Setup
        # Fake AI response
        mock_generate_skills.return_value = {
            "roadmap": [
                {"title": "Skill 1", "description": "Desc 1", "difficulty": "BEGINNER"},
                {"title": "Skill 2", "description": "Desc 2", "difficulty": "BEGINNER"}
            ]
        }
        
        url = reverse('onboarding')
        data = {
            "experience_level": "BEGINNER",
            "learning_goal": "Test",
            "learning_pace": "CASUAL"
        }
        
        # 2. Action
        response = self.client.put(url, data, format='json')
        
        # 3. Assert
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Refresh profile data from database
        self.profile.refresh_from_db() 
        self.assertEqual(self.profile.learning_goal, "Test")
        self.assertEqual(self.profile.onboarding_completed, True)
        
        # Check that the skills were created
        self.assertEqual(Skill.objects.filter(user=self.user).count(), 2)

    def test_roadmap_skill_status_logic(self):
        """
        Ensure the roadmap correctly shows 'locked' and 'available' status.
        """
        # 1. Setup
        skill1 = Skill.objects.create(user=self.user, order=1, title="Skill 1")
        skill2 = Skill.objects.create(user=self.user, order=2, title="Skill 2")
        
        url = reverse('roadmap-list')
        
        # 2. Action (Round 1)
        response = self.client.get(url)
        
        # 3. Assert (Round 1)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]['title'], "Skill 1")
        self.assertEqual(response.data[0]['status'], "available") # Skill 1 is available
        self.assertEqual(response.data[1]['status'], "locked")    # Skill 2 is locked

        # 4. Action (Round 2) - Complete Skill 1
        self.profile.completed_skills.add(skill1)
        
        response_2 = self.client.get(url)
        
        # 5. Assert (Round 2)
        self.assertEqual(response_2.data[0]['status'], "completed") # Skill 1 is completed
        self.assertEqual(response_2.data[1]['status'], "available") # Skill 2 is now available

    @patch('api.views.generate_quiz_for_skill')
    def test_quiz_generation_on_demand(self, mock_generate_quiz):
        """
        Ensure a quiz is generated if one doesn't exist.
        """
        # 1. Setup
        skill = Skill.objects.create(user=self.user, order=1, title="Skill 1")
        self.assertEqual(Quiz.objects.count(), 0) # No quiz exists
        
        # Fake AI response
        mock_generate_quiz.return_value = {
            "title": "Skill 1 Quiz", "passing_score": 75,
            "questions": [
                {"text": "Q1", "options": ["A", "B"], "correct_answer": "A"}
            ]
        }
        
        url = reverse('get-quiz', kwargs={'id': skill.id})
        
        # 2. Action
        response = self.client.get(url)
        
        # 3. Assert
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(Quiz.objects.count(), 1) # Quiz was created
        self.assertEqual(Question.objects.count(), 1)
        self.assertEqual(Choice.objects.count(), 2)
        self.assertEqual(response.data['skill_name'], 'Skill 1')

    def test_quiz_completion_scoring(self):
        """
        Ensure the quiz scoring logic is correct.
        """
        # 1. Setup (Create a full quiz manually)
        skill = Skill.objects.create(user=self.user, order=1, title="Skill 1")
        quiz = Quiz.objects.create(skill=skill, title="Test Quiz", passing_score=75) # Pass = 3/4
        
        q1 = Question.objects.create(quiz=quiz, text="Q1")
        Choice.objects.create(question=q1, text="A", is_correct=True) # index 0
        Choice.objects.create(question=q1, text="B", is_correct=False)
        
        q2 = Question.objects.create(quiz=quiz, text="Q2")
        Choice.objects.create(question=q2, text="A", is_correct=False)
        Choice.objects.create(question=q2, text="B", is_correct=True) # index 1
        
        q3 = Question.objects.create(quiz=quiz, text="Q3")
        Choice.objects.create(question=q3, text="A", is_correct=True) # index 0
        Choice.objects.create(question=q3, text="B", is_correct=False)
        
        q4 = Question.objects.create(quiz=quiz, text="Q4")
        Choice.objects.create(question=q4, text="A", is_correct=False)
        Choice.objects.create(question=q4, text="B", is_correct=False)
        Choice.objects.create(question=q4, text="C", is_correct=True) # index 2

        url = reverse('complete-quiz', kwargs={'id': skill.id})
        
        # 2. Action (Fail the quiz)
        fail_answers = {"answers": [0, 0, 0, 0]} # 2/4 correct (50%)
        response_fail = self.client.post(url, fail_answers, format='json')
        
        # 3. Assert (Fail)
        self.assertEqual(response_fail.status_code, status.HTTP_200_OK)
        self.assertEqual(response_fail.data['score'], 2)
        self.assertFalse(self.profile.completed_skills.filter(id=skill.id).exists()) # Not completed
        
        # 4. Action (Pass the quiz)
        pass_answers = {"answers": [0, 1, 0, 2]} # 4/4 correct (100%)
        response_pass = self.client.post(url, pass_answers, format='json')
        
        # 5. Assert (Pass)
        self.assertEqual(response_pass.status_code, status.HTTP_200_OK)
        self.assertEqual(response_pass.data['score'], 4)
        self.assertTrue(self.profile.completed_skills.filter(id=skill.id).exists()) # Is completed


# api/tests.py

class SettingsAPITests(TestCase):
    """
    Tests for the Settings page endpoints (authenticated).
    """
    def setUp(self):
        # We must create a user and log in first
        self.user = User.objects.create_user(username='testuser', password='password123')
        self.profile = UserProfile.objects.create(user=self.user, onboarding_completed=True)
        
        # Skill is needed for the reset test
        self.skill = Skill.objects.create(user=self.user, order=1, title="Test Skill")

        self.client = APIClient()
        self.client.force_authenticate(user=self.user) # Log in as this user

    def test_update_user_profile_success(self):
        """
        Ensure PUT /api/users/me/ correctly updates the user.
        """
        url = reverse('current-user')
        data = {
            "username": "new_username",
            "email": "new@email.com"
        }
        
        response = self.client.put(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Refresh the user object from the database
        self.user.refresh_from_db()
        
        self.assertEqual(self.user.username, "new_username")
        self.assertEqual(self.user.email, "new@email.com")

    def test_change_password_success(self):
        """
        Ensure POST /api/auth/change-password/ successfully changes the password.
        """
        url = reverse('change-password')
        data = {
            "current_password": "password123", # The correct original password
            "new_password": "new_secure_password"
        }
        
        response = self.client.put(url, data, format='json') # Use .put()        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Check if the new password actually works
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("new_secure_password"))

    def test_change_password_fail_wrong_current(self):
        """
        Ensure changing password fails with the wrong current password.
        """
        url = reverse('change-password')
        data = {
            "current_password": "WRONG_PASSWORD",
            "new_password": "new_secure_password"
        }
        
        response = self.client.put(url, data, format='json') # Use .put()        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('current_password', response.data)

    def test_reset_progress_success(self):
        """
        Ensure POST /api/reset-progress/ deletes skills and resets onboarding.
        """
        # Verify the skill and profile state *before* the test
        self.assertEqual(Skill.objects.filter(user=self.user).count(), 1)
        self.assertEqual(self.profile.onboarding_completed, True)
        
        url = reverse('reset-progress')
        response = self.client.post(url, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify the state *after* the test
        self.profile.refresh_from_db()
        self.assertEqual(Skill.objects.filter(user=self.user).count(), 0)
        self.assertEqual(self.profile.onboarding_completed, False)

    @patch('api.views.genai.GenerativeModel') # Mock the AI
    def test_ai_chat_success(self, mock_genai):
        """
        Ensure POST /api/chat/ returns a mocked AI response.
        """
        # Setup the mock
        mock_model_instance = mock_genai.return_value
        mock_model_instance.generate_content.return_value = MagicMock(text="This is a test response.")
        
        url = reverse('ai-chat')
        data = {"message": "Hello"}
        
        response = self.client.post(url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['response'], "This is a test response.")