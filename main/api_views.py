from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from main.models import Project, SocialWork
from main.permissions import IsPortfolioOwnerOrEditorOrReadOnly
from main.serializers import ProjectSerializer, SocialWorkSerializer


@api_view(["GET", "HEAD", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsPortfolioOwnerOrEditorOrReadOnly])
def project_list(request):
    if request.method in ("GET", "HEAD"):
        projects = Project.objects.prefetch_related("starred_by").order_by("title", "id")
        title = request.query_params.get("title", "").strip()
        if title:
            projects = projects.filter(title__icontains=title)
        serializer = ProjectSerializer(
            projects, many=True, context={"request": request},
        )
        return Response(serializer.data)

    serializer = ProjectSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)

# Daftar dan tambah SocialWork, pencarian judul diproses lewat query parameter
@api_view(["GET", "HEAD", "POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsPortfolioOwnerOrEditorOrReadOnly])
def socialwork_list(request):
    if request.method in ("GET", "HEAD"):
        socialworks = SocialWork.objects.prefetch_related("starred_by").order_by("title", "id")
        title = request.query_params.get("title", "").strip()
        if title:
            socialworks = socialworks.filter(title__icontains=title)
        serializer = SocialWorkSerializer(
            socialworks, many=True, context={"request": request},
        )
        return Response(serializer.data)

    serializer = SocialWorkSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)

@api_view(["GET", "HEAD", "PUT", "PATCH", "DELETE"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsPortfolioOwnerOrEditorOrReadOnly])
def project_detail(request, project_id):
    project = get_object_or_404(
        Project.objects.prefetch_related("starred_by"), pk=project_id,
    )
    if request.method in ("GET", "HEAD"):
        serializer = ProjectSerializer(project, context={"request": request})
        return Response(serializer.data)

    if request.method == "DELETE":
        project.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = ProjectSerializer(
        project, data=request.data, partial=request.method == "PATCH",
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)

# Membaca, mengubah, atau menghapus satu SocialWork
@api_view(["GET", "HEAD", "PUT", "PATCH", "DELETE"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsPortfolioOwnerOrEditorOrReadOnly])
def socialwork_detail(request, socialwork_id):
    socialwork = get_object_or_404(
        SocialWork.objects.prefetch_related("starred_by"), pk=socialwork_id,
    )
    if request.method in ("GET", "HEAD"):
        serializer = SocialWorkSerializer(socialwork, context={"request": request})
        return Response(serializer.data)

    if request.method == "DELETE":
        socialwork.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = SocialWorkSerializer(
        socialwork, data=request.data, partial=request.method == "PATCH",
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)

@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def project_star(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.starred_by.filter(pk=request.user.pk).exists():
        project.starred_by.remove(request.user)
    else:
        project.starred_by.add(request.user)
    serializer = ProjectSerializer(project, context={"request": request})
    return Response(serializer.data)

# Toggle star SocialWork untuk pengguna yang sedang login
@api_view(["POST"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def socialwork_star(request, socialwork_id):
    socialwork = get_object_or_404(SocialWork, pk=socialwork_id)
    if socialwork.starred_by.filter(pk=request.user.pk).exists():
        socialwork.starred_by.remove(request.user)
    else:
        socialwork.starred_by.add(request.user)
    serializer = SocialWorkSerializer(socialwork, context={"request": request})
    return Response(serializer.data)
