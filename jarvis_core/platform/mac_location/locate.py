"""Läuft in der Hilfs-App "Jarvis Standort": schreibt den Standort als JSON in argv[1]."""
import json
import sys
import time

from objc import super  # noqa: A004

import CoreLocation as CL
from Foundation import NSDate, NSObject, NSRunLoop

LOCATE_S = 20
GEOCODE_S = 8


class Delegate(NSObject):
    def init(self):
        self = super().init()
        self.result = None
        self.error = None
        return self

    def locationManager_didUpdateLocations_(self, mgr, locs):
        self.result = locs[-1]

    def locationManager_didFailWithError_(self, mgr, err):
        self.error = err

    def locationManagerDidChangeAuthorization_(self, mgr):
        pass


def _pump(seconds):
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


def locate() -> dict:
    if not CL.CLLocationManager.locationServicesEnabled():
        return {"ok": False, "error": "off"}
    mgr = CL.CLLocationManager.alloc().init()
    d = Delegate.alloc().init()
    mgr.setDelegate_(d)
    mgr.requestWhenInUseAuthorization()
    mgr.setDesiredAccuracy_(CL.kCLLocationAccuracyHundredMeters)
    mgr.startUpdatingLocation()
    end = time.time() + LOCATE_S
    while time.time() < end and d.result is None:
        _pump(0.5)
        if d.error is not None and mgr.authorizationStatus() in (1, 2):
            break
    mgr.stopUpdatingLocation()
    if d.result is None:
        if mgr.authorizationStatus() in (1, 2):
            return {"ok": False, "error": "denied"}
        return {"ok": False, "error": "timeout"}
    c = d.result.coordinate()
    out = {"ok": True, "lat": float(c.latitude), "lon": float(c.longitude),
           "accuracy_m": float(d.result.horizontalAccuracy()), "name": ""}
    done = {}
    geo = CL.CLGeocoder.alloc().init()
    geo.reverseGeocodeLocation_completionHandler_(d.result, lambda m, e: done.update(m=m, e=e))
    end = time.time() + GEOCODE_S
    while not done and time.time() < end:
        _pump(0.3)
    marks = done.get("m")
    if marks:
        out["name"] = str(marks[0].locality() or marks[0].name() or "")
    return out


def main() -> None:
    try:
        res = locate()
    except Exception as exc:  # noqa: BLE001
        res = {"ok": False, "error": f"fehler: {type(exc).__name__}"}
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main()
