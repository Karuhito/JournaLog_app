import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


@pytest.mark.django_db
class TestCustomUserAdmin:
  def test_add_user_from_admin_hashes_password(self, admin_client):
    # 管理画面のユーザー追加フォームから作成したユーザーのパスワードがハッシュ化されること
    response = admin_client.post(
      reverse("admin:accounts_customuser_add"),
      {
        "username": "adminmade",
        "usable_password": "true",
        "password1": "supersecret123",
        "password2": "supersecret123",
      },
    )

    assert response.status_code == 302
    user = User.objects.get(username="adminmade")
    assert user.password.startswith("pbkdf2_sha256$")
    assert user.check_password("supersecret123")

  def test_change_page_does_not_expose_password_hash(self, admin_client):
    # 編集画面にハッシュ文字列そのものが表示されないこと
    user = User.objects.create_user(username="target", password="supersecret123")

    response = admin_client.get(
      reverse("admin:accounts_customuser_change", args=[user.pk])
    )

    assert response.status_code == 200
    assert user.password not in response.content.decode()

  def test_password_lookup_is_not_allowed(self, admin_client):
    # URLのクエリでpasswordを使った絞り込みができないこと（ハッシュ推測の防止）
    response = admin_client.get(
      reverse("admin:accounts_customuser_changelist"),
      {"password__startswith": "pbkdf2_sha256$"},
    )

    assert response.status_code == 400
