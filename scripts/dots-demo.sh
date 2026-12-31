#!/usr/bin/env bash
# Try bin/dots without touching this machine: a home folder of its own in a temporary folder, with fake pacman,
# busctl, fc-list and secret-tool, no session bus and no Hyprland. Nothing is installed, and nothing outside that
# folder is written; it is deleted at the end.
#
#   scripts/dots-demo.sh                    # the tour: init, modules, doctor, what install would do, the overview
#   scripts/dots-demo.sh doctor             # one command in the sandbox: bin/dots doctor
#   scripts/dots-demo.sh --dry-run install  # install, update, uninstall, restart and dev only with --dry-run
# Exits 1 if any command of the tour failed, and with the command's own code for one command.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
sandbox=$(mktemp -d "${TMPDIR:-/tmp}/dots-demo.XXXXXX")
trap 'rm -rf "$sandbox"' EXIT
mkdir -p "$sandbox/home" "$sandbox/bin" "$sandbox/keyring" "$sandbox/run"

# Only these real programs: anything else bin/dots looks for isn't installed here, so it can't run.
for tool in bash git python3 qs; do
  if path=$(command -v "$tool"); then ln -s "$path" "$sandbox/bin/$tool"; fi
done

fake() { printf '#!/usr/bin/env bash\n%s\n' "$2" > "$sandbox/bin/$1"; chmod +x "$sandbox/bin/$1"; }
# Every package installed, at the version its PKGBUILD names, but the one whose module is off until asked for; -S and
# the rest would change the machine.
fake pacman 'case $1 in
  -T|-Qq|-Si) exit 0 ;;
  -Q) [ "$2" != illogical-impulse-updates-password ] || exit 1
    cd "'"$repo"'/packages/arch/$2" 2>/dev/null || exit 1; source ./PKGBUILD; echo "$2 $pkgver-$pkgrel" ;;
  *) echo "(demo) pacman $* is not run" >&2; exit 1 ;;
esac'
fake fc-list 'echo "Google Sans Flex,Google Sans Flex Medium"; echo "Material Symbols Rounded"'
fake busctl 'case " $* " in *" NameHasOwner "*) echo "b true" ;; *) echo "as 0" ;; esac'
# The keyring: a file per account in the sandbox.
fake secret-tool 'verb=$1; account=; while [ $# -gt 0 ]; do [ "$1" = account ] && account=$2; shift; done
file="'"$sandbox"'/keyring/$account"
case $verb in
  lookup) [ -f "$file" ] && cat "$file" ;;
  store) cat > "$file" ;;
  clear) rm -f "$file" ;;
esac'

run() {
  env -i HOME="$sandbox/home" PATH="$sandbox/bin" TERM="${TERM:-dumb}" LANG="${LANG:-C.UTF-8}" \
    ${NO_COLOR:+NO_COLOR=1} ${CI:+CI=1} XDG_RUNTIME_DIR="$sandbox/run" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$sandbox/run/no-bus" python3 "$repo/bin/dots" "$@"
}

if [ $# -gt 0 ]; then
  case " $* " in
    *" --dry-run "*|*" -h "*|*" --help "*) ;;
    *" install "*|*" update "*|*" uninstall "*|*" dev "*|*" restart "*)
      echo "dots-demo: $* would change this machine or this checkout; add --dry-run to see what it would do" >&2
      exit 2 ;;
  esac
  run "$@"
  exit
fi

failed=0
step() { printf '\n$ dots %s\n' "$*"; run "$@" || failed=1; }
if [ -t 0 ] && [ -t 2 ] && [ -z "${CI:-}" ]; then step init; else step -y init --preset desktop; fi
step modules
step doctor
step --dry-run install
step
exit "$failed"
