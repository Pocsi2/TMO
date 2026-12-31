"""Resolve user wall time using the operating system rules for that date."""
from datetime import datetime, timezone, timedelta


def system_zone_name(local):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as key:
            name, _ = winreg.QueryValueEx(key, "TimeZoneKeyName")
            return name.rstrip(chr(0))
    except (ImportError, OSError):
        return local.tzname() or "system local"


def resolve_local_target(text, now, zone=None):
    """Explicit offsets are accepted. Ambiguous or nonexistent wall times need an offset."""
    value = datetime.fromisoformat(text.strip())
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Current clock must be timezone aware")
    if value.tzinfo is not None:
        local = value
        utc = value.astimezone(timezone.utc)
        name = getattr(value.tzinfo, "key", None) or value.tzname() or "explicit offset"
    else:
        candidates = {}
        for fold in (0, 1):
            candidate = value.replace(tzinfo=zone, fold=fold) if zone else value.replace(fold=fold)
            utc_candidate = candidate.astimezone(timezone.utc)
            back = utc_candidate.astimezone(zone) if zone else utc_candidate.astimezone()
            if back.replace(tzinfo=None) == value:
                candidates[utc_candidate] = back
        if not candidates:
            raise ValueError("La hora local no existe por el cambio horario; indique un offset explicito")
        if len(candidates) != 1:
            raise ValueError("La hora local es ambigua; indique un offset explicito")
        utc, local = next(iter(candidates.items()))
        name = getattr(zone, "key", None) if zone else system_zone_name(local)
        name = name or local.tzname() or "local"
    now = now.astimezone(timezone.utc)
    if not timedelta(0) < utc-now <= timedelta(days=7):
        raise ValueError("El objetivo debe estar en el futuro y dentro de siete dias")
    return utc, {"input": text.strip(), "local_datetime": local.isoformat(),
                 "timezone": name, "target_utc": utc.isoformat()}
