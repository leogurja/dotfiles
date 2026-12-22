#!/bin/bash
# Installs the latest Node.js with asdf and makes it the user's default.

fail() {
  echo "warning: nodejs: $1" >&2
  exit 1
}

if ! asdf plugin list 2>/dev/null | grep -qx nodejs; then
  asdf plugin add nodejs || fail "could not add the asdf plugin"
fi
asdf install nodejs latest || fail "could not install the latest version"
asdf set -u nodejs latest || fail "could not set the default version"
