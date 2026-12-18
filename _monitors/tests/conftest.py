"""테스트는 실제 네트워크에 나가지 않는다. 테스트가 직접 바꿔 끼우지 않은 채 HTTP를 부르면 그 테스트를 실패로 표시한다."""
import urllib.request
import pytest
from monitors import http


class NetCall(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def no_network(monkeypatch, request):
    calls = []

    def block(url, *a, **kw):
        calls.append(str(getattr(url, "full_url", url))[:80])
        raise NetCall("테스트에서 실제 네트워크 호출: " + calls[-1])

    monkeypatch.setattr(http, "get", block)
    monkeypatch.setattr(urllib.request, "urlopen", block)
    yield
    if calls:
        pytest.fail("실제 네트워크 호출 " + str(len(calls)) + "회: " + " | ".join(sorted(set(calls))[:3]), pytrace=False)
