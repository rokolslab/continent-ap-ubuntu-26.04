# Ручная установка

[← На главную](../README.md) · [Подготовка системы](compatibility.md#подготовка-системы) · [План APT](#план-apt) · [Пакеты](#установка-пакетов) · [Служба](#запуск-службы)

Скачивать репозиторий не нужно. Выполните [общую подготовку](compatibility.md#подготовка-системы) до конца. Убедитесь, что в `$HOME/continent-ap-kit` находятся оба проверенных DEB и файл `core-before.txt`.

## План APT

Проверьте, какие изменения предложит APT. На этом этапе он ничего не устанавливает.

```bash
cd "$HOME/continent-ap-kit" &&
LC_ALL=C apt-get -s --no-remove --no-upgrade --no-install-recommends \
    install ./libegl1-mesa.deb ./cts.deb
```

Ожидаются строки `Inst libegl1-mesa` и `Inst cts` и итог `0 upgraded, 2 newly installed, 0 to remove`. При другом плане остановитесь и проверьте [зависимости](troubleshooting.md#apt-и-dpkg).

## Установка пакетов

Следующий блок устанавливает пакеты в указанном порядке. Он проверяет отсутствие настроек до установки и убирает только появившуюся ссылку с ожидаемой целью и файл с единственной известной строкой. Символ `&` в строке взят из пакета. Блок выполняет проверку настроек и при ненулевом коде dpkg. Не прерывайте его.

```bash
(
    set -eu
    cd "$HOME/continent-ap-kit"
    rules=/usr/share/polkit-1/rules.d
    rule="$rules/cts.rules"
    conf=/etc/sysctl.conf
    test -d "$rules" && test -x "$rules" || { echo 'Проверьте доступ к polkit'; exit 1; }
    for f in "$rule" "$conf" /etc/cts /usr/share/cts "$HOME/.cts"; do
        if [[ -e $f || -L $f ]]; then echo "Путь уже занят — $f"; exit 1; fi
    done
    cmp core-before.txt /proc/sys/kernel/core_pattern
    sha256sum -c - <<'SUM'
7be88cc80ed39eba36d3b3a7a6f6833898fef59bc531863d0990096ee837ebe3  cts.deb
1b70c74a18f8a80a98a8abcdace734a47ca2aa582e4a5aeb41c6876462b0fe4a  libegl1-mesa.deb
SUM
    status=0
    sudo dpkg -i ./libegl1-mesa.deb ./cts.deb || status=$?
    if [[ -L $rule && $(readlink "$rule") == /etc/cts/cts.polkit.rules ]]; then
        sudo unlink "$rule" || status=1
    fi
    if [[ -f $conf && ! -L $conf ]] &&
        printf '%s\n' 'kernel.core_pattern = /var/crash/core-%e-%s-%u-%g-&p-%t' | cmp -s - "$conf"; then
        sudo unlink "$conf" || status=1
    fi
    for f in "$rule" "$conf"; do
        if [[ -e $f || -L $f ]]; then echo "Остановлено. Проверьте $f"; exit 1; fi
    done
    cmp core-before.txt /proc/sys/kernel/core_pattern
    if (( status != 0 )); then echo 'Установка не завершена'; exit "$status"; fi
    echo 'Пакеты установлены, настройки проверены.'
)
```

Дождитесь сообщения **«Пакеты установлены, настройки проверены»**. Если блок прервался, перейдите к [восстановлению](uninstall.md#если-установка-прервалась) до запуска службы или перезагрузки.

### Состояние пакетов

Проверьте итог. Должны быть две строки со статусом `ii` и ожидаемыми версиями. `dpkg --audit` должен завершиться без вывода.

```bash
dpkg-query -W -f='${db:Status-Abbrev} ${Package} ${Version}\n' libegl1-mesa cts
dpkg --audit
```

При предупреждениях про `-ge` или `console.apps` проверьте [ограничения административных ярлыков](troubleshooting.md#предупреждения-об-административных-ярлыках).

## Запуск службы

Попросите systemd перечитать описание службы. Пакет должен включить её автозапуск (`enabled`). Запустите службу для первичной проверки.

```bash
sudo systemctl daemon-reload &&
systemctl is-enabled cts.service &&
sudo systemctl start cts.service
```

---

[↑ К разделам](../README.md#документация) · [Восстановление при сбое](uninstall.md#если-установка-прервалась) · [Проверка и первый запуск →](verification.md)
