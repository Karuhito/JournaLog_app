from datetime import date

import pytest
from django.contrib.auth import get_user_model

User = get_user_model()

# 日付をURLで受け取るビュー（存在しない日付 2026/2/30 を指定）
INVALID_DATE_URLS = [
  "/journal/2026/2/30/",
  "/journal/2026/2/30/over/",
  "/journal/2026/2/30/init/",
  "/journal/2026/2/30/goal/create/",
  "/journal/2026/2/30/todo/create/",
  "/journal/2026/2/30/schedule/create/",
  "/journal/2026/2/30/reflection/create/",
  "/journal/0/1/1/",
  "/journal/2026/13/1/",
]


@pytest.fixture
def logged_in_client(client, db):
  user = User.objects.create_user(username="testuser", password="testpass123")
  client.force_login(user)
  client.raise_request_exception = False
  return client


@pytest.mark.parametrize("url", INVALID_DATE_URLS)
def test_invalid_date_get_returns_404(logged_in_client, url):
  # 存在しない日付は500ではなく404を返すこと
  assert logged_in_client.get(url).status_code == 404


@pytest.mark.parametrize("url", [
  "/journal/2026/2/30/init/",
  "/journal/2026/2/30/goal/create/",
  "/journal/2026/2/30/reflection/create/",
])
def test_invalid_date_post_returns_404(logged_in_client, url):
  assert logged_in_client.post(url, {}).status_code == 404


@pytest.mark.parametrize("query", [
  {"year": "abc"},
  {"month": "abc"},
  {"month": "13"},
  {"month": "0"},
  {"year": "0"},
  {"year": "99999"},
  # 年・月の両方を指定したうえで、どちらかが不正なケース
  {"year": "abc", "month": "3"},
  {"year": "2025", "month": "abc"},
  {"year": "2025", "month": "13"},
  {"year": "2025", "month": "0"},
  {"year": "0", "month": "1"},
  {"year": "99999", "month": "1"},
  # 許可する範囲のすぐ外側（カレンダー計算が失敗する年）
  {"year": "1", "month": "1"},
  {"year": "9999", "month": "12"},
])
def test_home_month_view_falls_back_to_today(logged_in_client, query):
  # 解釈できない年月は無視して今日の月を表示すること
  today = date.today()
  response = logged_in_client.get("/", query)

  assert response.status_code == 200
  assert response.context["year"] == today.year
  assert response.context["month"] == today.month


@pytest.mark.parametrize("year,month", [
  (2025, 3),
  # 許可する範囲の境界（年2〜9998、月1〜12）
  (2, 1),
  (9998, 12),
  (2025, 1),
  (2025, 12),
])
def test_home_month_view_keeps_valid_query(logged_in_client, year, month):
  # 正しい年月はそのまま使われること（フォールバックしすぎていないか）
  response = logged_in_client.get("/", {"year": str(year), "month": str(month)})

  assert response.status_code == 200
  assert response.context["year"] == year
  assert response.context["month"] == month


@pytest.mark.parametrize("week_start", ["nope", "2026-02-30", ""])
def test_home_week_view_falls_back_to_this_week(logged_in_client, week_start):
  today = date.today()
  response = logged_in_client.get("/", {"view": "week", "week_start": week_start})

  assert response.status_code == 200
  assert response.context["week_start"] == date.fromordinal(
    today.toordinal() - today.weekday()
  )


def test_home_week_view_keeps_valid_query(logged_in_client):
  response = logged_in_client.get("/", {"view": "week", "week_start": "2025-03-03"})

  assert response.context["week_start"] == date(2025, 3, 3)
