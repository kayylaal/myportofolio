from django.contrib.auth.models import Group, User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from main.models import Project, SocialWork


class ProjectAPITest(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            username="owner", password="test-password", email="owner@example.com",
        )
        self.visitor = User.objects.create_user(
            username="visitor", password="test-password",
        )
        self.project = Project.objects.create(
            title="Portfolio", description="My website",
            link="https://example.com/", thumbnail="",
        )
        self.list_url = reverse("api:project-list")
        self.detail_url = reverse("api:project-detail", args=[self.project.pk])
        self.star_url = reverse("api:project-star", args=[self.project.pk])
        self.payload = {
            "title": "New project",
            "description": "A useful app",
            "link": "https://example.org/",
            "thumbnail": "",
        }

    def test_public_list_detail_and_search(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["id"], self.project.pk)
        self.assertEqual(response.data[0]["link"], "https://example.com/")
        self.assertEqual(
            self.client.get(self.detail_url).status_code, status.HTTP_200_OK,
        )
        self.assertEqual(
            len(self.client.get(self.list_url, {"title": "PORT"}).data), 1,
        )
        self.assertEqual(self.client.get(self.list_url, {"title": "absent"}).data, [])

    def test_owner_can_create_patch_and_delete(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        new_url = reverse("api:project-detail", args=[response.data["id"]])
        response = self.client.patch(new_url, {"title": "Changed"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["description"], "A useful app")
        self.assertEqual(self.client.delete(new_url).status_code, status.HTTP_204_NO_CONTENT)

    def test_non_owner_cannot_write(self):
        self.client.force_authenticate(user=self.visitor)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.patch(
            self.detail_url, {"title": "Changed"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(self.detail_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_patch_but_cannot_create_or_delete(self):
        editor = User.objects.create_user(username="editor", password="test-password")
        editor.groups.add(Group.objects.create(name="Editor"))
        self.client.force_authenticate(user=editor)

        response = self.client.patch(
            self.detail_url, {"title": "Edited by editor"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Edited by editor")
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.delete(self.detail_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_validation_and_star_toggle(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            self.list_url, {**self.payload, "title": "   "}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=self.visitor)
        response = self.client.post(self.star_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_starred"])
        response = self.client.post(self.star_url)
        self.assertFalse(response.data["is_starred"])

    def test_missing_project_returns_404(self):
        url = reverse("api:project-detail", args=[99999999])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_guest_cannot_write(self):
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_replace_with_put(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.put(self.detail_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "New project")

    def test_editor_can_put(self):
        editor = User.objects.create_user(username="put-editor", password="test-password")
        editor.groups.add(Group.objects.create(name="Editor"))
        self.client.force_authenticate(user=editor)
        response = self.client.put(self.detail_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_computed_fields_are_read_only(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(self.list_url, {
            **self.payload,
            "star_count": 99,
            "is_starred": True,
            "starred_by_names": "forged",
            "starred_by": [self.visitor.pk],
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["star_count"], 0)
        self.assertFalse(response.data["is_starred"])
        self.assertEqual(response.data["starred_by_names"], "")

    def test_wrong_method_returns_405(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_session_write_without_csrf_is_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="owner", password="test-password")
        response = client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_session_write_with_csrf_succeeds(self):
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="owner", password="test-password")
        page = client.get(self.list_url, HTTP_ACCEPT="text/html")
        self.assertEqual(page.status_code, status.HTTP_200_OK)
        token = client.cookies["csrftoken"].value
        response = client.post(
            self.list_url, self.payload, format="json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

# Memastikan kontrak API SocialWork, hak akses tiap peran, validasi, dan CSRF.
class SocialWorkAPITest(APITestCase):
    # Database test kosong, jadi grup Editor harus dibuat oleh test sendiri
    def setUp(self):
        self.owner = User.objects.create_superuser(
            username="owner", password="test-password", email="owner@example.com",
        )
        self.visitor = User.objects.create_user(
            username="visitor", password="test-password",
        )
        self.socialwork = SocialWork.objects.create(
            title="Volunteer", description="My volunteering experience",
            photo="", year=2024,
        )
        self.list_url = reverse("api:socialwork-list")
        self.detail_url = reverse("api:socialwork-detail", args=[self.socialwork.pk])
        self.star_url = reverse("api:socialwork-star", args=[self.socialwork.pk])
        self.payload = {
            "title": "New social work",
            "description": "An insightful volunteering",
            "photo": "",
            "year": 2025,
        }

    # Pastikan request yang ditolak tidak mengubah atau menambah data
    def test_public_list_detail_and_search(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["id"], self.socialwork.pk)
        self.assertEqual(
            self.client.get(self.detail_url).status_code, status.HTTP_200_OK,
        )
        self.assertEqual(
            len(self.client.get(self.list_url, {"title": "VOL"}).data), 1,
        )
        self.assertEqual(self.client.get(self.list_url, {"title": "absent"}).data, [])

    def test_owner_can_create_patch_and_delete(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        new_url = reverse("api:socialwork-detail", args=[response.data["id"]])
        response = self.client.patch(new_url, {"title": "Changed"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["description"], "An insightful volunteering")
        self.assertEqual(self.client.delete(new_url).status_code, status.HTTP_204_NO_CONTENT)

    def test_non_owner_cannot_write(self):
        self.client.force_authenticate(user=self.visitor)
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.patch(
            self.detail_url, {"title": "Changed"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(self.detail_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(SocialWork.objects.count(), 1)
        self.socialwork.refresh_from_db()
        self.assertEqual(self.socialwork.title, "Volunteer")

    def test_editor_can_patch_but_cannot_create_or_delete(self):
        editor = User.objects.create_user(username="editor", password="test-password")
        editor.groups.add(Group.objects.create(name="Editor"))
        self.client.force_authenticate(user=editor)

        response = self.client.patch(
            self.detail_url, {"title": "Edited by editor"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Edited by editor")
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.delete(self.detail_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(SocialWork.objects.count(), 1)
        self.socialwork.refresh_from_db()
        self.assertEqual(self.socialwork.title, "Edited by editor")

    def test_validation_and_star_toggle(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            self.list_url, {**self.payload, "title": "   "}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=self.visitor)
        response = self.client.post(self.star_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_starred"])
        response = self.client.post(self.star_url)
        self.assertFalse(response.data["is_starred"])

    def test_missing_socialwork_returns_404(self):
        url = reverse("api:socialwork-detail", args=[99999999])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_guest_cannot_write(self):
        response = self.client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.post(self.star_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(SocialWork.objects.count(), 1)

    def test_owner_can_replace_with_put(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.put(self.detail_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "New social work")

    def test_editor_can_put(self):
        editor = User.objects.create_user(username="put-editor", password="test-password")
        editor.groups.add(Group.objects.create(name="Editor"))
        self.client.force_authenticate(user=editor)
        response = self.client.put(self.detail_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_computed_fields_are_read_only(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(self.list_url, {
            **self.payload,
            "star_count": 99,
            "is_starred": True,
            "starred_by_names": "forged",
            "starred_by": [self.visitor.pk],
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["star_count"], 0)
        self.assertFalse(response.data["is_starred"])
        self.assertEqual(response.data["starred_by_names"], "")

    def test_wrong_method_returns_405(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.delete(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    # Login session sungguhan diperlukan agar pengujian ini benar-benar memeriksa CSRF
    def test_session_write_without_csrf_is_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="owner", password="test-password")
        response = client.post(self.list_url, self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_session_write_with_csrf_succeeds(self):
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="owner", password="test-password")
        page = client.get(self.list_url, HTTP_ACCEPT="text/html")
        self.assertEqual(page.status_code, status.HTTP_200_OK)
        token = client.cookies["csrftoken"].value
        response = client.post(
            self.list_url, self.payload, format="json", HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
