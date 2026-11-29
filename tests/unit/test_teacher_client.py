import httpx
import pytest

from app.core.exceptions import TeacherServiceUnavailableException
from app.integrations import teacher_client as module
from app.integrations.teacher_client import TeacherClient


def fake_get(status=None, error=None):
    def _get(url, timeout):
        if error:
            raise error
        return httpx.Response(status, request=httpx.Request("GET", url))
    return _get


def test_200_means_teacher_exists(monkeypatch):
    monkeypatch.setattr(module.httpx, "get", fake_get(status=200))
    assert TeacherClient("http://x").verify_teacher_exists("tch-1") is True


def test_404_means_unknown_teacher(monkeypatch):
    monkeypatch.setattr(module.httpx, "get", fake_get(status=404))
    assert TeacherClient("http://x").verify_teacher_exists("tch-1") is False


@pytest.mark.parametrize("status", [500, 502, 401])
def test_other_statuses_mean_unavailable(monkeypatch, status):
    monkeypatch.setattr(module.httpx, "get", fake_get(status=status))
    with pytest.raises(TeacherServiceUnavailableException):
        TeacherClient("http://x").verify_teacher_exists("tch-1")


@pytest.mark.parametrize(
    "error", [httpx.ConnectTimeout("t"), httpx.ConnectError("c")]
)
def test_network_errors_mean_unavailable(monkeypatch, error):
    monkeypatch.setattr(module.httpx, "get", fake_get(error=error))
    with pytest.raises(TeacherServiceUnavailableException):
        TeacherClient("http://x").verify_teacher_exists("tch-1")


def test_teacher_id_is_url_encoded(monkeypatch):
    seen = {}

    def _get(url, timeout):
        seen["url"] = url
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(module.httpx, "get", _get)
    TeacherClient("http://x").verify_teacher_exists("../admin")
    assert seen["url"] == "http://x/api/v1/teachers/..%2Fadmin"