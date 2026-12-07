# Release starts use Sydney civil time, including daylight saving.
payobook_release_window_open() {
  local hour
  hour=$(TZ=Australia/Sydney date +%H) || return 1
  case "$hour" in
    0[1-9]|1[0-2]) return 0 ;;
    *) echo "Live releases are allowed from 1:00 am until 1:00 pm Sydney time." >&2; return 1 ;;
  esac
}
