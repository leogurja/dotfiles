# After brew.fish, which adds it to PATH.
if command -q mise
  # Editors and scripts have no prompt for mise to hook into, so they use shims.
  if status is-interactive
    mise activate fish | source
  else
    mise activate fish --shims | source
  end
end
