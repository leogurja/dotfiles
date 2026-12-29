# By path, because config.fish, which adds it to PATH, runs after this file.
if test -x ~/.local/bin/mise
  # Editors and scripts have no prompt for mise to hook into, so they use shims.
  if status is-interactive
    ~/.local/bin/mise activate fish | source
  else
    ~/.local/bin/mise activate fish --shims | source
  end
end
