# api/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='change-password'),

    # User & Onboarding
    path('onboarding/', views.OnboardingView.as_view(), name='onboarding'),
    path('users/me/', views.CurrentUserView.as_view(), name='current-user'), # Handles GET and PUT
    path('reset-progress/', views.ResetProgressView.as_view(), name='reset-progress'),

    # Dashboard
    path('dashboard/stats/', views.DashboardStatsView.as_view(), name='dashboard-stats'),

    # Roadmap & Skills
    path('roadmap/', views.RoadmapListView.as_view(), name='roadmap-list'),
    path('skills/', views.SkillListView.as_view(), name='skill-list'),
    path('skills/<int:id>/', views.SkillDetailView.as_view(), name='skill-detail'),

    # Quiz
    path('skills/<int:id>/quiz/', views.QuizGetView.as_view(), name='get-quiz'),
    path('skills/<int:id>/complete/', views.QuizCompleteView.as_view(), name='complete-quiz'),
    
    # AI Chat
    path('chat/', views.AIChatView.as_view(), name='ai-chat'),
]