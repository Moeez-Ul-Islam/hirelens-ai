from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("candidates", views.CandidateViewSet, basename="candidate")
router.register("jobs", views.JobViewSet, basename="job")

candidate_list = views.CandidateViewSet.as_view({"get": "list", "post": "create"})
candidate_detail = views.CandidateViewSet.as_view(
    {"get": "retrieve", "patch": "partial_update", "put": "update", "delete": "destroy"})
candidate_upload = views.CandidateViewSet.as_view({"post": "upload"})
candidate_upload_presign = views.CandidateViewSet.as_view({"post": "upload_presign"})
candidate_upload_complete = views.CandidateViewSet.as_view({"post": "upload_complete"})
candidate_evaluate = views.CandidateViewSet.as_view({"post": "evaluate"})
candidate_download = views.CandidateViewSet.as_view({"get": "resume_download"})
job_list = views.JobViewSet.as_view({"get": "list", "post": "create"})
job_detail = views.JobViewSet.as_view(
    {"get": "retrieve", "patch": "partial_update", "put": "update", "delete": "destroy"})
job_matches = views.JobViewSet.as_view({"get": "matches"})
job_match = views.JobViewSet.as_view({"post": "match"})

# Every endpoint works with or without a trailing slash.
urlpatterns = [
    path("health", views.health),
    path("health/", views.health),
    path("auth/register", views.RegisterView.as_view()),
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login", views.LoginView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("auth/password-reset", views.PasswordResetRequestView.as_view()),
    path("auth/password-reset/", views.PasswordResetRequestView.as_view()),
    path("auth/password-reset/confirm", views.PasswordResetConfirmView.as_view()),
    path("auth/password-reset/confirm/", views.PasswordResetConfirmView.as_view()),
    path("auth/verify-email", views.EmailVerifyView.as_view()),
    path("auth/verify-email/", views.EmailVerifyView.as_view()),
    path("auth/me", views.me),
    path("auth/me/", views.me),
    path("dashboard", views.dashboard_stats),
    path("dashboard/", views.dashboard_stats),
    path("dashboard/stats", views.dashboard_stats),
    path("dashboard/stats/", views.dashboard_stats),
    path("settings", views.settings_view),
    path("settings/", views.settings_view),
    path("inbound/email", views.InboundEmailView.as_view()),
    path("inbound/email/", views.InboundEmailView.as_view()),
    path("internal/qstash/evaluate", views.QStashEvaluationView.as_view()),
    path("internal/qstash/evaluate/", views.QStashEvaluationView.as_view()),
    path("candidates", candidate_list),
    path("candidates/upload", candidate_upload),
    path("candidates/upload/", candidate_upload),
    path("candidates/upload/presign", candidate_upload_presign),
    path("candidates/upload/presign/", candidate_upload_presign),
    path("candidates/upload/complete", candidate_upload_complete),
    path("candidates/upload/complete/", candidate_upload_complete),
    path("candidates/<int:pk>", candidate_detail),
    path("candidates/<int:pk>/evaluate", candidate_evaluate),
    path("candidates/<int:pk>/evaluate/", candidate_evaluate),
    path("candidates/<int:pk>/resume/download", candidate_download),
    path("candidates/<int:pk>/resume/download/", candidate_download),
    path("jobs", job_list),
    path("jobs/<int:pk>", job_detail),
    path("jobs/<int:pk>/matches", job_matches),
    path("jobs/<int:pk>/match/<int:candidate_id>", job_match),
    path("jobs/<int:pk>/match/<int:candidate_id>/", job_match),
] + router.urls
