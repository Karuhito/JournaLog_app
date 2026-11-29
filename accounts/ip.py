from django.http import HttpRequest


def get_client_ip(request: HttpRequest) -> str | None:
  # ログイン試行の制限（django-axes）で使う、接続元のIPアドレスを返す。
  # Renderではアプリの手前にプロキシが1段あり、REMOTE_ADDR はプロキシのIPになる。
  # プロキシは X-Forwarded-For の右端に接続元IPを付け足すため、右端の値を信頼する。
  # 左側の値は利用者が自由に書けるので使わない。

  # ヘッダーを取得
  header = request.META.get("HTTP_X_FORWARDED_FOR")
  # 空文字またはNoneの時
  if not header:
    return request.META.get("REMOTE_ADDR")
  
  ports = header.split(",")

  ip = ports[-1].strip()
  if not ip:
    return request.META.get("REMOTE_ADDR")
  return ip
