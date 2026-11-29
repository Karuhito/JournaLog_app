from datetime import timedelta

import pytest
from axes.models import AccessAttempt
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from accounts.ip import get_client_ip

User = get_user_model()

LOGIN_URL = "/accounts/login/"
PASSWORD = "correct-pass-123"
FAILURE_LIMIT = 5


@pytest.fixture
def user(db):
  return User.objects.create_user(username="victim", password=PASSWORD)


def post_login(client, password: str, ip: str = "203.0.113.1", username: str = "victim", xff: str | None = None):
  # Renderのプロキシが X-Forwarded-For の右端に接続元IPを付け足す状況を再現する
  header = xff if xff is not None else ip
  return client.post(
    LOGIN_URL,
    {"username": username, "password": password},
    HTTP_X_FORWARDED_FOR=header,
  )


def fail_login(client, times: int, **kwargs) -> None:
  for i in range(times):
    post_login(client, f"wrong-{i}", **kwargs)


# --- ロックの基本動作 ---

def test_locked_after_failure_limit(client, user):
  # 5回失敗すると、正しいパスワードでもログインできない
  fail_login(client, FAILURE_LIMIT)

  response = post_login(client, PASSWORD)

  assert response.status_code == 429
  assert not response.wsgi_request.user.is_authenticated


def test_not_locked_before_failure_limit(client, user):
  # 4回までの失敗なら、正しいパスワードでログインできる
  fail_login(client, FAILURE_LIMIT - 1)

  response = post_login(client, PASSWORD)

  assert response.status_code == 302
  assert response.wsgi_request.user.is_authenticated


def test_success_resets_failure_count(client, user):
  # ログインに成功すると失敗回数がリセットされ、また4回までは失敗できる
  fail_login(client, FAILURE_LIMIT - 1)
  post_login(client, PASSWORD)
  client.post(reverse("accounts:logout"))

  fail_login(client, FAILURE_LIMIT - 1)
  response = post_login(client, PASSWORD)

  assert response.wsgi_request.user.is_authenticated


def test_lock_expires_after_cooloff(client, user):
  # 15分たつとロックが解除される
  fail_login(client, FAILURE_LIMIT)
  AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))

  response = post_login(client, PASSWORD)

  assert response.wsgi_request.user.is_authenticated


def test_lockout_page_is_japanese(client, user):
  fail_login(client, FAILURE_LIMIT)

  response = post_login(client, PASSWORD)

  assert "ログインが一時的に制限されています" in response.content.decode()


# --- ロックの単位（ユーザー名 + IP の組み合わせ） ---

def test_same_user_from_other_ip_is_not_locked(client, user):
  # 攻撃者のIPでロックされても、本人の別IPからはログインできる
  fail_login(client, FAILURE_LIMIT, ip="203.0.113.1")

  response = post_login(client, PASSWORD, ip="198.51.100.7")

  assert response.wsgi_request.user.is_authenticated


def test_other_user_from_same_ip_is_not_locked(client, user):
  User.objects.create_user(username="other", password=PASSWORD)
  fail_login(client, FAILURE_LIMIT, ip="203.0.113.1")

  response = post_login(client, PASSWORD, ip="203.0.113.1", username="other")

  assert response.wsgi_request.user.is_authenticated


def test_spoofed_left_xff_does_not_bypass_lock(client, user):
  # 攻撃者がX-Forwarded-Forの左側を毎回変えて送っても、右端（Renderが付けた値）は同じなのでロックされる
  for i in range(FAILURE_LIMIT):
    post_login(client, f"wrong-{i}", xff=f"10.0.0.{i}, 203.0.113.1")

  response = post_login(client, PASSWORD, xff="10.0.0.99, 203.0.113.1")

  assert response.status_code == 429


def test_empty_right_xff_does_not_bypass_lock(client, user):
  # 右端を空にして左側を毎回変えても、IPを選べない（REMOTE_ADDRに戻る）のでロックされる
  for i in range(FAILURE_LIMIT):
    post_login(client, f"wrong-{i}", xff=f"10.0.0.{i}, ")

  response = post_login(client, PASSWORD, xff="10.0.0.99, ")

  assert response.status_code == 429


def test_whitespace_xff_does_not_cause_server_error(client, user):
  client.raise_request_exception = False

  response = post_login(client, PASSWORD, xff=" ")

  assert response.status_code != 500


# --- IPアドレスの取得 ---

@pytest.mark.parametrize("meta,expected", [
  ({"HTTP_X_FORWARDED_FOR": "203.0.113.1", "REMOTE_ADDR": "10.1.1.1"}, "203.0.113.1"),
  ({"HTTP_X_FORWARDED_FOR": "1.1.1.1, 203.0.113.1", "REMOTE_ADDR": "10.1.1.1"}, "203.0.113.1"),
  ({"HTTP_X_FORWARDED_FOR": " 1.1.1.1 ,  203.0.113.1 ", "REMOTE_ADDR": "10.1.1.1"}, "203.0.113.1"),
  ({"REMOTE_ADDR": "10.1.1.1"}, "10.1.1.1"),
  ({"HTTP_X_FORWARDED_FOR": "", "REMOTE_ADDR": "10.1.1.1"}, "10.1.1.1"),
  # 右端が空のときは、利用者が書ける左側を使わず REMOTE_ADDR に戻す
  ({"HTTP_X_FORWARDED_FOR": "1.1.1.1, ", "REMOTE_ADDR": "10.1.1.1"}, "10.1.1.1"),
  ({"HTTP_X_FORWARDED_FOR": ",", "REMOTE_ADDR": "10.1.1.1"}, "10.1.1.1"),
  # 空白だけのヘッダー（要素が1つしかなく、[-2] を使うと IndexError になる）
  ({"HTTP_X_FORWARDED_FOR": " ", "REMOTE_ADDR": "10.1.1.1"}, "10.1.1.1"),
  # IPv6 も扱える
  ({"HTTP_X_FORWARDED_FOR": "1.1.1.1, 2001:db8::1", "REMOTE_ADDR": "10.1.1.1"}, "2001:db8::1"),
])
def test_get_client_ip(meta, expected):
  request = RequestFactory().get("/", **meta)
  request.META.pop("REMOTE_ADDR", None)
  request.META.update(meta)

  assert get_client_ip(request) == expected
