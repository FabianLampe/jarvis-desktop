"""Die Test-Absicherung aus conftest.py: kein echter Datenordner, keine echte Ortung."""
import sys

from jarvis_core.platform import current, for_name
from jarvis_core.platform.base import PlatformAdapter


def test_data_dir_is_a_temp_dir():
    real = current()._default_data_dir()
    assert current().data_dir() != real
    assert real not in current().data_dir().parents


def test_mac_locate_never_reaches_the_helper_app():
    assert for_name("macos").locate(timeout_s=1) is None


def test_windows_locate_never_reaches_winrt():
    assert for_name("windows").locate(1) is None
    assert sys.modules["winrt.windows.devices.geolocation"] is None


def test_location_cache_is_empty():
    from jarvis_core import location
    assert location.cached_place() is None
    assert isinstance(current(), PlatformAdapter)
