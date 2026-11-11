-- HEF checks this guard before registering its per-character warning dialog.
-- Set it in shared initialization, before HEF's client scripts run.
HTT = HTT or {}
HTT._photosensitivityWarningLoaded = true
