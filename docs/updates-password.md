# One password per update

An update from the bar's Updates card runs `pacman` several times, and each time asks for your password. With this
module it asks once. In a virtual machine, the same update, with packages from Arch's repos and the AUR, asked 6 times
without the module and once with it.

It's off until you turn it on by its own name. No preset includes it.

## How far the permission reaches

- It holds about five minutes, for `pacman` only and for the update that asked. Other programs still ask.
- An AUR package written to attack could use it in those minutes to install another package without a question. AUR
  packages already run as root when they are installed, so turn this on only if you trust the ones you use.
- An update that takes longer than that asks again, for example after a long AUR build. The card then says "Waiting for
  your password".

Your password isn't stored anywhere, and nothing extra runs as root.

## Turn it on

```console
$ dots enable updates-password
$ dots install --packages-only
```

`dots enable` turns the Updates module on too, if it was off. `dots install` asks for your `sudo` password once. It builds
and installs one package, `illogical-impulse-updates-password`, and any other package the desktop is missing or has out of
date. The next update uses it. Without `--packages-only`, `dots install` also copies the desktop's files and restarts the
shell.

## Turn it off

```console
$ dots disable updates-password
$ dots install --packages-only
```

`dots install` asks for your `sudo` password once and removes the package. Every `pacman` call then asks again, as before.
Until it's removed, `dots doctor` warns that the package is still there. `dots disable updates` turns this module off too,
and `dots uninstall` removes the package with the desktop.

## How it works

The package holds one file, `/usr/share/polkit-1/actions/dots.updates.policy`. It gives `pkexec pacman` a polkit action
of its own, `dots.updates.pacman`. For the session you're using, that action is `auth_admin_keep`: polkit asks for an
administrator's password and remembers the answer for a short time. A session that isn't active, or isn't local, is asked
every time.

polkit remembers the answer for the action and the process that asked, not for the command. That is why `pacman` has its own
action: remembering the answer for `pkexec`'s general one would let the same process run any program as root.
