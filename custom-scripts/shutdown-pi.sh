#!/bin/sh
# One-shot button. Soft-shuts down the Raspberry Pi at PI_HOST over SSH.
# Exit 0 when the shutdown was accepted. Exit 1 when it was not.
# In the web UI, enable this script on a screen button and turn on
# Ask before running.
#
# The screen runs this without a login shell, so HOME and PATH are set here.
# The Pi account needs this router's SSH key, and sudo must not ask for a password.
PI_HOST=10.0.4.2
PI_USER=pi
LOG=/tmp/dagganet-pi-shutdown.log

export HOME=/root
export USER=root
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
cd /root || exit 1

SSH=/usr/bin/ssh
[ -x "$SSH" ] || SSH=ssh

ident=""
for f in /root/.ssh/id_dropbear /root/.ssh/id_ed25519 /root/.ssh/id_rsa; do
	if [ -f "$f" ]; then
		ident="-i $f"
		break
	fi
done

{
	echo "home=$HOME"
	id
	echo "ssh=$SSH"
	echo "ident=$ident"
	ls -l /root/.ssh 2>&1
} > "$LOG"

run_ssh() {
	if command -v timeout >/dev/null 2>&1; then
		timeout 20 "$@"
	else
		"$@"
	fi
}

# Prove the login works, then start poweroff in the background and let the
# shell exit. SSH returns while the Pi is still up, instead of dying with it.
remote='sudo -n true && { sudo -n poweroff >/dev/null 2>&1 & }'

if "$SSH" -V 2>&1 | grep -qi dropbear; then
	# shellcheck disable=SC2086
	err=$(run_ssh "$SSH" -y -y $ident "$PI_USER@$PI_HOST" "$remote" </dev/null 2>&1)
else
	# shellcheck disable=SC2086
	err=$(run_ssh "$SSH" -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new $ident "$PI_USER@$PI_HOST" "$remote" </dev/null 2>&1)
fi
status=$?
printf '%s\n' "$err"
printf '%s\n' "$err" >> "$LOG"
echo "status=$status" >> "$LOG"

# A dropped session still counts once the command was accepted. The client
# exits 255, or 124/143 when timeout has to end a hung client.
case "$status" in
0|124|143|255)
	case "$err" in
	*[Pp]ermission*denied*|*[Cc]onnection*refused*|*No*route*|*unreachable*|*Could*not*resolve*|*password*required*|*not*found*)
		exit 1
		;;
	esac
	exit 0
	;;
esac
exit "$status"
