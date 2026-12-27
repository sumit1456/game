#!/bin/sh
# Never start the app just to stop it.
set -eu
if gdbus call --session --dest org.freedesktop.DBus \
  --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.NameHasOwner \
  local.tempo.Practice | grep -q true; then
    gapplication action local.tempo.Practice stop
fi
