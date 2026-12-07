# Use Sydney civil time, including daylight saving. Read day and hour together.
payobook_release_window_open() {
  local day_hour
  day_hour=$(TZ=Australia/Sydney date '+%u-%H') || return 1
  case "$day_hour" in
    [67]-[012][0-9]|[1-5]-0[1-9]|[1-5]-1[0-2]) return 0 ;;
  esac
  if [[ -n "${COMMIT:-}" && "${OWNER_APPROVED_RELEASE:-}" == "$COMMIT" ]]; then
    return 0
  fi
  echo "Outside Sydney release hours. Log the pending release and ask the owner before deploying." >&2
  return 1
}
