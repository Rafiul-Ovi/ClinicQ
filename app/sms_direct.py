"""Direct SMS sender (REJECTED in code review - kept only on an unmerged branch)."""
import urllib.request

API_KEY = "sk_live_51HxQ_hardcoded_secret_do_not_do_this"  # reviewer: secret in source!


def send_sms(phone, text):
    url = f"https://sms.example.com/send?key={API_KEY}&to={phone}&text={text}"
    return urllib.request.urlopen(url).read()  # no timeout, no tests, bypasses EventBus
