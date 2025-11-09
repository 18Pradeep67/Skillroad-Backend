# api/serializers.py

from rest_framework import serializers
from django.contrib.auth.models import User
from .models import UserProfile, Skill, Resource, Quiz, Question, Choice

# --- User & Profile Serializers ---

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['experience_level', 'learning_goal', 'learning_pace', 'onboarding_completed']

class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(required=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'profile']
        extra_kwargs = {'password': {'write_only': True}}

    def create(self, validated_data):
        profile_data = validated_data.pop('profile', {})
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        UserProfile.objects.create(user=user, **profile_data)
        return user

class CurrentUserSerializer(serializers.ModelSerializer):
    onboarding_completed = serializers.BooleanField(source='profile.onboarding_completed', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'onboarding_completed']

    def update(self, instance, validated_data):
        instance.username = validated_data.get('username', instance.username)
        instance.email = validated_data.get('email', instance.email)
        instance.save()
        return instance

# --- Skill & Resource Serializers ---

class ResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resource
        fields = ['id', 'title', 'url', 'resource_type']

class SkillSerializer(serializers.ModelSerializer):
    """
    Base serializer for skills. Includes a dynamic 'status' field.
    Used for both /api/roadmap/ and /api/skills/
    """
    status = serializers.SerializerMethodField()
    prerequisites = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = Skill
        # --- FIX: Was 'name', now 'title' ---
        fields = ['id', 'title', 'description', 'status', 'order', 'prerequisites']
    
    def get_status(self, obj):
        user = self.context['request'].user
        profile = user.profile
        
        if profile.completed_skills.filter(id=obj.id).exists():
            return 'completed'
        
        if obj.order == 1:
            return 'available'
            
        previous_skill = Skill.objects.filter(user=user, order=obj.order - 1).first()
        
        if not previous_skill:
            return 'available'

        if not profile.completed_skills.filter(id=previous_skill.id).exists():
            return 'locked'
        
        return 'available'

class SkillDetailSerializer(SkillSerializer):
    """
    Serializer for the /api/skills/<id>/ page.
    Inherits from SkillSerializer and adds the 'resources' list.
    """
    resources = ResourceSerializer(many=True, read_only=True)
    
    class Meta:
        model = Skill
        # --- FIX: Was 'name', now 'title' ---
        fields = ['id', 'title', 'description', 'status', 'resources']


# --- Dashboard Serializer ---

class DashboardStatsSerializer(serializers.Serializer):
    total_skills = serializers.IntegerField()
    completed_skills = serializers.IntegerField()
    in_progress_skills = serializers.IntegerField()
    completion_percentage = serializers.IntegerField()

# --- Quiz Serializers ---

class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ['text']


class QuestionSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()
    question = serializers.CharField(source='text')
    class Meta:
        model = Question
        fields = ['id', 'question', 'options'] 

    def get_options(self, obj):
        choices = obj.choices.all().order_by('id')
        return [choice.text for choice in choices]


class QuizSerializer(serializers.ModelSerializer):
    questions = QuestionSerializer(many=True, read_only=True)
    skill_id = serializers.IntegerField(source='skill.id')
    # This was already correct, using 'skill.title'
    skill_name = serializers.CharField(source='skill.title') 

    class Meta:
        model = Quiz
        fields = ['skill_id', 'skill_name', 'questions']

# --- Settings Serializers ---

class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)

    def validate_current_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is not correct")
        return value