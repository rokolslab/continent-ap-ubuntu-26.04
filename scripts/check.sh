#!/usr/bin/env bash
# Локальная проверка. Не запускает и не перезапускает службу.
set -euo pipefail
export LC_ALL=C.UTF-8 PATH=/usr/sbin:/usr/bin:/sbin:/bin
trap 'echo "Проверка не пройдена. См. раздел «Диагностика»." >&2' ERR
if (( EUID == 0 )); then
    echo "Запустите проверку без sudo." >&2
    exit 1
fi
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(dpkg --print-architecture) == amd64 ]]
echo "Проверка настроек для описанного способа установки"
rules=/usr/share/polkit-1/rules.d
[[ -d $rules && -x $rules ]]
for path in "$rules/cts.rules" /etc/sysctl.conf; do
    if [[ -e $path || -L $path ]]; then
        echo "Требуется ручная проверка файла $path." >&2
        exit 1
    fi
done
echo "Проверка пакета и службы"
[[ $(dpkg-query -W -f='${db:Status-Abbrev}|${Version}|${Architecture}' cts) == 'ii |4.1.0-478|amd64' ]]
systemctl is-enabled cts.service
systemctl is-active cts.service
systemctl show cts.service -p SubState -p Result
[[ $(systemctl show cts.service -p SubState --value) == running ]]
[[ $(systemctl show cts.service -p Result --value) == success ]]
pgrep -x ctsd >/dev/null
[[ -c /dev/ppp && -c /dev/net/tun && -d /sys/module/ppp_synctty ]]
echo "Проверка версии и целостности"
/usr/share/cts/bin/cts version | grep -E '4\.1\.0-478 \((KC1|КС1)\)'
result=$(/usr/share/cts/bin/ctsic check)
printf '%s\n' "$result"
grep -Fq 'Integrity check successful' <<< "$result"
echo "Локальная проверка пройдена."
