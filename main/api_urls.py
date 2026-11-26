from django.urls import path
from main import api_views
from rest_framework.authtoken import views as authtoken_views

app_name = "api"

urlpatterns = [
    path("projects/", api_views.project_list, name="project-list"),
    path("projects/<int:project_id>/", api_views.project_detail, name="project-detail"),
    path("projects/<int:project_id>/star/", api_views.project_star, name="project-star"),
    path("socialworks/", api_views.socialwork_list, name="socialwork-list"),
    path("socialworks/<int:socialwork_id>/", api_views.socialwork_detail, name="socialwork-detail"),
    path("socialworks/<int:socialwork_id>/star/", api_views.socialwork_star, name="socialwork-star"),
    path(
        "auth/token/",
        authtoken_views.obtain_auth_token,
        name="api_token_auth",
    ),
    path("auth/logout/", api_views.api_logout, name="api_logout"),
]