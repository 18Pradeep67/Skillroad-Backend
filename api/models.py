# api/models.py
from django.db import models
from django.contrib.auth.models import User

# --- 1. User Profile Model ---
class UserProfile(models.Model):
    class ExperienceLevel(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    class LearningPace(models.TextChoices):
        CASUAL = 'CASUAL', 'Casual (1-4h/week)'
        REGULAR = 'REGULAR', 'Regular (5-9h/week)'
        INTENSE = 'INTENSE', 'Intense (10h+/week)'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    onboarding_completed = models.BooleanField(default=False)
    experience_level = models.CharField(max_length=20, choices=ExperienceLevel.choices, blank=True, null=True)
    learning_goal = models.CharField(max_length=100, blank=True, null=True)
    learning_pace = models.CharField(max_length=20, choices=LearningPace.choices, blank=True, null=True)
    
    total_points = models.IntegerField(default=0)
    level = models.IntegerField(default=1)

    completed_skills = models.ManyToManyField('Skill', blank=True, related_name='completed_by_users')

    def __str__(self):
        return self.user.username

# --- 2. Skill Model ---
class Skill(models.Model):
    class Difficulty(models.TextChoices):
        BEGINNER = 'BEGINNER', 'Beginner'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate'
        ADVANCED = 'ADVANCED', 'Advanced'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='roadmap_skills')
    order = models.IntegerField(default=1, help_text="The sequence of this skill in the user's roadmap")

    title = models.CharField(max_length=100)
    description = models.TextField()
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices)
    
    prerequisites = models.ManyToManyField('self', symmetrical=False, blank=True, related_name='unlocks')

    class Meta:
        ordering = ['user', 'order'] # Ensure skills are ordered correctly

    def __str__(self):
        return f"{self.user.username} - {self.order}: {self.title}"

# --- 3. Resource Model ---
class Resource(models.Model):
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField(max_length=200)
    url = models.URLField()
    resource_type = models.CharField(max_length=50, default='article')

    def __str__(self):
        return self.title

# --- 4. Quiz System Models ---
class Quiz(models.Model):
    skill = models.OneToOneField(Skill, on_delete=models.CASCADE, related_name='quiz')
    title = models.CharField(max_length=200)
    passing_score = models.IntegerField(default=70) # This is a percentage

    def __str__(self):
        return f"{self.skill.title} Quiz"

class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()

    def __str__(self):
        return self.text[:50] + "..."

class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.text