# Удаление и восстановление

[← На главную](../README.md) · [Сбой установки](#если-установка-прервалась) · [Удаление](#штатное-удаление-пакетов) · [Ярлыки](#остатки-административных-ярлыков) · [Зависимости](#зависимости-и-загруженные-файлы)

Для точного возврата к состоянию до установки используйте снимок системы. Перед его восстановлением сохраните отдельно нужные изменения, появившиеся после снимка. Обычное удаление пакетов оставляет часть настроек и системные журналы.

> ⚠️ **Риск потери данных при полной очистке**
>
> У этой сборки режим `purge` затрагивает пользовательские каталоги `.cts` сразу нескольких учётных записей, `/etc/cts`, весь каталог `/var/log/custom`, файл `/var/log/cts.log` и строки `kernel.core_pattern` в `/etc/sysctl.conf`. Симуляция APT не показывает действия внутренних сценариев пакета. Не используйте полную очистку и не соглашайтесь на автоматическое удаление зависимостей без проверки.

## Если установка прервалась

Не перезагружайтесь и не повторяйте установку вслепую. Дождитесь завершения dpkg и посмотрите состояние.

```bash
dpkg --audit
dpkg-query -W -f='${db:Status-Abbrev} ${Package} ${Version}\n' cts libegl1-mesa
ls -ld /usr/share/polkit-1/rules.d
ls -l /usr/share/polkit-1/rules.d/cts.rules /etc/sysctl.conf
cmp "$HOME/continent-ap-kit/core-before.txt" /proc/sys/kernel/core_pattern
```

Для установки по этому руководству обе записи должны отсутствовать. Сообщение `No such file or directory` от `ls` для них ожидаемо. Сам каталог правил должен быть доступен. `cmp` без вывода означает, что действующий параметр дампов совпадает с исходным. Если dpkg ещё не устанавливал пакет, сообщение об отсутствии записи пакета допустимо.

**Только если при [проверке исходных настроек](compatibility.md#проверка-существующих-настроек) обеих записей точно не было**, каталог правил доступен и изменения сделаны именно этой установкой, можно повторить точечное восстановление. Блок сверяет цель ссылки и весь файл побайтно. При несовпадении он оставит объект без изменений.

```bash
(
    set -eu
    rule=/usr/share/polkit-1/rules.d/cts.rules
    conf=/etc/sysctl.conf
    test -x /usr/share/polkit-1/rules.d
    if [[ -L $rule && $(readlink "$rule") == /etc/cts/cts.polkit.rules ]]; then
        sudo unlink "$rule"
    fi
    if [[ -f $conf && ! -L $conf ]] &&
        printf '%s\n' 'kernel.core_pattern = /var/crash/core-%e-%s-%u-%g-&p-%t' | cmp -s - "$conf"; then
        sudo unlink "$conf"
    fi
    for f in "$rule" "$conf"; do
        if [[ -e $f || -L $f ]]; then echo "Нужна ручная проверка $f"; exit 1; fi
    done
    cmp "$HOME/continent-ap-kit/core-before.txt" /proc/sys/kernel/core_pattern
    echo 'Исходные настройки подтверждены.'
)
```

Если остались отличия, dpkg сообщает о незавершённой установке или исходное состояние неизвестно, обратитесь к администратору или восстановите снимок. Не удаляйте существующие настройки и не применяйте вслепую содержимое `sysctl.conf`.

## Штатное удаление пакетов

1. Сохраните нужные данные и закройте все окна клиента во всех сеансах. При удалении пакет сам останавливает службу и завершает связанные процессы. Проверьте, что правила и файлы в путях пакета не были заменены другими программами.
2. Проверьте, что оба пакета отсутствовали в [сохранённом списке](compatibility.md#сохранение-исходного-состояния), и посмотрите план удаления.

```bash
grep -E '^(cts|libegl1-mesa)(:amd64)?$' "$HOME/continent-ap-kit/packages-before.txt"
apt-get -s --no-auto-remove -o APT::Get::Purge=false remove cts libegl1-mesa
```

`grep` должен завершиться без совпадений. Ошибка чтения файла означает, что исходное состояние не подтверждено. В плане APT допустимы только две операции `Remv` для `cts` и `libegl1-mesa`. Если другая программа уже использует переходный пакет, оставьте его и повторите симуляцию только для `cts`. При любых других изменениях остановитесь.

3. Если подтверждено удаление ровно двух пакетов, выполните следующий блок. Проверьте список ещё раз при запросе APT.

```bash
sudo systemctl stop cts.service &&
sudo apt-get --no-auto-remove -o APT::Get::Purge=false remove cts libegl1-mesa &&
sudo systemctl daemon-reload
```

4. Проверьте результат.

```bash
systemctl show cts.service -p LoadState -p ActiveState -p SubState
dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' cts libegl1-mesa
dpkg --audit
```

В тестовой системе для службы получены значения `not-found`, `inactive`, `dead`. Для `cts` остался статус `rc` — сохранены файлы конфигурации. Для `libegl1-mesa` допустимо отсутствие записи. Предупреждение про `-ge` объяснено в [диагностике](troubleshooting.md#предупреждения-об-административных-ярлыках).

Могут сохраниться `/etc/cts`, пользовательские данные, журналы и вспомогательные каталоги. Не удаляйте их массово. Если у `cts` статус `rc`, скрипт остановит повторную установку. Не используйте `purge` для обхода этой проверки.

## Остатки административных ярлыков

После штатного удаления на тестовой системе остались три оборванные ссылки в корне файловой системы и три ярлыка. Соответствующие записи PAM пакет удалил сам. Проверьте, есть ли такие объекты.

```bash
for app in ctsg ctsicg ctsdiagnosticsg; do
    ls -ld "/$app-ch" "/usr/share/applications/$app-ch.desktop"
done
```

Если вы подтвердили, что эти объекты отсутствовали до установки, созданы этой сборкой и больше не нужны, можно убрать только совпавшие пары. Выполняйте **после удаления**. Для каждой пары блок проверяет статус пакета, цель оборванной ссылки и SHA-256 обычного файла ярлыка. При расхождении остановитесь и проверьте пути вручную.

```bash
(
    set -eu
    [[ $(dpkg-query -W -f='${db:Status-Abbrev}|${Version}' cts) == 'rc |4.1.0-478' ]]
    [[ $(systemctl show cts.service -p LoadState --value) == not-found ]]
    while read -r name digest; do
        link="/$name-ch"
        icon="/usr/share/applications/$name-ch.desktop"
        [[ -L $link && ! -e $link && $(readlink "$link") == "/usr/share/cts/bin/$name-ch" ]]
        [[ -f $icon && ! -L $icon ]]
        printf '%s  %s\n' "$digest" "$icon" | sha256sum -c -
        sudo unlink "$link"
        sudo unlink "$icon"
    done <<'FILES'
ctsg abf8f3c5d312d2ee25731b8d58f692212a12754ca772403189998e87a2942ae1
ctsicg dc7fbdb0b371e79e8e214cc4257998a86b0fb6825fdf59771e645444d079415c
ctsdiagnosticsg 9bc3422177b2e03632e9f7ff4e21272e802fe2c68f72b2c7e1fbe8334804fda6
FILES
    echo 'Проверенные ярлыки и ссылки удалены.'
)
```

## Зависимости и загруженные файлы

Сравните текущие пакеты с исходным списком.

```bash
(
    set -euo pipefail
    cd "$HOME/continent-ap-kit"
    dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\n' |
        awk '$1 == "ii" {print $2}' | LC_ALL=C sort > packages-after.txt
    LC_ALL=C comm -13 packages-before.txt packages-after.txt
)
```

В список попадают и программы, установленные за это время независимо от клиента. Не передавайте его целиком в APT. Например, если появились `xsltproc` и `libarchive-tools` и вы их больше не используете, проверьте план.

```bash
apt-get -s --no-auto-remove -o APT::Get::Purge=false remove xsltproc libarchive-tools
```

Только если список содержит ровно эти два новых пакета, их можно убрать.

```bash
sudo apt-get --no-auto-remove -o APT::Get::Purge=false remove xsltproc libarchive-tools
```

Прочие зависимости проверяйте по одной. После сверки удалите через файловый менеджер созданные копии `client.iso`, `cts.deb` и `libegl1-mesa.deb` в `continent-ap-kit`, если они больше не нужны. Списки пакетов и результаты проверок держите локально.

---

[↑ К разделам](../README.md#документация) · [Решение проблем](troubleshooting.md)
